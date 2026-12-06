# E-FND-01 — Authoritative resource and revision inventory

Status: implementation brief and source inventory. Mutable generations, immutable revisions and live operational state have separate owners.

## Objective

Name the existing source of truth, its scope boundary, mutation/version mechanism, retained history and migration owner before adding a workspace registry or GitOps abstraction. Reuse these records; do not mirror them into a second registry.

## Authoritative inventory

| Domain | Current source of truth | History / version semantics | Relevant migration lineage |
| --- | --- | --- | --- |
| Agent profiles and organization | AgentProfileRow, AgentProfileRevisionRow, OrganizationTeamRow, OrganizationMembershipRow, OrganizationRelationRow; organization.py and resource_history.py | Optimistic versions fence current Agent/team edits. Immutable Agent profile revisions start at the stored current generation and continue on recorded edits. Operational membership remains live. | 0001_initial_schema, 0050_organization_scope_fk, 0119_agent_profile_revisions |
| Blueprints and team templates | Code-defined blueprints in catalog.py; OrganizationTemplateRow via organization.py and config_resource_adapters.py | Template application retains its origin and version. The native configuration adapter verifies the exact template hash and Skill references. Human grants and session state stay live. | 0061_team_template_origin |
| Skills | SkillRevisionRow, ActiveSkillRow, SkillActivationEventRow; skills_api.py | Content revisions are immutable and fingerprinted. Active pointers change through recorded activation events. Package parsing and detached signatures establish distinct provenance; current trust and tool authority are checked separately. | 0002_versioned_skills, 0087_skill_improvements, 0136_skill_package_format, 0137_signed_skill_packages |
| Model providers and profiles | ModelConnectionRow, ModelProfileRow, AgentModelBindingRow; routes in model_connections.py, model_profiles.py | Connection/profile/binding are mutable, version-checked state. Provider credentials are secret material and must never enter a workspace config tree or public diff. | 0009_model_connections, 0010_model_profiles, 0011_agent_model_bindings, 0101_model_compatibility |
| Pricing, capacity and budgets | ModelPriceRevisionRow, ModelCapacityRevisionRow, ModelBudgetRow, ModelBudgetReservationRow | Price/capacity use immutable revisions; current budget policy and reservations are live accounting state. A config snapshot pins references, not credentials or balances. | 0012_model_budgets, 0014_model_prices, 0027_model_capacity_policy, 0077_model_profile_confirmation, 0079_model_credit_budgets |
| Model runs and receipts | ModelRunRow, ModelRunCallRow, ModelRunStateEventRow, ModelUnknownCloseRow; model_runs.py, run_inspection.py | Admission is versioned; call receipts and state events record actual transitions. Unknown outcomes and closures are distinct from success. | 0013_model_runs, 0019_conversation_run_link, 0038_model_run_state_events, 0041_model_unknown_closures, 0073_model_run_calls |
| MCP catalog and tool authority | McpServerRow; ToolGrantRow, ToolInvocationRow; mcp_registry.py, tool_invocation.py | Catalog metadata is version-checked; grants are live, revocable authority; invocations/receipts are evidence. A discovered schema is not a grant. | 0034_scoped_read_tools, 0040_model_run_tool_grant, 0058_registry_workspace_scope_fk, 0100_mcp_server_catalog |
| Knowledge sources | KnowledgeSourceRow, KnowledgeRevisionRow, KnowledgeChunkRow, KnowledgeImportRow; knowledge routes | Source content has explicit revisions; chunks/indexes are derived and rebuildable. Visibility and source revocation are live constraints on reads. | 0021_knowledge_sources, 0023_knowledge_scope_fk, 0031_knowledge_chunks_v1, 0037_knowledge_file_parsers, 0064_knowledge_import_jobs, 0088_knowledge_improvements, 0095_agent_knowledge_policy |
| Memory | MemoryRecordRow, MemoryRevisionRow; memory routes | Revisions preserve content lineage; current visibility, expiry and forgetting/revocation remain live. A proposal is not trusted memory. | 0029_memory_records, 0063_memory_message_excerpts |
| Identity and audit | WorkspaceMemberRow, SessionRow, SecurityAuditRow; security.py and security_models.py; IdentityPolicyRevisionRow, ManagedMembershipRow and ServiceGrantRow in the managed and service identity models | Current grants, sessions, revocation and logout are live authority. Managed identity policy revisions preserve approved policy history. Audit events record actions. Configuration references exclude credentials and bearer/refresh tokens. | 0003_security_identity, 0102_security_audit_history, 0103_browser_session_inventory, 0115_managed_identity, 0116_service_identity, 0117_provider_logout |
| Projects and goals | ProjectRow, project membership/executor/checkout rows, GoalRow, observations and schedules | Project and goal metadata is mutable with version checks; project/checkout scope and memberships are live access constraints. | 0046_workspace_projects, 0047_project_work_links, 0048_workspace_goals, 0069_goal_review, 0072_project_execution_scope, 0075_goal_schedules |
| Missions, tasks and delivery | MissionRow, plan revisions, MissionTaskRow, task events, patch/QA/report/delivery rows; mission/task services | Mission plan revisions, task transitions, patch drafts, QA receipts, work reports and deliveries have distinct provenance. A report is not an accepted delivery. | 0035_mission_plan_revisions, 0036_mission_plan_task_dag, 0066_execution_control, 0076_task_qa_artifacts, 0094_mission_task_work_reports |
| Managed artifacts and documents | ManagedArtifactRow via managed_artifacts.py; MissionContractRevisionRow, MissionCriterionEvidenceRow, MissionDocumentOutputRow and MissionDocumentReviewRow via mission_contracts.py and mission_documents.py | Managed bytes are checked against the stored digest and current visibility. Document revisions and reviews bind the exact approved contract, output and supporting evidence. Deleted or inaccessible content loses its read/download authority. | 0030_managed_text_artifacts, 0107_mission_contracts_and_documents |
| Workflow and routine | RoutineRow and RoutineVersionRow via routines.py; RoutineOccurrenceRow and RoutineRunAdmissionRow through the scheduler and routine admission | Routine definitions have exact reviewed versions. The current adapter references those versions. Occurrences, reservations, Run state and output evidence stay operational. | 0122_routine_contract, 0124_routine_occurrences, 0135_routine_run_admissions |
| Evaluation and execution policy | EvaluationSuiteRow, EvaluationRunRow and EvaluationRunReviewRow in m7_evaluation_models.py; the reviewed policy boundary in company_constitution.py | Evaluation definitions, results and reviews preserve their exact provenance. Current policy intersects live authority. Evaluation evidence does not grant execution rights. | 0129_native_evaluations, 0132_skill_eval_suites, 0134_improvement_changes |
| External effects | ExternalOperationRow and operation receipts; external_operations.py | Propose/approve/reconcile is a versioned state machine; approval and current target/scope are rechecked before an effect. | 0074_external_operations |
| Repository execution | RepositorySourceRow, RepositoryCheckoutRow, GitWorktreeRow; repository workers | Source/checkout/worktree state is scoped and operational; it is not yet a complete workspace configuration history or release registry. | 0052_repository_scope_fk |
| Native configuration repository | WorkspaceConfigCommitRow, WorkspaceConfigBranchRow, WorkspaceConfigRefEventRow via config_repository.py; WorkspaceConfigChangeRow and WorkspaceConfigReviewRow via config_changes.py | Commits pin existing versioned definitions. Branch changes use expected generation and record ref events. Reviewed changes retain exact base and proposed tree. Resource services remain authoritative for their contents. | 0120_config_repository, 0121_config_changes |
| Configuration releases and checked admission | WorkspaceConfigReleaseRow, WorkspaceConfigChannelEventRow and NativeRunConfigurationPinRow via config_releases.py and config_run_pins.py | Immutable release and per-Run configuration pins preserve provenance. Channel events record candidate selection. Selection alone does not activate runtime, alter grants or restore secrets. | 0123_config_releases |

## Ownership and extension boundary

- Existing domain services own business state and authorization. The native configuration repository resolves only the resource types implemented by its typed adapters. Other proposed resource families need explicit adapters and current visibility checks before their use in a commit.
- Immutable history is available for recorded Agent profile generations, Skills, Knowledge, model pricing/capacity, plans, selected delivery evidence, routine definitions and native configuration commits. Team membership, MCP catalog current state, Projects, sessions, revocation and budgets retain their live or event-backed semantics.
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
