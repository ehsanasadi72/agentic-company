"""Read saved work references when a private Assistant conversation asks for status."""
import re

from sqlalchemy import select

from agentic_company.assistant_message_scope import CONTEXT_START
from agentic_company.db import (ASSISTANT_PROJECT_CLARIFICATION, AssistantActionReceiptRow, ConversationMessageRow, ConversationTurnRow,
                         MissionRow, MissionTaskRow, ProjectMissionLinkRow, ProjectRow)
from agentic_company.projects import project_name_key


REFERENCE_QUESTION = "Which mission do you mean?"
WORK_QUESTION = "Which saved work item do you mean?"
STATUS = re.compile(
    r"(?:status|(?:repair|task|mission|work|project) status|(?:what(?:'s| is) (?:the )?status|"
    r"how is (?:it|my (?:work|task|request)) going|where (?:is|are) (?:my task|we))(?: now)?|"
    r"(?:status of|what is the status of) [\w -]{1,100}|"
    r"(?:گزارش )?وضعیت(?: (?:تعمیر|تسک|مأموریت|ماموریت|پروژه|کار|کارم|درخواست))?(?: (?:چیه|چطوره|چی شد))?|"
    r"وضعیت (?:پروژه|تسک|کار) [\w -]{1,70} (?:چیه|چطوره|چی شد)|"
    r"(?:کارم|کار|درخواستم|تسک|درخواست من) (?:الان )?(?:کجاست|به کجا رسید[ه]?)|"
    r"(?:دیروز اینو دادم[؛،,]? )?(?:الان )?کی باید (?:کاری کنه|اقدام کنه)|"
    r"(?:به )?کجا رسید[ه]?|چه خبر از (?:تسک|درخواست|کارم))"
)
NAMED_STATUS = re.compile(
    r"(?:status of|what is the status of) (.+)|وضعیت (?:پروژه|تسک|کار) (.+) (?:چیه|چطوره|چی شد)"
)


def is_status(text):
    return bool(STATUS.fullmatch(project_name_key(text).rstrip(" .!?؟")))


def work_choices(session, conversation):
    receipts = (select(AssistantActionReceiptRow.target_id)
        .join(ConversationTurnRow, ConversationTurnRow.id == AssistantActionReceiptRow.turn_id)
        .where(ConversationTurnRow.conversation_id == conversation.id,
               ConversationTurnRow.workspace_id == conversation.workspace_id,
               AssistantActionReceiptRow.workspace_id == conversation.workspace_id))
    missions = session.scalars(select(MissionRow).where(MissionRow.workspace_id == conversation.workspace_id,
        MissionRow.id.in_(receipts)).order_by(MissionRow.created_at.desc(), MissionRow.id)).all()
    projects = {}
    if missions:
        for mid, project in session.execute(select(ProjectMissionLinkRow.mission_id, ProjectRow)
                .join(ProjectRow, ProjectRow.id == ProjectMissionLinkRow.project_id)
                .where(ProjectMissionLinkRow.workspace_id == conversation.workspace_id,
                       ProjectRow.workspace_id == conversation.workspace_id, ProjectRow.status == "active",
                       ProjectMissionLinkRow.mission_id.in_([row.id for row in missions]))):
            projects.setdefault(mid, []).append(project)
    choices = []
    for mission in missions:
        linked = projects.get(mission.id, [])
        project = linked[0] if len(linked) == 1 else None
        title = mission.objective.partition("\n\n")[0]
        names = [title, mission.id]
        if project:
            names.extend([project.name, *(project.aliases or [])])
        choices.append((mission, title, project.name if project else "Project needed", names))
    tasks = session.scalars(select(MissionTaskRow).join(ConversationTurnRow,
        ConversationTurnRow.id == MissionTaskRow.origin_turn_id).where(
        ConversationTurnRow.conversation_id == conversation.id, ConversationTurnRow.workspace_id == conversation.workspace_id,
        MissionTaskRow.workspace_id == conversation.workspace_id, MissionTaskRow.mission_id.is_(None))
        .order_by(MissionTaskRow.created_at.desc(), MissionTaskRow.id)).all()
    choices.extend((task, task.title, "Task", [task.title, task.id]) for task in tasks)
    return choices


def previous_question(session, conversation):
    prior = session.execute(select(ConversationTurnRow.response_text, ConversationTurnRow.blocked_reason, ConversationMessageRow.content)
        .join(ConversationMessageRow, ConversationMessageRow.id == ConversationTurnRow.message_id)
        .where(ConversationTurnRow.conversation_id == conversation.id,
               ConversationTurnRow.workspace_id == conversation.workspace_id)
        .order_by(ConversationMessageRow.sequence.desc()).limit(1)).first()
    if prior and prior[1] == ASSISTANT_PROJECT_CLARIFICATION and prior[0] and prior[0].startswith((REFERENCE_QUESTION, WORK_QUESTION)):
        return prior[2].partition(CONTEXT_START)[0]
    return None


def choice_question(choices):
    question = WORK_QUESTION if any(isinstance(item[0], MissionTaskRow) for item in choices) else REFERENCE_QUESTION
    return question + " Reply with the exact title or project, or select a linked mission.\n" + "\n".join(
        f"- {title} · {project}" for _, title, project, _ in choices[:8])


def match_choice(text, choices):
    answer = project_name_key(text).rstrip(" .!?؟")
    for prefix in ("منظورم ", "پروژه ", "mission ", "project "):
        answer = answer.removeprefix(prefix)
    answer = answer.removesuffix(" بود")
    return [item for item in choices if any(project_name_key(name) == answer for name in item[3])]


def named_status_choices(text, choices):
    """None denotes a general question, while an explicit unmatched subject remains empty."""
    question = project_name_key(text).rstrip(" .!?؟")
    if named := NAMED_STATUS.fullmatch(question):
        return match_choice(named[1] or named[2], choices)
    return [item for item in choices if any(
        re.search(r"(?<!\w)" + re.escape(project_name_key(name)) + r"(?!\w)", question)
        for name in item[3] if name)] or None
