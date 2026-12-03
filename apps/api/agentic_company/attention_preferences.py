"""Owner-scoped routine attention cues and per-principal presentation preferences."""
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from agentic_company.config_repository import digest, require_workspace, write_actor
from agentic_company.security import request_principal
from agentic_company.routine_models import (
    RoutineRow, RoutineEventRow, AttentionPreferenceEventRow, RoutineAttentionReadRow,
)


class Preference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_generation: int = Field(strict=True, ge=0)
    show_optional: bool = Field(strict=True)


class ReadCue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cue: str = Field(pattern=r"^[a-f0-9]{64}$")


def _pref(session, wid, actor):
    row = session.scalar(select(AttentionPreferenceEventRow).where(
        AttentionPreferenceEventRow.workspace_id == wid, AttentionPreferenceEventRow.principal_id == actor
    ).order_by(AttentionPreferenceEventRow.generation.desc()).limit(1))
    return {"generation": row.generation if row else 0, "show_optional": row.show_optional if row else True}


def _cue(row, event):
    if not event or event.kind not in ("accept", "changes_required", "pause", "archive"):
        return None
    return digest({"routine": row.id, "generation": row.generation, "event": event.id,
                   "version_sha256": event.version_sha256, "kind": event.kind})


def _decision(session, row):
    return session.scalar(select(RoutineEventRow).where(
        RoutineEventRow.workspace_id == row.workspace_id, RoutineEventRow.routine_id == row.id,
        RoutineEventRow.generation == row.generation))


def register_attention_preferences(app, factory):
    base = "/api/workspaces/{wid}"

    @app.get(base + "/attention-preferences")
    def preferences(wid: str, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            require_workspace(session, wid)
            return _pref(session, wid, request_principal(request))

    @app.put(base + "/attention-preferences")
    def save(wid: str, payload: Preference, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, wid, "read")
            current = _pref(session, wid, actor)
            if current["generation"] != payload.expected_generation:
                raise HTTPException(409, "Attention preferences changed")
            if current["show_optional"] == payload.show_optional:
                return current
            row = AttentionPreferenceEventRow(workspace_id=wid, principal_id=actor,
                generation=current["generation"]+1, show_optional=payload.show_optional)
            session.add(row)
            return {"generation": row.generation, "show_optional": row.show_optional}

    @app.get(base + "/routine-attention")
    def cues(wid: str, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        actor = request_principal(request)
        with factory() as session:
            require_workspace(session, wid)
            pref = _pref(session, wid, actor)
            rows = session.scalars(select(RoutineRow).where(
                RoutineRow.workspace_id == wid, RoutineRow.owner == actor
            ).order_by(RoutineRow.id).limit(101)).all()
            items = []
            for row in rows[:100]:
                event = _decision(session, row)
                cue = _cue(row, event)
                if cue is None:
                    continue
                read = session.get(RoutineAttentionReadRow, (wid, actor, row.id, cue)) is not None
                critical = event.kind == "changes_required"
                items.append({"routine_id": row.id, "generation": row.generation,
                              "kind": event.kind, "cue": cue, "read": read,
                              "present": critical or pref["show_optional"]})
            return {"items": items, "truncated": len(rows)>100}

    @app.put(base + "/routine-attention/{rid}/read")
    def mark_read(wid: str, rid: str, payload: ReadCue, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, wid, "read")
            row = session.get(RoutineRow, rid, populate_existing=True)
            if not row or row.workspace_id != wid or row.owner != actor:
                raise HTTPException(404, "Routine cue unavailable")
            cue = _cue(row, _decision(session, row))
            if cue != payload.cue:
                raise HTTPException(409, "Routine attention changed")
            if not session.get(RoutineAttentionReadRow, (wid, actor, rid, cue)):
                session.add(RoutineAttentionReadRow(workspace_id=wid, principal_id=actor, routine_id=rid, cue=cue))
            return {"cue": cue, "read": True}
