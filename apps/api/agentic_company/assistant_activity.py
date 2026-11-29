"""Read the recorded history of an already authorized Assistant conversation."""
from datetime import timezone

from sqlalchemy import func, select

from agentic_company.db import (AssistantActionReceiptRow, ConversationMessageRow, ConversationTurnRow,
                         MissionApprovalRow, MissionExecutionRow, MissionRow, MissionTaskEventRow,
                         MissionTaskWorkReportRow, ProjectMissionLinkRow)
from agentic_company.mission_coordination import current_repair_rows, repair_issues, repair_progress, repair_project, repair_tasks
from agentic_company.run_events import ModelRunStateEventRow
from agentic_company.task_qa_flow import TaskQAJobRow, TaskQAReviewRow

MAX_MESSAGES = 12
MAX_REPAIRS = 8
MAX_EVENTS = 40


def assistant_activity(session, conversation):
    wid, cid = conversation.workspace_id, conversation.id
    events = []

    def record(key, kind, at, *, turn_id=None, mission_id=None, detail=None, state=None):
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        events.append((at, {"id": key, "kind": kind, "at": at.isoformat(), "turn_id": turn_id,
                            "mission_id": mission_id, "detail": detail, "state": state}))

    messages = session.execute(select(ConversationMessageRow.id, ConversationMessageRow.sequence,
                                      ConversationMessageRow.created_at, ConversationTurnRow)
        .outerjoin(ConversationTurnRow, (ConversationTurnRow.message_id == ConversationMessageRow.id)
                   & (ConversationTurnRow.workspace_id == wid) & (ConversationTurnRow.conversation_id == cid))
        .where(ConversationMessageRow.workspace_id == wid, ConversationMessageRow.conversation_id == cid)
        .order_by(ConversationMessageRow.sequence.desc()).limit(MAX_MESSAGES + 1)).all()
    run_turns = {}
    for message_id, sequence, at, turn in messages[:MAX_MESSAGES]:
        record(message_id, "message_saved", at, detail=f"Message {sequence}", turn_id=turn.id if turn else None)
        if turn and turn.run_id:
            run_turns[turn.run_id] = turn.id
        elif turn and turn.state == "completed" and turn.response_text is not None:
            record(turn.id, "workspace_update", turn.created_at, turn_id=turn.id)
    run_events = session.scalars(select(ModelRunStateEventRow).where(ModelRunStateEventRow.workspace_id == wid,
        ModelRunStateEventRow.run_id.in_(run_turns)).order_by(ModelRunStateEventRow.id.desc()).limit(MAX_EVENTS + 1)).all()
    for event in run_events[:MAX_EVENTS]:
        detail = "Reported usage exceeded the confirmed limit. The reservation needs review." if (
            event.reason == "USAGE_EXCEEDS_BOUND") else None
        record(f"run-{event.id}", "model_run", event.created_at, turn_id=run_turns[event.run_id],
               state=event.state, detail=detail)

    receipts = (select(
        AssistantActionReceiptRow.target_id.label("mission_id"), ConversationTurnRow.id.label("turn_id"),
        func.row_number().over(partition_by=AssistantActionReceiptRow.target_id,
            order_by=(ConversationTurnRow.created_at.desc(), ConversationTurnRow.id)).label("rank"))
        .join(ConversationTurnRow, (ConversationTurnRow.id == AssistantActionReceiptRow.turn_id)
              & (ConversationTurnRow.workspace_id == wid))
        .where(AssistantActionReceiptRow.workspace_id == wid, ConversationTurnRow.conversation_id == cid)
        .subquery())
    missions = session.execute(select(MissionRow, receipts.c.turn_id)
        .join(receipts, (receipts.c.mission_id == MissionRow.id) & (receipts.c.rank == 1))
        .where(MissionRow.workspace_id == wid)
        .order_by(MissionRow.created_at.desc(), MissionRow.id).limit(MAX_REPAIRS + 1)).all()
    repairs = []
    task_names = {}
    for mission, turn_id in missions[:MAX_REPAIRS]:
        mid = mission.id
        title = mission.objective.partition("\n\n")[0][:400]
        record(mid, "mission_saved", mission.created_at, mission_id=mid, detail=title)
        project = repair_project(session, wid, mid)
        if project:
            link = session.get(ProjectMissionLinkRow, (wid, project.id, mid))
            record(f"project-{mid}", "project_linked", link.created_at, mission_id=mid, detail=project.name)
        approval = session.get(MissionApprovalRow, mid)
        if approval and approval.workspace_id == wid:
            record(f"approval-{mid}", "plan_approved", approval.approved_at, mission_id=mid)
        tasks = repair_tasks(session, wid, mid)
        if tasks:
            record(f"tasks-{mid}", "tasks_prepared", min(task.created_at for task, _ in tasks),
                   mission_id=mid, detail=f"{len(tasks)} Tasks")
        task_names.update((task.id, task.title) for task, _ in tasks)
        execution = session.scalar(select(MissionExecutionRow).where(MissionExecutionRow.workspace_id == wid,
                                                                     MissionExecutionRow.mission_id == mid))
        if execution:
            record(execution.id, "execution_requested", execution.created_at, mission_id=mid)
        qa_jobs = session.execute(select(TaskQAJobRow.job_id, TaskQAJobRow.state, TaskQAJobRow.created_at,
                                         TaskQAReviewRow.verdict, TaskQAReviewRow.created_at)
            .outerjoin(TaskQAReviewRow, TaskQAReviewRow.job_id == TaskQAJobRow.job_id)
            .where(TaskQAJobRow.workspace_id == wid, TaskQAJobRow.mission_id == mid)
            .order_by(TaskQAJobRow.created_at.desc(), TaskQAJobRow.job_id).limit(MAX_EVENTS)).all() if execution else []
        for job_id, _, created_at, verdict, reviewed_at in qa_jobs:
            record(job_id, "qa_requested", created_at, mission_id=mid)
            if verdict and reviewed_at:
                record(f"review-{job_id}", "qa_reviewed", reviewed_at, mission_id=mid, state=verdict)
        current = current_repair_rows(mission, tasks)
        issues = repair_issues(session, mission, project, [task for task, _ in current],
                               conversation.owner_principal_id)
        progress = repair_progress(session, mission, project, tasks, issues, False)
        qa = progress["qa"]
        repairs.append({"id": mid, "title": title, "turn_id": turn_id, "state": mission.state,
                        "project_name": project.name if project else None, "task_count": len(current),
                        "assigned_count": sum(bool(task.owner_agent_id or task.owner_principal_id) for task, _ in current),
                        "execution_state": progress["execution_state"],
                        "qa_state": (qa["verdict"] or qa["state"]) if qa else None,
                        "blockers": [issue["message"] for issue in issues],
                        "progress": progress})

    transitions = session.scalars(select(MissionTaskEventRow).where(MissionTaskEventRow.workspace_id == wid,
        MissionTaskEventRow.task_id.in_(task_names), MissionTaskEventRow.from_state.is_not(None),
        MissionTaskEventRow.from_state != MissionTaskEventRow.to_state)
        .order_by(MissionTaskEventRow.created_at.desc()).limit(MAX_EVENTS + 1)).all()
    for event in transitions[:MAX_EVENTS]:
        record(event.id, "task_state", event.created_at, mission_id=event.mission_id,
               detail=task_names[event.task_id], state=event.to_state)
    reports = session.scalars(select(MissionTaskWorkReportRow).where(MissionTaskWorkReportRow.workspace_id == wid,
        MissionTaskWorkReportRow.task_id.in_(task_names))
        .order_by(MissionTaskWorkReportRow.created_at.desc()).limit(MAX_EVENTS + 1)).all()
    for report in reports[:MAX_EVENTS]:
        record(report.id, "work_reported", report.created_at, mission_id=report.mission_id,
               detail=task_names[report.task_id], state=report.kind)
    events.sort(key=lambda row: row[0])
    latest_turn = messages[0][3] if messages else None
    latest_run = next((event.state for event in run_events if latest_turn and event.run_id == latest_turn.run_id), None)
    return {"events": [event for _, event in events[-MAX_EVENTS:]], "repairs": repairs,
            "latest_request": {"state": latest_turn.state, "has_run": bool(latest_turn.run_id),
                               "run_state": latest_run, "response_available": latest_turn.state == "completed"
                               and latest_turn.response_text is not None} if latest_turn else None,
            "history_limited": len(messages) > MAX_MESSAGES or len(missions) > MAX_REPAIRS
                               or max(len(events), len(run_events), len(transitions), len(reports)) > MAX_EVENTS}
