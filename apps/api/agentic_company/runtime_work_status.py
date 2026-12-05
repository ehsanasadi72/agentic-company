"""Read-only, identifier-free workload metrics for the server operator."""
from datetime import datetime, timezone
import json

from sqlalchemy import and_, func, literal, or_, select, union_all

from agentic_company.db import (CollaborationRunRow, GitWorktreeRow, KnowledgeImportRow, MissionExecutionRow,
                         MissionPatchDraftRow, MissionPlanningJobRow, ModelBudgetReservationRow, ModelRunRow,
                         QAAuditRow, RepositoryCheckoutRow, TaskDispatchRow, make_session_factory)
from agentic_company.secrets import database_url
from agentic_company.task_qa_flow import TaskQAJobRow


QUEUES = (
    ("model_requests", ModelRunRow, ModelRunRow.created_at),
    ("mission_planning", MissionPlanningJobRow, MissionPlanningJobRow.updated_at),
    ("repository_checkout", RepositoryCheckoutRow, RepositoryCheckoutRow.updated_at),
    ("git_worktree", GitWorktreeRow, GitWorktreeRow.updated_at),
    ("task_dispatch", TaskDispatchRow, TaskDispatchRow.created_at),
    ("patch_preparation", MissionPatchDraftRow, MissionPatchDraftRow.created_at),
    ("file_execution", MissionExecutionRow, MissionExecutionRow.created_at),
    ("static_qa", QAAuditRow, QAAuditRow.created_at),
    ("knowledge_import", KnowledgeImportRow, KnowledgeImportRow.created_at),
    ("functional_qa", TaskQAJobRow, TaskQAJobRow.created_at),
)

LEASES = (
    ("mission_planning", MissionPlanningJobRow, ("running",), MissionPlanningJobRow.lease_until),
    ("file_execution", MissionExecutionRow, ("running",), MissionExecutionRow.lease_until),
    ("patch_preparation", MissionPatchDraftRow, ("reading", "drafting"), MissionPatchDraftRow.lease_until),
    ("static_qa", QAAuditRow, ("running",), QAAuditRow.lease_until),
    ("functional_qa", TaskQAJobRow, ("leased",), TaskQAJobRow.lease_expires_at),
    ("advisory", CollaborationRunRow, ("running",), CollaborationRunRow.lease_until),
    ("knowledge_import", KnowledgeImportRow, ("processing",), KnowledgeImportRow.lease_until),
)


def elapsed_seconds(timestamp: datetime | None, now: datetime) -> int | None:
    if timestamp is None:
        return None
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return max(0, int((now - timestamp).total_seconds()))


def work_status(session, now: datetime) -> dict:
    queued = union_all(*(select(literal(name), func.count(), func.min(timestamp))
                         .where(table.state == "queued") for name, table, timestamp in QUEUES))
    queues = []
    for name, count, oldest in session.execute(queued):
        queues.append({"kind": name, "queued_count": count,
                       "oldest_age_seconds": elapsed_seconds(oldest, now)})
    stalled = union_all(*(select(literal(name), func.count(), func.count(deadline), func.min(deadline))
                          .where(table.state.in_(states), or_(deadline.is_(None), deadline <= now))
                          for name, table, states, deadline in LEASES))
    stalled_leases = [
        {"kind": name, "expired_count": expired, "missing_count": total - expired,
         "oldest_overdue_seconds": elapsed_seconds(oldest, now)}
        for name, total, expired, oldest in session.execute(stalled) if total
    ]
    reserved_unknown = session.scalar(select(func.count()).select_from(ModelRunRow)
        .join(ModelBudgetReservationRow, and_(ModelBudgetReservationRow.workspace_id == ModelRunRow.workspace_id,
                                              ModelBudgetReservationRow.run_id == ModelRunRow.id))
        .where(ModelRunRow.state == "unknown", ModelBudgetReservationRow.state == "reserved"))
    # Counts contain no workspace IDs, model names, prompts or output content.
    from agentic_company.operational_metrics import reservation_health
    return {"queues": queues, "stalled_leases": stalled_leases,
            "unknown_runs_with_reservation": reserved_unknown,
            "reservation_health": reservation_health(session)}


def main() -> None:
    engine, factory = make_session_factory(database_url())
    try:
        with factory() as session:
            if engine.dialect.name == "postgresql":
                session.connection().exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                session.connection().exec_driver_sql("SET LOCAL statement_timeout = '5s'")
            print(json.dumps(work_status(session, datetime.now(timezone.utc))))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
