"""Conversation provenance and project confirmation for Assistant repair Missions."""
from fastapi import HTTPException
from sqlalchemy import select

from agentic_company.db import (AssistantActionReceiptRow, ConversationRow, ConversationTurnRow,
                         ProjectMissionLinkRow, ProjectRow)


def repair_owner(session, wid, mid):
    """Find the Assistant conversation that produced this saved repair."""
    return session.scalar(select(ConversationRow)
        .join(ConversationTurnRow, ConversationTurnRow.conversation_id == ConversationRow.id)
        .join(AssistantActionReceiptRow, AssistantActionReceiptRow.turn_id == ConversationTurnRow.id)
        .where(ConversationRow.workspace_id == wid, ConversationRow.assistant_mode.is_(True),
               ConversationTurnRow.workspace_id == wid, AssistantActionReceiptRow.workspace_id == wid,
               AssistantActionReceiptRow.target_id == mid).limit(1))


def repair_project(session, wid, mid, *, lock=False):
    query = select(ProjectRow).join(ProjectMissionLinkRow,
        (ProjectMissionLinkRow.workspace_id == ProjectRow.workspace_id) &
        (ProjectMissionLinkRow.project_id == ProjectRow.id)).where(
        ProjectMissionLinkRow.workspace_id == wid, ProjectMissionLinkRow.mission_id == mid).limit(2)
    if lock:
        query = query.with_for_update(of=ProjectRow, read=True)
    projects = session.scalars(query).all()
    return projects[0] if len(projects) == 1 and projects[0].status == "active" else None


def confirmed_repair_project(session, wid, mid, expected_project_id):
    project = repair_project(session, wid, mid, lock=True)
    if not project:
        raise HTTPException(409, "Confirm one active Project before preparing this repair.")
    if str(expected_project_id) != project.id:
        raise HTTPException(409, "The repair Project changed or was not confirmed. Review its current target.")
    return project
