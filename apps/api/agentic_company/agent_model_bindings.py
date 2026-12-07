"""Assign registered models to agents; this endpoint never runs a model."""
import json
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.chat_admission import admission_for_agent
from agentic_company.db import (AgentModelBindingRow, AgentModelPresetRow, AgentProfileRow,
                                ModelConnectionRow, ModelProfileRow)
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



class ModelPresetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0)
    model_profile_id: UUID
    expected_model_version: int = Field(ge=1)
    expected_connection_version: int = Field(ge=1)
    enabled: StrictBool = True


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

    preset_route = route + "/presets"
    preset_keys = ("economy", "balanced", "vision", "tool_use", "structured_output")
    preset_requirements = {
        "economy": (),
        "balanced": (),
        "vision": ("vision",),
        "tool_use": ("tools",),
        "structured_output": ("structured_output",),
    }

    def preset_view(session, row, profile, provider):
        required = tuple(json.loads(row.required_capabilities_json))
        compatible = (
            profile.enabled and provider.enabled and profile.connection_version == provider.version and
            ("vision" not in required or profile.image_input_enabled) and
            ("tools" not in required or profile.tool_calling_enabled) and
            ("structured_output" not in required or profile.structured_output_enabled)
        )
        # A configured compatible profile is not proof of execution readiness.
        # Reuse the same read-only admission calculation as consultation; it
        # checks live Agent, credential, price, capacity, budget and quotas.
        blocker = None
        try:
            admission_for_agent(session, row.workspace_id, row.agent_id, model_preset=row.preset_key)
        except (ModelRunError, ModelResolutionError) as error:
            blocker = error.code
        return {
            "id": row.id, "agent_id": row.agent_id, "preset_key": row.preset_key,
            "model_profile_id": row.model_profile_id, "model_name": profile.name,
            "model_id": profile.model_id, "profile_version": profile.version,
            "connection_id": provider.id, "connection_version": provider.version,
            "required_capabilities": list(required), "enabled": bool(row.enabled and compatible),
            "configured_enabled": row.enabled, "version": row.version,
            "execution_available": bool(row.enabled and compatible and blocker is None),
            "execution_blocker": blocker,
        }

    @app.get(preset_route)
    def list_presets(workspace_id: str, agent_id: str):
        with factory() as session:
            agent(session, workspace_id, agent_id)
            binding = session.get(AgentModelBindingRow, agent_id)
            default_profile = session.get(ModelProfileRow, binding.model_id) if binding and binding.model_id else None
            default_provider = session.get(ModelConnectionRow, default_profile.connection_id) if default_profile else None
            rows = session.scalars(select(AgentModelPresetRow).where(
                AgentModelPresetRow.workspace_id == workspace_id,
                AgentModelPresetRow.agent_id == agent_id,
            ).order_by(AgentModelPresetRow.preset_key)).all()
            items = []
            for row in rows:
                profile = session.get(ModelProfileRow, row.model_profile_id)
                provider = session.get(ModelConnectionRow, profile.connection_id) if profile else None
                if (not profile or profile.workspace_id != workspace_id or
                        not provider or provider.workspace_id != workspace_id):
                    continue
                items.append(preset_view(session, row, profile, provider))
            default = None
            if (default_profile and default_profile.workspace_id == workspace_id and
                    default_provider and default_provider.workspace_id == workspace_id):
                default = {
                    "preset_key": "default", "model_profile_id": default_profile.id,
                    "model_name": default_profile.name, "model_id": default_profile.model_id,
                    "profile_version": default_profile.version, "connection_id": default_provider.id,
                    "connection_version": default_provider.version, "required_capabilities": [],
                    "enabled": default_profile.enabled and default_provider.enabled and
                        default_profile.connection_version == default_provider.version,
                    "version": 0, "execution_available": False,
                }
            return {"default": default, "preset_keys": list(preset_keys), "items": items}

    @app.put(preset_route + "/{preset_key}")
    def set_preset(workspace_id: str, agent_id: str, preset_key: str, payload: ModelPresetUpdate):
        if preset_key not in preset_keys:
            raise HTTPException(422, "Unknown model selection preset")
        with factory() as session:
            agent_row = session.scalar(select(AgentProfileRow).where(
                AgentProfileRow.id == agent_id, AgentProfileRow.workspace_id == workspace_id
            ).with_for_update())
            if not agent_row:
                raise HTTPException(404, "Agent not found")
            binding = session.get(AgentModelBindingRow, agent_id)
            if not binding or binding.workspace_id != workspace_id or not binding.model_id:
                raise HTTPException(409, "Configure the agent's default model binding before adding task presets")
            profile = session.get(ModelProfileRow, str(payload.model_profile_id))
            if not profile or profile.workspace_id != workspace_id:
                raise HTTPException(404, "Model profile not found")
            provider = session.scalar(select(ModelConnectionRow).where(
                ModelConnectionRow.id == profile.connection_id,
                ModelConnectionRow.workspace_id == workspace_id,
            ).with_for_update())
            if not provider:
                raise HTTPException(404, "Model connection not found")
            profile = session.scalar(select(ModelProfileRow).where(
                ModelProfileRow.id == profile.id, ModelProfileRow.workspace_id == workspace_id,
            ).with_for_update().execution_options(populate_existing=True))
            if (not provider.enabled or not profile.enabled or provider.version != payload.expected_connection_version or
                    profile.version != payload.expected_model_version or profile.connection_version != provider.version):
                raise HTTPException(409, "Model or connection changed or disabled")
            requirements = preset_requirements[preset_key]
            if ("vision" in requirements and not profile.image_input_enabled or
                    "tools" in requirements and not profile.tool_calling_enabled or
                    "structured_output" in requirements and not profile.structured_output_enabled):
                raise HTTPException(422, "The selected model does not declare the capabilities required by this preset")
            read_bound_envelope(cipher(), provider)
            row = session.scalar(select(AgentModelPresetRow).where(
                AgentModelPresetRow.workspace_id == workspace_id,
                AgentModelPresetRow.agent_id == agent_id,
                AgentModelPresetRow.preset_key == preset_key,
            ).with_for_update())
            encoded_requirements = json.dumps(requirements, separators=(",", ":"))
            if row is None:
                if payload.expected_version != 0:
                    raise HTTPException(409, "Preset version changed")
                row = AgentModelPresetRow(
                    workspace_id=workspace_id, agent_id=agent_id, preset_key=preset_key,
                    model_profile_id=profile.id, required_capabilities_json=encoded_requirements,
                    enabled=payload.enabled, version=1,
                )
                session.add(row)
            else:
                changed = session.execute(update(AgentModelPresetRow).where(
                    AgentModelPresetRow.id == row.id,
                    AgentModelPresetRow.workspace_id == workspace_id,
                    AgentModelPresetRow.version == payload.expected_version,
                ).values(
                    model_profile_id=profile.id, required_capabilities_json=encoded_requirements,
                    enabled=payload.enabled, version=AgentModelPresetRow.version + 1,
                ))
                if changed.rowcount != 1:
                    raise HTTPException(409, "Preset version changed")
                session.flush()
                session.refresh(row)
            session.commit()
            return preset_view(session, row, profile, provider)
