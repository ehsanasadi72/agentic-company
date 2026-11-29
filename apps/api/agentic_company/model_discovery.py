"""Explicit, admin-scoped read-only model discovery; never runs inference."""
import re
from threading import BoundedSemaphore
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from agentic_company.conversations import principal
from agentic_company.db import ModelConnectionRow, ModelProfileRow
from agentic_company.model_connections import cipher, read_bound_envelope
from agentic_company.provider_egress import ProviderEgressError, get_provider_models_json

MAX_MODELS=500
MODEL_ID=re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$')
_DISCOVERY_SLOTS=BoundedSemaphore(4)
MAX_REPORTED_TOKENS=10_000_000


def reported_limit(value):
    return value if type(value) is int and 1 <= value <= MAX_REPORTED_TOKENS else None


def reported_capability(capabilities, name):
    value=capabilities.get(name) if isinstance(capabilities,dict) else None
    return value if type(value) is bool else None


class DiscoveryRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    expected_connection_version: int=Field(ge=1)


def register_model_discovery_routes(app: FastAPI, factory: sessionmaker):
    route='/api/workspaces/{workspace_id}/model-connections/{connection_id}/discover-models'

    @app.post(route)
    def discover(workspace_id: str, connection_id: str, payload: DiscoveryRequest, request: Request):
        security=request.app.state.security
        actor=principal(request)
        security.rate_limit(actor, 'model-discovery:'+workspace_id, 5)
        with factory() as session:
            connection=session.get(ModelConnectionRow,connection_id)
            if not connection or connection.workspace_id!=workspace_id:
                raise HTTPException(404,'Connection not found')
            if not connection.enabled or connection.version!=payload.expected_connection_version:
                raise HTTPException(409,'Connection changed or disabled')
            if connection.transport!='openai_chat' or connection.provider_kind not in {'nine_router','openai_compatible'}:
                raise HTTPException(409,'Connection transport does not support discovery')
            key=read_bound_envelope(cipher(),connection)['api_key']
            base_url=connection.base_url
        # The audit record is created before the only external read. No key, URL or model data is recorded.
        security.audit(request,'model_discovery_requested',0)
        if not _DISCOVERY_SLOTS.acquire(blocking=False):
            raise HTTPException(503,'Model discovery is busy; try later')
        try:
            try:
                result=get_provider_models_json(base_url,key,timeout_seconds=10)
            except ProviderEgressError:
                raise HTTPException(502,'Model discovery failed; check the connection and try later') from None
        finally:
            _DISCOVERY_SLOTS.release()
        data=result.get('data')
        if not isinstance(data,list) or len(data)>MAX_MODELS:
            raise HTTPException(502,'Provider returned an unsupported model list')
        items=[];ids=[];seen=set()
        for row in data:
            value=row.get('id') if isinstance(row,dict) else None
            if (isinstance(value,str) and MODEL_ID.fullmatch(value) and key not in value and value not in seen):
                capabilities=row.get('capabilities')
                items.append({'model_id':value,'reported_context_tokens':reported_limit(row.get('context_length')),
                    'reported_max_output_tokens':reported_limit(row.get('max_completion_tokens')),
                    'reported_vision':reported_capability(capabilities,'vision'),
                    'reported_tools':reported_capability(capabilities,'tools'),
                    'reported_reasoning':reported_capability(capabilities,'reasoning')})
                ids.append(value);seen.add(value)
        with factory() as session:
            current=session.get(ModelConnectionRow,connection_id)
            if (not current or current.workspace_id!=workspace_id or not current.enabled or
                    current.version!=payload.expected_connection_version):
                raise HTTPException(409,'Connection changed during discovery')
            registered=set(session.scalars(select(ModelProfileRow.model_id).where(
                ModelProfileRow.workspace_id==workspace_id,ModelProfileRow.connection_id==connection_id,
                ModelProfileRow.model_id.in_(ids))).all()) if ids else set()
        return {'items':[{**item,'registered':item['model_id'] in registered} for item in items],
                'listing':'provider_reported','availability':'not_verified','execution_available':False}
