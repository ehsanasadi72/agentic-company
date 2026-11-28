"""New Run transitions are durable, ordered, and never inferred from text."""
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select

from agentic_company.db import ConversationTurnRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from agentic_company.model_runs import claim_model_dispatch, mark_model_outcome_unknown, prepare_model_run
from agentic_company.run_events import ModelRunStateEventRow
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup


def test_state_events_commit_with_run_and_paginate_without_replay(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'events.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, _ = setup(client)
        base = f'/api/workspaces/{wid}/conversations'
        conv = client.post(base, json={'request_id': str(uuid4()),
                                       'title': 'Private', 'agent_id': agent}).json()
        message = client.post(f"{base}/{conv['id']}/messages",
            json={'request_id': str(uuid4()), 'content': 'Question'}).json()
        turn = client.post(f"{base}/{conv['id']}/turns",
            json={'request_id': str(uuid4()), 'message_id': message['id']}).json()
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_model_run(session, wid, str(uuid4()), agent, 40).id
            row = session.get(ConversationTurnRow, turn['id'])
            row.run_id, row.state, row.blocked_reason = run_id, 'queued', ''
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        with factory.begin() as session:
            assert not claim_model_dispatch(session, wid, run_id)
            assert mark_model_outcome_unknown(session, wid, run_id)
            assert not mark_model_outcome_unknown(session, wid, run_id)
        with factory() as session:
            assert [(row.run_version, row.state) for row in session.scalars(
                select(ModelRunStateEventRow).where(ModelRunStateEventRow.run_id == run_id)
                .order_by(ModelRunStateEventRow.id))] == [
                    (1, 'queued'), (2, 'dispatching'), (3, 'unknown')]
        path = f"{base}/{conv['id']}/turns/{turn['id']}/run/events"
        first = client.get(path, params={'limit': 2})
        assert first.status_code == 200, first.text
        assert first.json()['history_complete'] is True
        assert [event['state'] for event in first.json()['items']] == ['queued', 'dispatching']
        second = client.get(path, params={'after': first.json()['next_cursor']})
        assert [event['state'] for event in second.json()['items']] == ['unknown']
        assert second.json()['next_cursor'] is None
        assert client.get(path, params={'after': -1}).status_code == 422
        engine.dispose()


def test_run_event_migration_refuses_to_erase_history(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'head')
    engine = create_engine(url)
    verify_schema(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql('INSERT INTO model_run_state_events '
            '(workspace_id, run_id, run_version, state, reason, created_at) '
            "VALUES ('fixture', 'missing', 1, 'queued', '', CURRENT_TIMESTAMP)")
    assert_legacy_and_current_downgrade_guards(
        config, 'model_run_state_events', 'knowledge_file_parsers', 'Run events')
    engine.dispose()
