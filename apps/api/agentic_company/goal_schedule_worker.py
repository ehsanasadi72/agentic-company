"""Materialize a single due check-in in the existing Task coordinator."""
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select, update

from agentic_company.db import GoalRow, ManualTaskGoalRow, MissionTaskRow, WorkspaceRow
from agentic_company.goal_schedule_models import GoalCheckInRow, GoalScheduleRow, utcnow
from agentic_company.goal_schedules import as_utc
from agentic_company.manual_tasks import request_digest
from agentic_company.mission_tasks import event
from agentic_company.security_models import WorkspaceMemberRow


def process_scheduled_goal(factory, *, secured: bool, now=utcnow) -> bool:
    """Commit the Task, its Goal link, the occurrence and the cursor together."""
    owner_allowed = (select(WorkspaceMemberRow.principal_id).where(
        WorkspaceMemberRow.workspace_id == GoalRow.workspace_id,
        WorkspaceMemberRow.principal_id == GoalRow.owner_principal_id,
        WorkspaceMemberRow.role.in_(("editor", "admin"))).exists()
        if secured else GoalRow.owner_principal_id == "local-operator")
    with factory.begin() as session:
        candidate = session.execute(select(GoalScheduleRow, GoalRow)
            .join(GoalRow, (GoalRow.workspace_id == GoalScheduleRow.workspace_id) & (GoalRow.id == GoalScheduleRow.goal_id))
            .join(WorkspaceRow, WorkspaceRow.id == GoalScheduleRow.workspace_id)
            .where(GoalScheduleRow.enabled.is_(True), GoalScheduleRow.next_due_at <= now(),
                   GoalRow.status == "active", WorkspaceRow.archived_at.is_(None), owner_allowed)
            .order_by(GoalScheduleRow.next_due_at, GoalScheduleRow.goal_id)
            .limit(1).with_for_update(of=GoalScheduleRow, skip_locked=True)).one_or_none()
        if not candidate:
            return False
        schedule, goal = candidate
        due = as_utc(schedule.next_due_at)
        within_horizon = due.date() <= goal.horizon_on
        another_due = goal.horizon_on - due.date() >= timedelta(days=schedule.every_days)
        next_due = due + timedelta(days=schedule.every_days) if another_due else None
        changed = session.execute(update(GoalScheduleRow).where(
            GoalScheduleRow.workspace_id == schedule.workspace_id, GoalScheduleRow.goal_id == schedule.goal_id,
            GoalScheduleRow.enabled.is_(True), GoalScheduleRow.version == schedule.version,
            GoalScheduleRow.next_due_at == schedule.next_due_at
        ).values(next_due_at=next_due))
        if changed.rowcount != 1:
            return False
        if not within_horizon:
            return True
        identity = str(uuid5(NAMESPACE_URL, f"agentic_company:goal-check-in:{goal.workspace_id}:{goal.id}:{due.isoformat()}"))
        if session.get(GoalCheckInRow, identity) is not None:
            return True
        title = f"Check in on {goal.title}"
        expected = (f"Report the measured value of {goal.metric_name} in {goal.metric_unit} "
                    f"for the {due.date().isoformat()} check-in and record the basis for the measurement.")
        task_table = MissionTaskRow.__table__
        session.execute(task_table.insert().values(id=identity, workspace_id=goal.workspace_id,
            request_key=f"goal-check-in:{identity}", task_key=f"scheduled-{identity}",
            request_sha256=request_digest(title, expected, None, goal.owner_principal_id, due_on=due.date()),
            title=title, expected_result=expected, owner_principal_id=goal.owner_principal_id, due_on=due.date()))
        event(session, session.get(MissionTaskRow, identity), "scheduled_goal_check_in", None)
        session.add(ManualTaskGoalRow(workspace_id=goal.workspace_id, goal_id=goal.id, task_id=identity))
        session.execute(GoalCheckInRow.__table__.insert().values(id=identity, workspace_id=goal.workspace_id,
            goal_id=goal.id, scheduled_for=due, schedule_version=schedule.version, task_id=identity))
        return True
