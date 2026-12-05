#!/usr/bin/env python3
"""Read-only orphan and cross-Workspace audit for relational data."""
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

from sqlalchemy import UniqueConstraint, and_, create_engine, func, inspect, or_, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
from agentic_company.schema_metadata import metadata  # noqa: E402
from agentic_company.task_qa_registry import TaskQAReceiptRow  # noqa: E402
from agentic_company.task_qa_gate import _canonical  # noqa: E402
from agentic_company.secrets import database_url  # noqa: E402


# Business links without database FKs need explicit audit coverage before backfill.
LINKS = (
    ("goal_observations", "goal_id", "workspace_goals"),
    ("goal_observation_review_events", "observation_id", "goal_observations"),
    ("goal_schedules", "goal_id", "workspace_goals"),
    ("goal_check_ins", "goal_id", "goal_schedules", "goal_id"),
    ("goal_check_ins", "task_id", "mission_tasks"),
    ("goal_check_ins", "observation_id", "goal_observations"),
    ("advisory_model_handoffs", "collaboration_id", "collaboration_requests"),
    ("advisory_model_handoffs", "agent_id", "organization_agents"),
    ("advisory_model_handoffs", "model_run_id", "model_runs"),
    ("project_mission_links", "project_id", "projects"),
    ("project_mission_links", "mission_id", "missions"),
    ("project_task_links", "project_id", "projects"),
    ("project_task_links", "task_id", "mission_tasks"),
    ("site_environments", "site_id", "workspace_sites"),
    ("external_operations", "project_id", "projects"),
    ("external_operations", "site_id", "workspace_sites"),
    ("external_operations", "environment_id", "site_environments"),
    ("project_site_links", "project_id", "projects"),
    ("project_site_links", "site_id", "workspace_sites"),
    ("project_executors", "project_id", "projects"),
    ("project_checkouts", "project_id", "projects"),
    ("project_checkouts", "checkout_id", "repository_checkouts"),
    ("project_conversations", "conversation_id", "conversations"),
    ("project_conversations", "project_id", "projects"),
    ("project_conversations", "project_id", "project_checkouts", "project_id"),
    ("project_conversations", "checkout_id", "project_checkouts", "checkout_id"),
    ("project_model_runs", "run_id", "model_runs"),
    ("project_model_runs", "conversation_id", "project_conversations", "conversation_id"),
    ("project_model_runs", "advisory_project_id", "projects"),
    ("advisory_project_scopes", "project_id", "projects"),
    ("advisory_project_scopes", "collaboration_id", "collaboration_requests"),
    ("project_model_budgets", "project_id", "projects"),
    ("manual_task_goals", "goal_id", "workspace_goals"),
    ("manual_task_goals", "task_id", "mission_tasks"),
    ("manual_task_dependencies", "task_id", "mission_tasks"),
    ("manual_task_dependencies", "prerequisite_id", "mission_tasks"),
    ("conversations", "agent_id", "organization_agents"),
    ("conversation_messages", "conversation_id", "conversations"),
    ("conversation_turns", "conversation_id", "conversations"),
    ("conversation_turns", "message_id", "conversation_messages"),
    ("conversation_turns", "run_id", "model_runs"),
    ("assistant_action_receipts", "turn_id", "conversation_turns"),
    ("assistant_repair_intents", "turn_id", "conversation_turns"),
    ("workspace_assistant_settings", "agent_id", "organization_agents"),
    ("task_tags", "task_id", "mission_tasks"),
    ("task_attention_reads", "task_id", "mission_tasks"),
    ("knowledge_revisions", "source_id", "knowledge_sources"),
    ("knowledge_revisions", "artifact_id", "managed_artifacts"),
    ("knowledge_chunks", "source_id", "knowledge_sources"),
    ("knowledge_import_jobs", "artifact_id", "managed_artifacts"),
    ("knowledge_import_jobs", "source_id", "knowledge_sources"),
    ("knowledge_improvements", "source_id", "knowledge_sources"),
    ("memory_revisions", "record_id", "memory_records"),
    ("memory_revisions", "source_turn_id", "conversation_turns"),
    ("model_profiles", "connection_id", "model_connections"),
    ("agent_model_bindings", "agent_id", "organization_agents"),
    ("agent_model_bindings", "model_id", "model_profiles"),
    ("model_runs", "agent_id", "organization_agents"),
    ("model_runs", "tool_grant_id", "tool_grants"),
    ("model_unknown_closures", "run_id", "model_runs"),
    ("task_qa_jobs", "receipt_run_id", "task_qa_trusted_receipts", "run_id"),
    ("task_qa_reviews", "job_id", "task_qa_jobs", "job_id"),
    ("tool_grants", "agent_id", "organization_agents"),
    ("tool_invocations", "run_id", "model_runs"),
    ("tool_invocations", "grant_id", "tool_grants"),
    ("model_run_state_events", "run_id", "model_runs"),
    ("model_run_calls", "run_id", "model_runs"),
    ("mission_plan_revisions", "mission_id", "missions"),
    ("plan_clarifications", "mission_id", "missions"),
    ("model_runs", "price_revision_id", "model_price_revisions"),
    ("model_runs", "capacity_revision_id", "model_capacity_revisions"),
    ("model_budget_reservations", "run_id", "model_runs"),
    ("model_price_revisions", "connection_id", "model_connections"),
    ("model_price_revisions", "model_profile_id", "model_profiles"),
    ("model_capacity_revisions", "connection_id", "model_connections"),
    ("model_capacity_revisions", "model_profile_id", "model_profiles"),
    ("repository_checkouts", "source_id", "repository_sources"),
    ("git_worktrees", "checkout_id", "repository_checkouts"),
    ("mission_planning_jobs", "mission_id", "missions"),
    ("goal_mission_links", "goal_id", "workspace_goals"),
    ("goal_mission_links", "mission_id", "missions"),
    ("mission_plan_model_runs", "mission_id", "missions"),
    ("mission_plan_model_runs", "turn_id", "conversation_turns"),
    ("mission_plan_model_runs", "run_id", "model_runs"),
    ("mission_approvals", "mission_id", "missions"),
    ("mission_executions", "mission_id", "missions"),
    ("mission_executions", "worktree_id", "git_worktrees"),
    ("organization_memberships", "team_id", "organization_teams"),
    ("organization_memberships", "agent_id", "organization_agents"),
    ("organization_relations", "source_id", "organization_agents"),
    ("organization_relations", "target_id", "organization_agents"),
    ("mission_owners", "mission_id", "missions"),
    ("mission_owners", "agent_id", "organization_agents"),
    ("collaboration_requests", "mission_id", "missions"),
    ("collaboration_requests", "parent_id", "collaboration_requests"),
    ("collaboration_requests", "from_agent_id", "organization_agents"),
    ("collaboration_requests", "to_agent_id", "organization_agents"),
    ("collaboration_runs", "collaboration_id", "collaboration_requests"),
    ("active_skills", "revision_id", "skill_revisions"),
    ("skill_activation_events", "previous_revision_id", "skill_revisions"),
    ("skill_activation_events", "new_revision_id", "skill_revisions"),
    ("skill_improvements", "project_id", "projects"),
    ("skill_improvements", "source_event_id", "mission_task_events"),
    ("skill_improvements", "base_revision_id", "skill_revisions"),
    ("skill_improvements", "applied_revision_id", "skill_revisions"),
    ("skill_improvements", "proposal_turn_id", "conversation_turns"),
    ("skill_improvements", "baseline_turn_id", "conversation_turns"),
    ("skill_improvements", "candidate_turn_id", "conversation_turns"),
    ("process_improvements", "project_id", "projects"),
    ("mission_patch_drafts", "mission_id", "missions"),
    ("mission_patch_drafts", "worktree_id", "git_worktrees"),
    ("qa_static_audits", "execution_id", "mission_executions"),
    ("qa_static_audits", "mission_id", "missions"),
    ("qa_static_audits", "worktree_id", "git_worktrees"),
    ("mission_tasks", "mission_id", "missions"),
    ("mission_tasks", "origin_turn_id", "conversation_turns"),
    ("mission_tasks", "owner_agent_id", "organization_agents"),
    ("mission_task_dependencies", "mission_id", "missions"),
    ("mission_task_dependencies", "task_id", "mission_tasks"),
    ("mission_task_dependencies", "prerequisite_id", "mission_tasks"),
    ("mission_task_consultations", "mission_id", "missions"),
    ("mission_task_consultations", "task_id", "mission_tasks"),
    ("mission_task_consultations", "collaboration_id", "collaboration_requests"),
    ("mission_task_consultations", "delegation_return_id", "mission_task_delegation_returns", "collaboration_id"),
    ("mission_task_events", "mission_id", "missions"),
    ("mission_task_events", "task_id", "mission_tasks"),
    ("mission_task_work_reports", "task_id", "mission_tasks"),
    ("mission_task_work_reports", "artifact_id", "managed_artifacts"),
    ("manual_task_progress_events", "task_id", "mission_tasks"),
    ("mission_task_dispatches", "mission_id", "missions"),
    ("mission_task_dispatches", "task_id", "mission_tasks"),
    ("mission_task_dispatches", "consultation_id", "mission_task_consultations"),
    ("mission_task_interactions", "collaboration_id", "collaboration_requests"),
    ("mission_task_interactions", "mission_id", "missions"),
    ("mission_task_interactions", "task_id", "mission_tasks"),
    ("mission_task_interactions", "child_task_id", "mission_tasks"),
    ("mission_task_delegation_returns", "collaboration_id", "collaboration_requests"),
    ("mission_task_delegation_returns", "collaboration_id", "mission_task_interactions", "collaboration_id"),
    ("mission_task_delegation_returns", "mission_id", "missions"),
    ("mission_task_delegation_returns", "parent_task_id", "mission_tasks"),
    ("mission_task_delegation_returns", "child_task_id", "mission_tasks"),
    ("mission_task_deliveries", "mission_id", "missions"),
    ("mission_task_deliveries", "task_id", "mission_tasks"),
    ("mission_task_deliveries", "worktree_id", "git_worktrees"),
    ("mission_task_deliveries", "patch_id", "mission_patch_drafts"),
    ("mission_task_deliveries", "execution_id", "mission_executions"),
)


def _audit_receipt_storage(connection, installed_columns) -> dict:
    table = TaskQAReceiptRow.__table__
    keys = ("run_id", "workspace_id", "mission_id", "task_id", "execution_id")
    receipt_columns = keys + ("signer_key_id", "receipt_sha256", "receipt_json")
    result = {"link": "task_qa_trusted_receipts->stored_canonical_payload"}
    if not set(receipt_columns) <= installed_columns.get(table.name, set()):
        return {**result, "status": "NOT_RUN", "reason": "COLUMN_NOT_INSTALLED"}
    corrupt = 0
    statement = select(*(table.c[key] for key in receipt_columns))
    for row in connection.execute(statement.execution_options(yield_per=128)).mappings():
        try:
            receipt = json.loads(row["receipt_json"])
            encoded = _canonical(receipt)
            valid = (isinstance(receipt, dict) and all(receipt.get(key) == row[key] for key in keys)
                and receipt["attestation"]["key_id"] == row["signer_key_id"]
                and hashlib.sha256(encoded).hexdigest() == row["receipt_sha256"]
                and row["receipt_json"] == encoded.decode("utf-8"))
        except (KeyError, ValueError, TypeError, RecursionError):
            valid = False
        corrupt += int(not valid)
    return {**result, "status": "FAIL" if corrupt else "PASS", "payload_mismatch_count": corrupt}


def audit_links():
    """Cover scoped references to unique row IDs and explicit business links."""
    links = {(child, column, parent, target[0] if target else "id")
             for child, column, parent, *target in LINKS}
    for table in metadata.tables.values():
        if "workspace_id" not in table.c or table.name in {"workspaces", "security_audit_events"}:
            continue
        links.add((table.name, "workspace_id", "workspaces", "id"))
        for constraint in table.foreign_key_constraints:
            for element in constraint.elements:
                target = element.column
                # A composite primary key component is not a globally unique
                # row ID. Those business links require an explicit full-scope rule.
                if (element.parent.name != "workspace_id" and target.primary_key
                        and len(target.table.primary_key.columns) == 1):
                    links.add((table.name, element.parent.name, target.table.name, target.name))
    return sorted(links)


def _audit_scoped_composite_links(connection, installed_columns):
    """Check declared composite scope without treating one key part as unique."""
    for child in metadata.sorted_tables:
        if "workspace_id" not in child.c:
            continue
        for constraint in sorted(child.foreign_key_constraints, key=lambda fk: fk.name or ""):
            if len(constraint.elements) < 2:
                continue
            parent = constraint.referred_table
            local_names = [element.parent.name for element in constraint.elements]
            remote_names = [element.column.name for element in constraint.elements]
            label = f"{child.name}.({','.join(local_names)})->{parent.name}.({','.join(remote_names)})"
            if (not set(local_names) <= installed_columns.get(child.name, set())
                    or not set(remote_names) <= installed_columns.get(parent.name, set())):
                yield {"link": label, "status": "NOT_RUN", "reason": "COLUMN_NOT_INSTALLED"}
                continue
            target = parent.alias("composite_target")
            full_match = and_(*(child.c[left] == target.c[right]
                                for left, right in zip(local_names, remote_names, strict=True)))
            count = connection.scalar(
                select(func.count()).select_from(child)
                .where(*(child.c[name].is_not(None) for name in local_names),
                       ~select(1).select_from(target).where(full_match).correlate(child).exists())
            )
            yield {"link": label, "status": "FAIL" if count else "PASS",
                   "orphan_count": 0, "cross_workspace_count": 0, "scope_mismatch_count": count}


def audit(engine) -> dict:
    inspector = inspect(engine)
    present = set(inspector.get_table_names())
    installed_columns = {name: {column["name"] for column in inspector.get_columns(name)} for name in present}
    checks = []
    duplicate_checks = []
    target_claims = []
    with engine.connect() as connection:
        # Audit events record the requested target, even when the request is denied
        # or an authorized attempt never reaches a Workspace handler.
        audit_table = metadata.tables["security_audit_events"]
        workspace_table = metadata.tables["workspaces"]
        target_claim = {"link": "security_audit_events.workspace_id->workspaces.id"}
        if ("workspace_id" in installed_columns.get(audit_table.name, set()) and
                "id" in installed_columns.get(workspace_table.name, set())):
            requested = audit_table.c.workspace_id
            target = workspace_table.c.id
            target_claim.update(status="PASS", absent_target_count=connection.scalar(
                select(func.count()).select_from(audit_table.outerjoin(workspace_table, requested == target))
                .where(requested.is_not(None), target.is_(None))))
        else:
            target_claim.update(status="NOT_RUN", reason="COLUMN_NOT_INSTALLED")
        target_claims.append(target_claim)
        for child_name, column_name, parent_name, parent_key in audit_links():
            label = f"{child_name}.{column_name}->{parent_name}.{parent_key}"
            static_qa_binding = child_name == "qa_static_audits" and column_name == "execution_id"
            collaboration_parent = child_name == "collaboration_requests" and column_name == "parent_id"
            return_interaction = (child_name == "mission_task_delegation_returns" and
                                  parent_name == "mission_task_interactions")
            standalone_parent = child_name in {"manual_task_goals", "manual_task_dependencies"} and parent_name == "mission_tasks"
            exact_columns = {
                ("goal_observation_review_events", "observation_id"): ("goal_id",),
                ("active_skills", "revision_id"): ("slug",),
                ("skill_activation_events", "previous_revision_id"): ("slug",),
                ("skill_activation_events", "new_revision_id"): ("slug",),
                ("skill_improvements", "base_revision_id"): ("slug",),
                ("skill_improvements", "applied_revision_id"): ("slug",),
                ("mission_task_work_reports", "task_id"): ("plan_sha256",),
                ("task_qa_jobs", "receipt_run_id"): ("mission_id", "task_id", "execution_id"),
                ("task_qa_reviews", "job_id"): ("receipt_run_id",),
                ("mission_task_dispatches", "consultation_id"): ("task_id",),
                ("mission_task_deliveries", "patch_id"): ("worktree_id",),
                ("mission_task_deliveries", "execution_id"): ("worktree_id",),
                ("mission_plan_model_runs", "turn_id"): ("run_id",),
            }.get((child_name, column_name), ())
            if child_name not in present or parent_name not in present:
                checks.append({"link": label, "status": "NOT_RUN", "reason": "TABLE_NOT_INSTALLED"})
                continue
            workspace_scoped = all("workspace_id" in metadata.tables[table].c
                                   for table in (child_name, parent_name))
            if (column_name not in installed_columns[child_name] or parent_key not in installed_columns[parent_name] or
                    (workspace_scoped and any("workspace_id" not in installed_columns[table]
                                              for table in (child_name, parent_name))) or
                    (static_qa_binding and
                     any(not {"mission_id", "worktree_id"} <= installed_columns[table]
                         for table in (child_name, parent_name))) or
                    (standalone_parent and "mission_id" not in installed_columns[parent_name]) or
                    any(not set(exact_columns) <= installed_columns[table]
                        for table in (child_name, parent_name)) or
                    (collaboration_parent and not {"mission_id", "from_agent_id", "to_agent_id"}
                     <= installed_columns[child_name]) or
                    (return_interaction and
                     (not {"parent_task_id", "child_task_id"} <= installed_columns[child_name] or
                      not {"task_id", "child_task_id"} <= installed_columns[parent_name])) or
                    (child_name.startswith("mission_task_") and column_name != "mission_id" and
                     "mission_id" in metadata.tables[child_name].c and
                     "mission_id" in metadata.tables[parent_name].c and
                     ("mission_id" not in installed_columns[child_name] or
                      "mission_id" not in installed_columns[parent_name])) or
                    (child_name == "mission_task_consultations" and column_name == "delegation_return_id" and
                     ("task_id" not in installed_columns[child_name] or
                      "parent_task_id" not in installed_columns[parent_name]))):
                checks.append({"link": label, "status": "NOT_RUN", "reason": "COLUMN_NOT_INSTALLED"})
                continue
            child, parent = metadata.tables[child_name], metadata.tables[parent_name].alias("parent")
            if child_name == "project_conversations" and parent_name == "project_checkouts":
                fields = ("workspace_id", "project_id", "checkout_id")
                count = connection.scalar(select(func.count()).select_from(child.outerjoin(parent,
                    and_(*(child.c[field] == parent.c[field] for field in fields)))).where(
                        child.c.checkout_id.is_not(None), parent.c.checkout_id.is_(None)))
                checks.append({"link": label, "status": "FAIL" if count else "PASS",
                               "orphan_count": count, "cross_workspace_count": 0, "scope_mismatch_count": 0})
                continue
            key = child.c[column_name]
            target = parent.c[parent_key]
            orphan = connection.scalar(select(func.count()).select_from(child.outerjoin(parent, key == target))
                                       .where(key.is_not(None), target.is_(None)))
            mismatched = 0
            if workspace_scoped and column_name != "workspace_id":
                mismatched = connection.scalar(select(func.count()).select_from(child.join(parent, key == target))
                                               .where(key.is_not(None), child.c.workspace_id != parent.c.workspace_id))
            scope_mismatch = 0
            scope_rules = []
            scope_rules.extend(child.c[name].is_distinct_from(parent.c[name]) for name in exact_columns)
            if static_qa_binding:
                scope_rules.extend(child.c[name] != parent.c[name] for name in ("mission_id", "worktree_id"))
            if standalone_parent:
                scope_rules.append(parent.c.mission_id.is_not(None))
            if collaboration_parent:
                scope_rules.extend((child.c.mission_id.is_distinct_from(parent.c.mission_id),
                                    child.c.from_agent_id != parent.c.to_agent_id))
            if return_interaction:
                scope_rules.extend((child.c.parent_task_id != parent.c.task_id,
                                    child.c.child_task_id.is_distinct_from(parent.c.child_task_id)))
            if (child_name.startswith("mission_task_") and column_name != "mission_id" and
                    "mission_id" in child.c and "mission_id" in parent.c):
                # A missing historical Mission claim is valid for standalone
                # Tasks; a present claim cannot match a Task with no Mission.
                scope_rules.append(child.c.mission_id.is_not(None) &
                                   (parent.c.mission_id.is_(None) | (child.c.mission_id != parent.c.mission_id)))
            if child_name == "mission_task_consultations" and column_name == "delegation_return_id":
                scope_rules.append(child.c.task_id != parent.c.parent_task_id)
            if scope_rules:
                scope_mismatch = connection.scalar(select(func.count()).select_from(
                    child.join(parent, key == target)).where(key.is_not(None), or_(*scope_rules)))
            checks.append({"link": label, "status": "FAIL" if orphan or mismatched or scope_mismatch else "PASS",
                           "orphan_count": orphan, "cross_workspace_count": mismatched,
                           "scope_mismatch_count": scope_mismatch})
        checks.extend(_audit_scoped_composite_links(connection, installed_columns))
        for table_name, table in metadata.tables.items():
            for constraint in table.constraints:
                if not isinstance(constraint, UniqueConstraint):
                    continue
                names = [column.name for column in constraint.columns]
                label = f"{table_name}.{constraint.name or ','.join(names)}"
                if table_name not in present or not set(names) <= installed_columns[table_name]:
                    duplicate_checks.append({"constraint": label, "status": "NOT_RUN",
                                             "reason": "COLUMN_NOT_INSTALLED"})
                    continue
                # SQL uniqueness permits multiple NULLs. Count only key tuples
                # whose columns are all present, without returning key values.
                keys = [table.c[name] for name in names]
                groups = (select(func.count().label("n")).select_from(table)
                          .where(*(key.is_not(None) for key in keys))
                          .group_by(*keys).having(func.count() > 1).subquery())
                count = connection.scalar(select(func.count()).select_from(groups))
                duplicate_checks.append({"constraint": label,
                                         "status": "FAIL" if count else "PASS",
                                         "duplicate_group_count": count})
        checks.append(_audit_receipt_storage(connection, installed_columns))
    all_checks = checks + duplicate_checks + target_claims
    return {"schema": "data-integrity-audit-v2", "checked_at": datetime.now(timezone.utc).isoformat(),
            "overall": "FAIL" if any(item["status"] == "FAIL" for item in all_checks) else
                       "PARTIAL" if any(item["status"] == "NOT_RUN" for item in all_checks) else "PASS",
            "checks": checks, "duplicate_checks": duplicate_checks, "target_claims": target_claims}


def main() -> int:
    engine = create_engine(database_url(), pool_pre_ping=True)
    try:
        result = audit(engine)
    finally:
        engine.dispose()
    output = Path(".local/acceptance")
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    if output.is_symlink():
        raise RuntimeError("Audit directory cannot be a symlink")
    os.chmod(output, 0o700)
    target = output / ("data-integrity-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json")
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    all_checks = result["checks"] + result["duplicate_checks"] + result["target_claims"]
    print(json.dumps({"artifact": str(target), "overall": result["overall"],
                      "passed": sum(row["status"] == "PASS" for row in all_checks),
                      "failed": sum(row["status"] == "FAIL" for row in all_checks),
                      "not_run": sum(row["status"] == "NOT_RUN" for row in all_checks)}))
    return 1 if result["overall"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
