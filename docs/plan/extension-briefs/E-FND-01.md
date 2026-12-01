# E-FND-01 — Authoritative resource and revision inventory

Status: implementation brief and source inventory. This is a read-only inventory of the current application; it does not claim that every mutable row already has immutable history.

## Objective

Name the existing source of truth, its scope boundary, mutation/version mechanism, retained history and migration owner before adding a workspace registry or GitOps abstraction. Reuse these records; do not mirror them into a second registry.

## Authoritative inventory

| Domain | Current source of truth | History / version semantics | Relevant migration lineage |
| --- | --- | --- | --- |
| Agent profiles and organization | AgentProfileRow, OrganizationTeamRow, OrganizationMembershipRow, OrganizationRelationRow, OrganizationTemplateRow; routes in organization.py | Agent/team rows use optimistic versions for mutable profile changes; template applications retain template origin/revision data. Team membership is live authorization context, not a historical snapshot. | 0001_initial_schema, 0050_organization_scope_fk, 0061_team_template_origin |
| Skills | SkillRevisionRow, ActiveSkillRow, SkillActivationEventRow; routes in skills_api.py | Content revisions are immutable and fingerprinted; active pointer changes are explicit activation/deactivation events. | 0002_versioned_skills, 0087_skill_improvements |
| Model providers and profiles | ModelConnectionRow, ModelProfileRow, AgentModelBindingRow; routes in model_connections.py, model_profiles.py | Connection/profile/binding are mutable, version-checked state. Provider credentials are secret material and must never enter a workspace config tree or public diff. | 0009_model_connections, 0010_model_profiles, 0011_agent_model_bindings, 0101_model_compatibility |
| Pricing, capacity and budgets | ModelPriceRevisionRow, ModelCapacityRevisionRow, ModelBudgetRow, ModelBudgetReservationRow | Price/capacity use immutable revisions; current budget policy and reservations are live accounting state. A config snapshot pins references, not credentials or balances. | 0012_model_budgets, 0014_model_prices, 0027_model_capacity_policy, 0077_model_profile_confirmation, 0079_model_credit_budgets |
| Model runs and receipts | ModelRunRow, ModelRunCallRow, ModelRunStateEventRow, ModelRunUnknownClosureRow; model_runs.py, run_inspection.py | Admission is versioned; call receipts and state events record actual transitions. Unknown outcomes and closures are distinct from success. | 0013_model_runs, 0019_conversation_run_link, 0038_model_run_state_events, 0041_model_unknown_closures, 0073_model_run_calls |
| MCP catalog and tool authority | McpServerRow; ToolGrantRow, ToolInvocationRow; mcp_registry.py, tool_invocation.py | Catalog metadata is version-checked; grants are live, revocable authority; invocations/receipts are evidence. A discovered schema is not a grant. | 0034_scoped_read_tools, 0040_model_run_tool_grant, 0058_registry_workspace_scope_fk, 0100_mcp_server_catalog |
| Knowledge sources | KnowledgeSourceRow, KnowledgeRevisionRow, KnowledgeChunkRow, KnowledgeImportRow; knowledge routes | Source content has explicit revisions; chunks/indexes are derived and rebuildable. Visibility and source revocation are live constraints on reads. | 0021_knowledge_sources, 0023_knowledge_scope_fk, 0031_knowledge_chunks_v1, 0037_knowledge_file_parsers, 0064_knowledge_import_jobs, 0088_knowledge_improvements, 0095_agent_knowledge_policy |
| Memory | MemoryRecordRow, MemoryRevisionRow; memory routes | Revisions preserve content lineage; current visibility, expiry and forgetting/revocation remain live. A proposal is not trusted memory. | 0029_memory_records, 0063_memory_message_excerpts |
| Identity and audit | WorkspaceMemberRow, SessionRow, SecurityAuditRow; security.py, security_models.py | Membership role and active session are live authority; audit events are append-only evidence. Only token hashes are persisted; bearer/refresh tokens are not stored. | 0003_security_identity, 0102_security_audit_history, 0103_browser_session_inventory |
| Projects and goals | ProjectRow, project membership/executor/checkout rows, GoalRow, observations and schedules | Project and goal metadata is mutable with version checks; project/checkout scope and memberships are live access constraints. | 0046_workspace_projects, 0047_project_work_links, 0048_workspace_goals, 0069_goal_review, 0072_project_execution_scope, 0075_goal_schedules |
| Missions, tasks and delivery | MissionRow, plan revisions, MissionTaskRow, task events, patch/QA/report/delivery rows; mission/task services | Mission plan revisions, task transitions, patch drafts, QA receipts, work reports and deliveries have distinct provenance. A report is not an accepted delivery. | 0035_mission_plan_revisions, 0036_mission_plan_task_dag, 0066_execution_control, 0076_task_qa_artifacts, 0094_mission_task_work_reports |
| External effects | ExternalOperationRow and operation receipts; external_operations.py | Propose/approve/reconcile is a versioned state machine; approval and current target/scope are rechecked before an effect. | 0074_external_operations |
| Repository execution | RepositorySourceRow, RepositoryCheckoutRow, GitWorktreeRow; repository workers | Source/checkout/worktree state is scoped and operational; it is not yet a complete workspace configuration history or release registry. | 0052_repository_scope_fk |

## Ownership and extension boundary

- Existing domain services own business state and authorization. A future native registry may reference these records through typed scoped references; it must not copy their secrets or silently replace their live state.
- Immutable history is already available for Skills, Knowledge, model pricing/capacity, plans, model runs, audit, QA and selected delivery records. Agent profile, team membership, MCP catalog, project and budget current-state rows remain mutable or event-backed; do not claim a complete historical revision model for them.
- Derived indexes, cached catalogs, previews and worker observations are not authoritative revisions.
- Scope keys must include workspace_id; project, mission, agent, run, artifact and checkout identifiers must be resolved through their owning workspace and current visibility checks.

## Acceptance and negative cases

1. Every proposed registry resource maps to one row/service above or is explicitly declared a new native resource.
2. A revision/ref points to the exact current domain revision/hash; no duplicate source-of-truth table is introduced.
3. Secret material, session tokens, provider credentials, private conversation bodies and raw runtime environment values are excluded from versioned exports.
4. A cross-workspace reference, revoked source, deleted artifact or inaccessible revision fails closed.
5. Unknown schema versions and legacy records without revision identity are explicit; no synthetic history is backfilled.

## Gate evidence

- plan: python3 scripts/program_plan.py validate and reviewed source/migration mapping.
- docs: strict MkDocs build and checked repository links.
- Source checkpoint: the exact commit named by the completion receipt in program-progress.json.
