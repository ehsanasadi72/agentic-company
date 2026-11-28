"""Human-owner reports for standalone Tasks; not proof of Agent execution."""
from typing import Literal
from uuid import UUID
from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from agentic_company.conversations import principal
from agentic_company.db import ManualTaskProgressEventRow
from agentic_company.manual_task_relationships import (lock_manual_relationships,
                                                require_manual_prerequisites, standalone_task)
from agentic_company.manual_tasks import task_view
from agentic_company.mission_tasks import move


class ProgressRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    request_id: UUID
    expected_version: int=Field(ge=1)
    action: Literal['start','pause','report_done','reopen']
    note: str=Field(default='',max_length=1000)

    @field_validator('note')
    @classmethod
    def valid_note(cls,value):
        try:value.encode('utf-8')
        except UnicodeError:raise ValueError('Invalid text') from None
        if '\x00' in value:raise ValueError('Invalid text')
        return value

    @model_validator(mode='after')
    def required_explanation(self):
        if self.action in {'report_done','reopen'} and len(self.note)<10:
            raise ValueError('Provide at least 10 characters of context')
        return self


def register_manual_task_progress_routes(app: FastAPI, factory: sessionmaker):
    base='/api/workspaces/{workspace_id}/manual-tasks/{task_id}/progress'

    @app.get(base)
    def history(workspace_id: str, task_id: str, request: Request,
                after: int=Query(default=0,ge=0), limit: int=Query(default=50,ge=1,le=100)):
        caller=principal(request)
        with factory() as session:
            standalone_task(session,workspace_id,task_id)
            rows=list(session.scalars(select(ManualTaskProgressEventRow).where(
                ManualTaskProgressEventRow.workspace_id==workspace_id,ManualTaskProgressEventRow.task_id==task_id,
                ManualTaskProgressEventRow.task_version>after).order_by(ManualTaskProgressEventRow.task_version).limit(limit+1)))
            return {'items':[{'id':row.id,'action':row.action,'note':row.note,'from_state':row.from_state,
                'to_state':row.to_state,'task_version':row.task_version,'actor_is_current_user':row.actor_principal_id==caller,
                'created_at':row.created_at} for row in rows[:limit]],
                'next_cursor':rows[limit-1].task_version if len(rows)>limit else None}

    @app.post(base)
    def update_progress(workspace_id: str, task_id: str, payload: ProgressRequest, request: Request):
        caller=principal(request);key=str(payload.request_id)
        with factory() as session:
            lock_manual_relationships(session,workspace_id)
            row=standalone_task(session,workspace_id,task_id)
            def existing():
                entry=session.scalar(select(ManualTaskProgressEventRow).where(
                    ManualTaskProgressEventRow.workspace_id==workspace_id,ManualTaskProgressEventRow.request_key==key))
                if entry and (entry.task_id!=task_id or entry.actor_principal_id!=caller or entry.action!=payload.action or
                              entry.note!=payload.note or entry.task_version!=payload.expected_version+1):
                    raise HTTPException(409,'Request ID already used for another progress update')
                return entry
            if existing():return task_view(row,caller)
            if row.owner_principal_id!=caller or row.owner_agent_id is not None:
                raise HTTPException(403,'Only the assigned human owner can report progress')
            transitions={'start':('pending','human_in_progress'),'pause':('human_in_progress','pending'),
                         'report_done':('human_in_progress','human_reported_done'),'reopen':('human_reported_done','human_in_progress')}
            source,destination=transitions[payload.action]
            if row.state!=source:raise HTTPException(409,'Task state changed')
            if payload.action in {'start','report_done'}:
                require_manual_prerequisites(session,row)
            try:
                move(session,row,payload.expected_version,'manual_human_'+payload.action,state=destination)
                session.add(ManualTaskProgressEventRow(workspace_id=workspace_id,task_id=task_id,
                    actor_principal_id=caller,request_key=key,action=payload.action,note=payload.note,
                    from_state=source,to_state=destination,task_version=row.version))
                session.commit()
            except (IntegrityError,HTTPException) as exc:
                session.rollback()
                if existing():return task_view(standalone_task(session,workspace_id,task_id),caller)
                if isinstance(exc,HTTPException):raise
                raise HTTPException(409,'Concurrent progress update') from None
            return task_view(row,caller)
