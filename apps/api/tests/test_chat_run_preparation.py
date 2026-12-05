from pathlib import Path
import sqlite3
from uuid import uuid4
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from agentic_company.chat_run_preparation import claim_linked_chat_dispatch, prepare_linked_chat_run
from agentic_company.db import (AssistantRepairIntentRow, ConversationMessageRow, ConversationTurnRow, ModelBudgetReservationRow,
                         ModelBudgetRow, ModelRunRow, make_session_factory)
from agentic_company.main import create_app
from agentic_company.model_runs import ModelRunError
from agentic_company.oidc import SecuritySettings
from agentic_company.run_events import ModelRunStateEventRow
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn, price
from test_model_runs import setup


@pytest.mark.parametrize("consent", [None, ("repair", True)])
def test_locked_replay_preserves_original_assistant_followup(tmp_path, master_key, consent):
    url = f"sqlite:///{tmp_path / 'followup.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        base = f"/api/workspaces/{wid}"
        client.put(base + "/assistant/settings", json={"agent_id": agent, "expected_version": 0}).raise_for_status()
        intake = client.post(base + "/assistant/requests",
                             json={"request_id": str(uuid4()), "content": "Review this request"}).json()
        tid = intake["turn"]["id"]
        args = (SecuritySettings(), "local-operator", wid, intake["conversation"]["id"], tid, 20, 20)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run, _ = prepare_linked_chat_run(session, *args, assistant_followup=consent)
            run_id = run.id
        with factory.begin() as session:
            replay, _ = prepare_linked_chat_run(session, *args, assistant_followup=consent)
            assert replay.id == run_id
        with pytest.raises(ModelRunError, match="ASSISTANT_FOLLOWUP_CONFLICT"), factory.begin() as session:
            prepare_linked_chat_run(session, *args, assistant_followup=("task", False))
        with factory() as session:
            intent = session.get(AssistantRepairIntentRow, tid)
            assert (None if intent is None else (intent.work_kind, intent.start_after_scope)) == consent
            assert session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).count() == 1
        engine.dispose()


def test_prepare_reserves_links_and_pins_context_atomically(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'prepared.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        conv, _, turn, _ = prepared_turn(client, wid, agent)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run, context = prepare_linked_chat_run(session, SecuritySettings(), "local-operator",
                wid, conv["id"], turn["id"], 20, 20)
            run_id = run.id
            assert run.context_sha256 == context.sha256
            assert context.user_count == 1 and context.assistant_count == 0
        with factory.begin() as session:
            again, transcript = prepare_linked_chat_run(session, SecuritySettings(), "local-operator",
                wid, conv["id"], turn["id"], 20, 20)
            assert again.id == run_id and transcript.sha256 == context.sha256
            with pytest.raises(ModelRunError, match="REQUEST_CONFLICT"):
                prepare_linked_chat_run(session, SecuritySettings(), "local-operator",
                    wid, conv["id"], turn["id"], 21, 20)
        with factory() as session:
            assert session.get(ConversationTurnRow, turn["id"]).run_id == run_id
            assert session.get(ConversationTurnRow, turn["id"]).state == "queued"
            assert session.get(ModelRunRow, run_id).state == "queued"
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 40
            rows = session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).all()
            assert len(rows) == 1 and rows[0].state == "reserved"
        engine.dispose()


def test_failed_link_rolls_back_reservation_and_wrong_actor_is_denied(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'rollback.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        conv, _, turn, _ = prepared_turn(client, wid, agent)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            with pytest.raises(Exception, match="CHAT_TURN_NOT_ELIGIBLE"):
                prepare_linked_chat_run(session, SecuritySettings(), "other-actor",
                    wid, conv["id"], turn["id"], 20, 20)
        with factory.begin() as session:
            row = session.get(ConversationTurnRow, turn["id"])
            row.blocked_reason = "NOT_ELIGIBLE"
        with pytest.raises(Exception, match="TURN_NOT_ELIGIBLE"):
            with factory.begin() as session:
                prepare_linked_chat_run(session, SecuritySettings(), "local-operator",
                    wid, conv["id"], turn["id"], 20, 20)
        with factory() as session:
            assert session.query(ModelRunRow).count() == 0
            assert session.query(ModelBudgetReservationRow).count() == 0
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
            assert session.get(ConversationTurnRow, turn["id"]).run_id is None
        engine.dispose()


def test_chat_context_hash_migration_refuses_downgrade_with_prepared_run(tmp_path, master_key, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    database = tmp_path / "migration.db"
    url = f"sqlite:///{database}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        conv, _, turn, _ = prepared_turn(client, wid, agent)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run, _ = prepare_linked_chat_run(session, SecuritySettings(), "local-operator",
                wid, conv["id"], turn["id"], 20, 20)
            run_id = run.id
        # SQLite DDL is not transactional across a multi-revision downgrade.
        # Rehearse independent guards from the same pre-downgrade snapshot.
        copy = tmp_path / "migration-second-guard.db"
        with sqlite3.connect(database) as source, sqlite3.connect(copy) as target:
            source.backup(target)
        assert_legacy_and_current_downgrade_guards(
            config, 'model_run_state_events', 'knowledge_sources', 'Run events',
            current_reason='Refusing to discard recorded configuration provenance')
        engine.dispose()
        copy_url = f"sqlite:///{copy}"
        monkeypatch.setenv("DATABASE_URL", copy_url)
        copy_engine, copy_factory = make_session_factory(copy_url)
        with copy_factory.begin() as session:
            session.query(ModelRunStateEventRow).delete()
        assert_legacy_and_current_downgrade_guards(
            config, 'chat_run_context', 'knowledge_sources', 'chat run context hashes',
            current_reason='Refusing to discard recorded configuration provenance')
        with copy_factory() as session:
            assert session.get(ModelRunRow, run_id).context_sha256
        copy_engine.dispose()


def test_claim_rechecks_context_and_only_claims_once(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'claim.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        conv, _, turn, _ = prepared_turn(client, wid, agent)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_linked_chat_run(session, SecuritySettings(), "local-operator",
                wid, conv["id"], turn["id"], 20, 20)[0].id
        with factory.begin() as session:
            original = session.get(ConversationMessageRow, turn["message_id"]).content
            session.get(ConversationMessageRow, turn["message_id"]).content = "changed before claim"
        with pytest.raises(ModelRunError, match="CHAT_CONTEXT_CHANGED"):
            with factory.begin() as session:
                claim_linked_chat_dispatch(session, SecuritySettings(), wid, run_id)
        with factory.begin() as session:
            assert session.get(ModelRunRow, run_id).state == "queued"
            session.get(ConversationMessageRow, turn["message_id"]).content = original
        with factory.begin() as session:
            claimed, transcript, config = claim_linked_chat_dispatch(session, SecuritySettings(), wid, run_id)
            assert claimed and transcript.sha256 == session.get(ModelRunRow, run_id).context_sha256
            assert config.agent_id == agent and config.model_id == model["model_id"]
        with factory.begin() as session:
            assert claim_linked_chat_dispatch(session, SecuritySettings(), wid, run_id) == (False, None, None)
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 40
        engine.dispose()
