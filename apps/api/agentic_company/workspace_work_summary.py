"""Scoped, bounded business-work counts; never infer running agents from task state."""
from collections import Counter

from sqlalchemy import and_, func, or_, select

from agentic_company.db import AgentProfileRow, ConversationRow, ConversationTurnRow, ModelRunRow, ProjectRow
from agentic_company.project_scope_models import ProjectConversationRow, ProjectExecutorRow, ProjectRunRow
from agentic_company.security_models import WorkspaceMemberRow

COLUMNS = ("todo", "progress", "review", "attention", "outcomes")
PLAN_ATTENTION = {"earlier_plan", "plan_review", "attempts_exhausted"}
QA_REVIEW = {"functional_qa_ready_for_independent_review", "functional_qa_failed"}
QA_PRESERVE = {"review_accepted", "queued", "leased"}


def prepare_summary_snapshot(session):
    """Use one database read snapshot for the first page and its bounded summary."""
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    elif dialect == "sqlite":
        connection = session.connection()
        # sqlite3 legacy transaction mode does not start a DB transaction on SELECT.
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")
    else:
        raise RuntimeError("Work summaries require a supported snapshot backend")


def work_column(state, readiness, waits, assignment, qa):
    """Match the current Work board projection, not a generic completion model."""
    if readiness in PLAN_ATTENTION or assignment:
        column = "attention"
    elif readiness == "ready_to_start":
        column = "todo"
    elif waits and state in {"pending", "human_in_progress"}:
        column = "attention"
    else:
        column = {
            "pending": "todo",
            "active": "progress",
            "human_in_progress": "progress",
            "review_ready": "review",
            "reviewed": "outcomes",
            "human_reported_done": "outcomes",
            "needs_changes": "attention",
            "blocked": "attention",
        }.get(state, "attention")
    qa_state = qa.get("state") if qa else None
    if qa_state in QA_REVIEW:
        return "review"
    if qa_state and qa_state not in QA_PRESERVE:
        return "attention"
    return column


def summarize_work(session, wid, rows, readiness, waits, assignments, qa, *,
                   actor_principal_id, scanned_count, complete, scan_limit, observed_at, filters):
    """Count only filtered work and actor-owned model runs in one read snapshot.

    The extra row used to detect truncation must never enter these counts.
    Model-run counts are joined through private conversations owned by the
    current principal; no other actor's private run state is exposed.
    """
    raw_states = Counter()
    columns = dict.fromkeys(COLUMNS, 0)
    agent_counts = {}
    qa_states = Counter()
    for row in rows:
        raw_states[row.state] += 1
        current_qa = qa.get(row.id)
        column = work_column(row.state, readiness.get(row.id), waits.get(row.id, 0),
                             assignments.get(row.id), current_qa)
        columns[column] += 1
        if current_qa and current_qa.get("state"):
            qa_states[current_qa["state"]] += 1
        if row.owner_agent_id and not row.owner_principal_id:
            entry = agent_counts.setdefault(row.owner_agent_id, {
                "task_count": 0, "board_counts": dict.fromkeys(COLUMNS, 0),
            })
            entry["task_count"] += 1
            entry["board_counts"][column] += 1

    profiles = {}
    run_counts = {}
    run_states = {"queued": 0, "dispatching": 0, "unknown": 0, "completed": 0, "cancelled": 0, "other": 0}
    if agent_counts:
        profiles = dict(session.execute(select(AgentProfileRow.id, AgentProfileRow.enabled).where(
            AgentProfileRow.workspace_id == wid, AgentProfileRow.id.in_(agent_counts),
        )).all())
        if actor_principal_id:
            scope = ProjectConversationRow
            binding = ProjectRunRow
            executor = ProjectExecutorRow
            project_access = select(executor.project_id).join(ProjectRow, and_(
                ProjectRow.workspace_id == executor.workspace_id,
                ProjectRow.id == executor.project_id,
                ProjectRow.status == "active",
            )).where(
                executor.workspace_id == wid,
                executor.project_id == scope.project_id,
                executor.principal_id == actor_principal_id,
                executor.enabled.is_(True),
                binding.workspace_id == wid,
                binding.conversation_id == scope.conversation_id,
                binding.executor_version == executor.version,
            )
            if actor_principal_id != "local-operator":
                project_access = project_access.where(select(WorkspaceMemberRow.principal_id).where(
                    WorkspaceMemberRow.workspace_id == wid,
                    WorkspaceMemberRow.principal_id == actor_principal_id,
                    WorkspaceMemberRow.role.in_(("editor", "reviewer", "admin")),
                ).exists())
            run_query = (
                select(ModelRunRow.agent_id, ModelRunRow.state, func.count(ModelRunRow.id))
                .join(ConversationTurnRow, ConversationTurnRow.run_id == ModelRunRow.id)
                .join(ConversationRow, ConversationRow.id == ConversationTurnRow.conversation_id)
                .outerjoin(scope, scope.conversation_id == ConversationRow.id)
                .outerjoin(binding, binding.run_id == ModelRunRow.id)
                .where(
                    ModelRunRow.workspace_id == wid,
                    ConversationTurnRow.workspace_id == wid,
                    ConversationRow.workspace_id == wid,
                    ConversationRow.owner_principal_id == actor_principal_id,
                    ConversationRow.agent_id == ModelRunRow.agent_id,
                    ModelRunRow.agent_id.in_(agent_counts),
                    or_(
                        and_(scope.conversation_id.is_(None), binding.run_id.is_(None)),
                        and_(scope.workspace_id == wid, project_access.correlate(scope, binding).exists()),
                    ),
                )
            )
            # Project-filtered work must not expose the same Agent's runs from
            # another project. Private conversation ownership is still required.
            project_id = filters.get("project_id")
            if project_id:
                run_query = run_query.where(scope.project_id == project_id)
            run_rows = session.execute(
                run_query.group_by(ModelRunRow.agent_id, ModelRunRow.state)
            ).all()
            for agent_id, state, count in run_rows:
                key = state if state in run_states else "other"
                run_states[key] += count
                counts = run_counts.setdefault(agent_id, dict.fromkeys(run_states, 0))
                counts[key] += count
    for counts in run_counts.values():
        counts["admitted"] = counts["queued"] + counts["dispatching"]
        counts["running"] = counts["dispatching"]
    return {
        "schema_version": 1,
        "scope": {"workspace_id": wid, "filters": filters, "kind": "filtered_first_page_scan"},
        "observed_at": observed_at.isoformat(),
        "scan_limit": scan_limit,
        "scanned_count": scanned_count,
        "matched_count": len(rows),
        "complete": complete,
        "total": len(rows) if complete else None,
        "board_counts": columns,
        "business_state_counts": dict(sorted(raw_states.items())),
        "qa_state_counts": dict(sorted(qa_states.items())),
        "waiting_decisions": columns["review"],
        "blocked_work": raw_states["blocked"] + raw_states["needs_changes"],
        "unverified_reports": qa_states["functional_qa_ready_for_independent_review"] + qa_states["functional_qa_failed"],
        "recorded_outcomes": {
            "advice_reviewed": raw_states["reviewed"],
            "manual_completion_reported": raw_states["human_reported_done"],
        },
        "assigned_agent_profiles": [
            {"agent_id": agent_id, "enabled": profiles.get(agent_id),
             "model_run_counts": run_counts.get(agent_id, {
                 "queued": 0, "dispatching": 0, "unknown": 0, "completed": 0,
                 "cancelled": 0, "other": 0, "admitted": 0, "running": 0,
             }), **agent_counts[agent_id]}
            for agent_id in sorted(agent_counts)
        ],
        "model_runs": {
            "available": bool(actor_principal_id),
            "scope": "actor_owned_conversations_for_agents_in_filtered_work",
            "state_counts": run_states,
            "admitted": run_states["queued"] + run_states["dispatching"],
            "running": run_states["dispatching"],
        },
    }
