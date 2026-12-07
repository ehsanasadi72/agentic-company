"""A claimed process role must match the PostgreSQL connection's actual user."""

import pytest

from agentic_company.db import make_session_factory
from agentic_company.db_role_policy import (
    MODEL_WORKFLOW_ROLES, QA_API_TABLE_RESTRICTIONS, TASK_ROLE_POLICIES, check_process_role_privileges,
)

NATIVE_TASK_SCOPE_FUNCTION = "public.agentic_company_task_native_current(text,text)"


def test_role_guard_rejects_invalid_role_name():
    with pytest.raises(ValueError, match="Invalid expected database role"):
        make_session_factory("sqlite:///:memory:", expected_role="agentic_company_api; DROP ROLE")


def test_role_guard_cannot_be_satisfied_by_sqlite():
    with pytest.raises(RuntimeError, match="requires PostgreSQL"):
        make_session_factory("sqlite:///:memory:", expected_role="agentic_company_api")


class PrivilegeCursor:
    def __init__(self, role, *, denied=(), extra=(), schema_create=False, memberships=0):
        self.role = role
        self.denied, self.extra = set(denied), set(extra)
        self.schema_create = schema_create
        self.memberships = memberships
        self.query = ""
        self.params = None

    def execute(self, query, params=None):
        self.query, self.params = query, params

    def fetchone(self):
        if "FROM pg_auth_members" in self.query:
            return (self.memberships,)
        if "FROM pg_roles" in self.query:
            return (False,) * 5
        if "current_schema()" in self.query:
            return (MODEL_WORKFLOW_ROLES[self.role][0],)
        if "has_schema_privilege" in self.query:
            if self.params:
                schema = self.params[0]
                permission = self.params[1] if len(self.params) > 1 else "USAGE"
                return (permission == "USAGE" and schema == MODEL_WORKFLOW_ROLES[self.role][0],)
            return (self.schema_create,)
        if "has_table_privilege" in self.query:
            table, permission = self.params
            if self.role != "agentic_company_api" and table in {
                "security_workspace_invitations", "work_discussion_revisions",
                "identity_policy_revisions", "identity_observations", "identity_managed_memberships",
                "identity_managed_blocks", "identity_service_grants", "identity_provider_logout_fences",
                "registry_skill_packages", "registry_skill_imports", "a2a_observations",
                "interop_read_operations", "interop_read_grants", "interop_event_outbox", "interop_event_acks",
                "native_eval_suites", "native_eval_suite_reviews", "native_eval_suite_stops",
                "native_eval_runs", "native_eval_run_reviews", "memory_proposals", "memory_proposal_decisions",
                "mcp_review_app_sessions", "skill_improvement_changes",
                "routine_output_candidates", "routine_output_decisions", "mission_task_document_returns",
            }:
                return ((table, permission) in self.extra,)
            if self.role != "agentic_company_api" and table in {
                "conversation_compactions", "routine_run_admissions", "mission_task_native_admissions",
                "mission_task_native_continuations",
            }:
                grant = (table, permission)
                return (grant in self.extra or (grant not in self.denied and permission == "SELECT"
                                                and self.role == "agentic_company_model_worker"),)
            if self.role == "agentic_company_patch_model_worker" and (table, permission) == ("mission_patch_drafts", "UPDATE"):
                return ((table, permission) in self.extra,)
            if self.role == "agentic_company_advisory_worker" and table in {"model_runs", "model_budgets", "model_budget_reservations"}:
                return ((table, permission) in self.extra,)
            if self.role == "agentic_company_planner_worker" and (
                (permission == "SELECT" and table in {"conversations", "conversation_messages",
                 "conversation_turns", "model_runs", "model_budget_reservations"}) or
                (table, permission) == ("mission_plan_model_outcomes", "UPDATE")
            ):
                return ((table, permission) in self.extra,)
            if self.role == "agentic_company_model_worker" and (
                (table == "agent_model_presets" and permission != "SELECT") or
                (table == "native_decisions" and permission in {"UPDATE", "DELETE"})
            ):
                return ((table, permission) in self.extra,)
            if self.role in {"agentic_company_advisory_worker", "agentic_company_dispatcher",
                             "agentic_company_interactions"} and table in {
                "project_mission_links", "project_task_links",
            }:
                return ((table, permission) in self.extra,)
            if (self.role in {"agentic_company_dispatcher", "agentic_company_interactions",
                             "agentic_company_advisory_worker"} and table == "mission_contract_revisions"
                    or self.role == "agentic_company_advisory_worker" and table == "mission_task_dependencies"
                    or self.role == "agentic_company_interactions" and table == "mission_task_consultations"):
                return ((table, permission) in self.extra,)
            project_tables = {"projects", "project_executors", "project_checkouts",
                "project_conversations", "project_model_runs", "project_model_budgets",
                "workspace_sites", "site_environments", "project_site_links"}
            external_tables = {"external_operations", "projects", "project_executors",
                "project_site_links", "workspace_sites", "site_environments"}
            if permission in {"INSERT", "UPDATE", "DELETE"} and (
                (self.role == "agentic_company_model_worker" and table in project_tables | {"model_run_calls"} and
                 (table != "model_run_calls" or permission != "INSERT")) or
                (self.role == "agentic_company_executor" and table in external_tables)):
                return ((table, permission) in self.extra,)
            forbidden = (
                {(table, action) for action, tables in QA_API_TABLE_RESTRICTIONS.items()
                 for table in tables} if self.role == "agentic_company_api" else
                {("model_runs", "INSERT"), ("model_runs", "UPDATE"), ("conversation_turns", "UPDATE"),
                 ("managed_artifacts", "SELECT"), ("model_connections", "UPDATE"),
                 ("mission_approvals", "SELECT"), ("external_operations", "SELECT"), ("tool_invocations", "UPDATE"),
                 ("knowledge_sources", "UPDATE")} if self.role == "agentic_company_model_worker" else
                {("model_connections", "SELECT"), ("mission_approvals", "SELECT"),
                 ("conversations", "SELECT"), ("repository_sources", "UPDATE"),
                 ("git_worktrees", "INSERT"), ("repository_checkouts", "INSERT")}
                if self.role == "agentic_company_git_worker" else
                {("model_connections", "SELECT"), ("conversations", "SELECT"),
                 ("missions", "UPDATE"), ("mission_executions", "UPDATE"),
                 ("mission_approvals", "UPDATE"), ("qa_static_audits", "INSERT")}
                if self.role == "agentic_company_qa_worker" else
                {("model_connections", "SELECT"), ("conversations", "SELECT"),
                 ("mission_executions", "SELECT"), ("missions", "UPDATE"),
                 ("mission_approvals", "UPDATE"), ("mission_patch_drafts", "INSERT"), ("mission_patch_drafts", "UPDATE")}
                if self.role == "agentic_company_snapshot_worker" else
                {(table, action) for action, tables in TASK_ROLE_POLICIES[self.role][2].items()
                 for table in tables} if self.role in TASK_ROLE_POLICIES else
                {("model_connections", "SELECT"), ("mission_approvals", "UPDATE"),
                 (MODEL_WORKFLOW_ROLES[self.role][0] + ".checkpoint_migrations", "INSERT"),
                 *((MODEL_WORKFLOW_ROLES[self.role][0] + "." + table, "DELETE")
                   for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"))}
                if self.role in MODEL_WORKFLOW_ROLES else
                {("mission_approvals", "UPDATE"), ("model_connections", "SELECT"),
                 ("mission_executions", "INSERT")})
            return ((table, permission) in self.extra or
                    ((table, permission) not in self.denied and (table, permission) not in forbidden),)
        if "has_column_privilege" in self.query:
            if "external_operations" in self.query:
                column = self.params[0]
                return (column in {"state", "version", "next_check_at", "receipt_sha256"} or
                        ("external_operations", column) in self.extra,)
            if "'security_workspace_members', 'role'" in self.query:
                return (True,)
            if self.params and len(self.params) == 3:
                table, column, permission = self.params
                columns = {
                    ("project_mission_links", "SELECT"): {"workspace_id", "mission_id", "project_id"},
                    ("project_task_links", "SELECT"): {"workspace_id", "task_id", "project_id"},
                    ("mission_task_consultations", "SELECT"): {"id", "workspace_id", "mission_id", "task_id",
                                                              "collaboration_id", "state"},
                    ("mcp_review_app_sessions", "UPDATE"): {"initialized"},
                    ("routines", "UPDATE"): {"generation", "latest_version", "state"},
                    ("workspace_config_changes", "UPDATE"): {"state", "version", "merge_commit_id"},
                    ("workspace_config_branches", "UPDATE"): {"head_commit_id", "generation"},
                    ("identity_service_grants", "UPDATE"): {"enabled", "version"},
                    ("mission_task_dependencies", "SELECT"): {"workspace_id", "mission_id", "task_id", "prerequisite_id"},
                    ("mission_contract_revisions", "SELECT"): {"workspace_id", "mission_id", "revision", "state",
                                                                  "source_plan_sha256", "contract_sha256"},
                    ("managed_artifacts", "SELECT"): set(),
                    ("workspace_sites", "SELECT"): {"id", "workspace_id", "status", "version"},
                    ("site_environments", "SELECT"): {"id", "workspace_id", "site_id", "kind", "status", "version", "origin"},
                    ("project_site_links", "SELECT"): {"workspace_id", "project_id", "site_id"},
                    ("project_model_budgets", "UPDATE"): {"reserved_microusd", "spent_microusd",
                                                            "reserved_microcredits", "spent_microcredits", "version"},
                    ("repository_checkouts", "SELECT"): {"id", "workspace_id", "state", "revision_sha"},
                    ("security_workspace_members", "UPDATE"): {"worker_lock"},
                    ("model_run_calls", "UPDATE"): {"state", "input_tokens", "output_tokens", "finished_at",
                                                      "tool_call_id", "tool_key", "tool_proposal_sha256", "tool_invocation_id"},
                    ("model_runs", "UPDATE"): {"state", "version", "dispatch_protocol", "input_tokens_used",
                                                  "output_tokens_used", "usage_steps_json", "stop_requested", "stop_reason"},
                    ("conversation_turns", "UPDATE"): {"state", "blocked_reason", "response_text",
                                                       "grounding_state", "response_evidence_json"},
                    ("goal_schedules", "UPDATE"): {"next_due_at"},
                    ("goal_check_ins", "INSERT"): {"task_id"},
                    ("goal_check_ins", "UPDATE"): set(),
                    ("mission_tasks", "INSERT"): {"title"},
                    ("security_workspace_members", "SELECT"): {"role"},
                    ("task_qa_recipe_pins", "SELECT"): {"task_id", "execution_id", "test_revision_sha256",
                        "recipe_sha256", "snapshot_sha256", "sandbox_image_id", "manifest_json", "artifact_size_bytes", "created_at"},
                    ("task_qa_jobs", "UPDATE"): {"state", "version"},
                    ("mission_patch_drafts", "UPDATE"): {"state", "phase", "claim_token", "lease_until", "error_code"} | (
                        {"snapshot_attempts", "snapshot_text", "snapshot_sha256"} if self.role == "agentic_company_snapshot_worker" else
                        {"model_attempts", "replacement", "replacement_sha256", "rationale", "suggested_tests_json"}),
                }
                if (table, permission) in columns:
                    return ((table, column) in self.extra or
                            (column in columns[table, permission] and (table, column) not in self.denied),)
            if self.params and self.params[0] in {"state", "model_run_id", "answer_json", "messages_json", "payload_sha256",
                    "task_context_json", "task_context_sha256"} and len(self.params) == 2:
                column, permission = self.params
                allowed = ((column, permission, self.role) in {
                    ("state", "UPDATE", "agentic_company_model_worker"),
                    ("messages_json", "INSERT", "agentic_company_advisory_worker"),
                    ("task_context_json", "INSERT", "agentic_company_advisory_worker"),
                    ("task_context_sha256", "INSERT", "agentic_company_advisory_worker"),
                })
                item = ("advisory_model_handoffs", column)
                return (item in self.extra or (allowed and item not in self.denied),)
            if "tool_grants" in self.query:
                column = self.params[0]
                return (("tool_grants", column) in self.extra or
                        (column == "used_calls" and ("tool_grants", column) not in self.denied),)
            if "credential_envelope" in self.query:
                return (False,)
            if "model_run_state_events" in self.query:
                return (True,)
            return ((self.params[0], "worker_lock") not in self.denied,)
        if "has_sequence_privilege" in self.query:
            return (True,)
        if "has_function_privilege" in self.query:
            if NATIVE_TASK_SCOPE_FUNCTION in self.query:
                grant = (NATIVE_TASK_SCOPE_FUNCTION, "EXECUTE")
                return (grant in self.extra or (grant not in self.denied and
                                                self.role == "agentic_company_model_worker"),)
            return (self.role == "agentic_company_model_worker",)
        raise AssertionError(self.query)

    def fetchall(self):
        if "pg_tables" in self.query:
            return [("workspaces",), ("alembic_version",)]
        if "pg_sequences" in self.query:
            return [("model_run_state_events_id_seq",)]
        raise AssertionError(self.query)


def test_api_role_cannot_write_migration_history():
    check_process_role_privileges(PrivilegeCursor("agentic_company_api"), "agentic_company_api")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_api", extra={("alembic_version", "UPDATE")}),
                                      "agentic_company_api")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_api", memberships=1), "agentic_company_api")


def test_api_role_cannot_read_archive_bytes_or_write_operator_evidence():
    for extra in (("task_qa_recipe_pins", "artifact_archive"), ("task_qa_trusted_receipts", "INSERT"),
                  ("task_qa_jobs", "receipt_run_id")):
        with pytest.raises(RuntimeError, match="privileges"):
            check_process_role_privileges(PrivilegeCursor("agentic_company_api", extra={extra}), "agentic_company_api")


@pytest.mark.parametrize("role", ("agentic_company_snapshot_worker", "agentic_company_patch_model_worker"))
def test_patch_workers_cannot_reassign_the_requester_or_approver(role):
    for column in ("requested_by_principal_id", "accepted_by_principal_id"):
        with pytest.raises(RuntimeError, match="privileges"):
            check_process_role_privileges(PrivilegeCursor(role, extra={("mission_patch_drafts", column)}), role)


def test_model_role_denies_missing_read_or_extra_write():
    check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker"), "agentic_company_model_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker", denied={("conversations", "SELECT")}),
                                      "agentic_company_model_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker", extra={("model_connections", "UPDATE")}),
                                      "agentic_company_model_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker", denied={("model_profiles", "worker_lock")}),
                                      "agentic_company_model_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker", denied={("tool_grants", "SELECT")}),
                                      "agentic_company_model_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker", denied={("tool_grants", "used_calls")}),
                                      "agentic_company_model_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_model_worker", extra={("tool_grants", "state")}),
                                      "agentic_company_model_worker")


def test_native_task_scope_is_reserved_for_the_model_worker():
    model = "agentic_company_model_worker"
    unrelated = "agentic_company_interactions"
    check_process_role_privileges(PrivilegeCursor(model), model)
    check_process_role_privileges(PrivilegeCursor(unrelated), unrelated)
    for grant in (
        (NATIVE_TASK_SCOPE_FUNCTION, "EXECUTE"),
        ("mission_task_native_admissions", "SELECT"),
        ("mission_task_native_continuations", "SELECT"),
    ):
        with pytest.raises(RuntimeError, match="privileges"):
            check_process_role_privileges(PrivilegeCursor(model, denied={grant}), model)
        with pytest.raises(RuntimeError, match="privileges"):
            check_process_role_privileges(PrivilegeCursor(unrelated, extra={grant}), unrelated)


@pytest.mark.parametrize("grant", (
    ("model_runs", "UPDATE"),
    ("model_runs", "attachment_manifest_sha256"),
    ("conversation_turns", "message_id"),
    ("managed_artifacts", "content"),
))
def test_model_role_rejects_grants_that_bypass_image_admission(grant):
    role = "agentic_company_model_worker"
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor(role, extra={grant}), role)


def test_executor_role_rejects_schema_create_or_model_secret_read():
    check_process_role_privileges(PrivilegeCursor("agentic_company_executor"), "agentic_company_executor")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_executor", schema_create=True), "agentic_company_executor")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_executor", extra={("model_connections", "SELECT")}),
                                      "agentic_company_executor")


def test_git_role_rejects_model_read_and_unowned_job_creation():
    check_process_role_privileges(PrivilegeCursor("agentic_company_git_worker"), "agentic_company_git_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_git_worker", extra={("model_connections", "SELECT")}),
                                      "agentic_company_git_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_git_worker", extra={("git_worktrees", "INSERT")}),
                                      "agentic_company_git_worker")


def test_qa_role_cannot_approve_or_modify_mission():
    check_process_role_privileges(PrivilegeCursor("agentic_company_qa_worker"), "agentic_company_qa_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_qa_worker", extra={("missions", "UPDATE")}),
                                      "agentic_company_qa_worker")


def test_snapshot_role_cannot_read_model_secrets_or_create_drafts():
    check_process_role_privileges(PrivilegeCursor("agentic_company_snapshot_worker"), "agentic_company_snapshot_worker")
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor("agentic_company_snapshot_worker", extra={("model_connections", "SELECT")}),
                                      "agentic_company_snapshot_worker")


def test_planner_role_reads_only_the_settled_plan_projection():
    role = "agentic_company_planner_worker"
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor(role, denied={("mission_plan_model_outcomes", "SELECT")}), role)
    for extra in (("conversation_turns", "SELECT"), ("mission_plan_model_outcomes", "UPDATE")):
        with pytest.raises(RuntimeError, match="privileges"):
            check_process_role_privileges(PrivilegeCursor(role, extra={extra}), role)


@pytest.mark.parametrize("role", tuple(TASK_ROLE_POLICIES))
def test_task_coordinator_roles_reject_model_read_and_approval_write(role):
    check_process_role_privileges(PrivilegeCursor(role), role)
    for extra in (("model_connections", "SELECT"), ("mission_approvals", "UPDATE")):
        with pytest.raises(RuntimeError, match="privileges"):
            check_process_role_privileges(PrivilegeCursor(role, extra={extra}), role)


@pytest.mark.parametrize("role", tuple(MODEL_WORKFLOW_ROLES))
def test_model_workflow_roles_reject_ddl_and_checkpoint_migration_write(role):
    check_process_role_privileges(PrivilegeCursor(role), role)
    schema = MODEL_WORKFLOW_ROLES[role][0]
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor(role, extra={(schema + ".checkpoint_migrations", "INSERT")}), role)



@pytest.mark.parametrize("table", [
    "routine_output_candidates", "routine_output_decisions", "mission_task_document_returns",
])
def test_model_role_rejects_read_authority_for_reviewed_outputs(table):
    role = "agentic_company_model_worker"
    with pytest.raises(RuntimeError, match="privileges"):
        check_process_role_privileges(PrivilegeCursor(role, extra={(table, "SELECT")}), role)
