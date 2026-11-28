"""Configure the initial agent selection for new private Assistant conversations."""
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import AgentProfileRow, WorkspaceAssistantRow, WorkspaceRow


class AssistantSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent_id: UUID | None
    expected_version: int = Field(ge=0)


def register_workspace_assistant_routes(app: FastAPI, factory: sessionmaker) -> None:
    route = "/api/workspaces/{workspace_id}/assistant/settings"

    @app.get(route)
    def settings(workspace_id: str):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            row = session.get(WorkspaceAssistantRow, workspace_id)
            return {"agent_id": row.agent_id, "version": row.version} if row else {"agent_id": None, "version": 0}

    @app.put(route)
    def change_settings(workspace_id: str, payload: AssistantSettingsUpdate):
        agent_id = str(payload.agent_id) if payload.agent_id else None
        version = payload.expected_version + 1
        conflict = "Assistant settings changed. Reload workspace context and try again."
        try:
            with factory.begin() as session:
                if session.get(WorkspaceRow, workspace_id) is None:
                    raise HTTPException(404, "Workspace not found")
                if agent_id:
                    agent = session.get(AgentProfileRow, agent_id)
                    if not agent or agent.workspace_id != workspace_id or not agent.enabled:
                        raise HTTPException(422, "Select an enabled agent in this workspace")
                if payload.expected_version == 0:
                    session.add(WorkspaceAssistantRow(workspace_id=workspace_id, agent_id=agent_id, version=version))
                else:
                    result = session.execute(update(WorkspaceAssistantRow).where(
                        WorkspaceAssistantRow.workspace_id == workspace_id,
                        WorkspaceAssistantRow.version == payload.expected_version,
                    ).values(agent_id=agent_id, version=version))
                    if result.rowcount != 1:
                        raise HTTPException(409, conflict)
        except IntegrityError:
            raise HTTPException(409, conflict) from None
        return {"agent_id": agent_id, "version": version}
