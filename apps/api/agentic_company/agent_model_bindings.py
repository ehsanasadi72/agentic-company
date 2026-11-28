"""Assign registered models to agents; this endpoint never runs a model."""
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.chat_admission import admission_for_agent
from agentic_company.db import AgentModelBindingRow, AgentProfileRow, ModelConnectionRow, ModelProfileRow
from agentic_company.model_connections import cipher, read_bound_envelope
from agentic_company.model_runs import ModelRunError
from agentic_company.model_runtime_config import ModelResolutionError


class BindingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0)
    model_id: UUID | None
    expected_model_version: int | None = Field(default=None, ge=1)
    expected_connection_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def versions_match_selection(self):
        if self.model_id is None:
            if self.expected_model_version is not None or self.expected_connection_version is not None:
                raise ValueError("An unbound agent has no model or connection version")
        elif self.expected_model_version is None or self.expected_connection_version is None:
            raise ValueError("Model and connection versions are required")
        return self


def register_agent_model_binding_routes(app: FastAPI, factory: sessionmaker):
    route = "/api/workspaces/{workspace_id}/model-connections/agent-bindings/{agent_id}"

    def agent(session, workspace_id, agent_id):
        row = session.get(AgentProfileRow, agent_id)
        if not row or row.workspace_id != workspace_id:
            raise HTTPException(404, "Agent not found")
        return row

    def view(row, agent_id):
        return {"agent_id": agent_id, "model_profile_id": row.model_id if row else None,
                "version": row.version if row else 0, "execution_available": False}

    @app.get(route)
    def get_binding(workspace_id: str, agent_id: str, include_consultation_readiness: bool = False):
        with factory() as session:
            agent(session, workspace_id, agent_id)
            row = session.get(AgentModelBindingRow, agent_id)
            if row and row.workspace_id != workspace_id:
                raise HTTPException(404, "Binding not found")
            result = view(row, agent_id)
            if include_consultation_readiness:
                profile = session.get(ModelProfileRow, row.model_id) if row and row.model_id else None
                result["model_id"] = profile.model_id if profile and profile.workspace_id == workspace_id else None
                try:
                    quote = admission_for_agent(session, workspace_id, agent_id)
                except (ModelRunError, ModelResolutionError) as error:
                    result["consultation_readiness"] = {"ready": False, "blocker": error.code}
                else:
                    result["consultation_readiness"] = {
                        "ready": True, "blocker": None, **quote.reservation_confirmation,
                    }
            return result

    @app.put(route)
    def set_binding(workspace_id: str, agent_id: str, payload: BindingUpdate):
        with factory() as session:
            agent(session, workspace_id, agent_id)
            if payload.model_id:
                model = session.get(ModelProfileRow, str(payload.model_id))
                if not model or model.workspace_id != workspace_id:
                    raise HTTPException(404, "Model profile not found")
                provider = session.scalar(select(ModelConnectionRow).where(
                    ModelConnectionRow.id == model.connection_id,
                    ModelConnectionRow.workspace_id == workspace_id).with_for_update())
                if not provider:
                    raise HTTPException(404, "Model connection not found")
                # The provider lock serializes changes to its models and connection.
                session.refresh(model)
                if (not provider.enabled or not model.enabled or
                        provider.version != payload.expected_connection_version or
                        model.version != payload.expected_model_version):
                    raise HTTPException(409, "Model or connection changed or disabled")
                read_bound_envelope(cipher(), provider)
            row = session.get(AgentModelBindingRow, agent_id)
            if row is None:
                if payload.expected_version != 0:
                    raise HTTPException(409, "Binding version changed")
                row = AgentModelBindingRow(agent_id=agent_id, workspace_id=workspace_id,
                                           model_id=str(payload.model_id) if payload.model_id else None, version=1)
                session.add(row)
                try:
                    session.commit()
                except IntegrityError:
                    session.rollback()
                    raise HTTPException(409, "Binding version changed") from None
            else:
                changed = session.execute(update(AgentModelBindingRow).where(
                    AgentModelBindingRow.agent_id == agent_id, AgentModelBindingRow.workspace_id == workspace_id,
                    AgentModelBindingRow.version == payload.expected_version).values(
                        model_id=str(payload.model_id) if payload.model_id else None,
                        version=AgentModelBindingRow.version + 1))
                if changed.rowcount != 1:
                    raise HTTPException(409, "Binding version changed")
                session.commit()
                session.refresh(row)
            return view(row, agent_id)
