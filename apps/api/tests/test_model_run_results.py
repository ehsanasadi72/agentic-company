from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text

from agentic_company.conversation_runs import link_queued_run
from agentic_company.db import (ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow,
                         ModelRunRow, make_session_factory)
from agentic_company.main import create_app
from agentic_company.model_run_results import finalize_conversation_run, settle_dispatched_model_usage
from agentic_company.model_runs import (ModelRunError, claim_model_dispatch,
                                 mark_model_outcome_unknown, prepare_priced_model_run)
from agentic_company.oidc import SecuritySettings
from agentic_company.run_events import ModelRunStateEventRow
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup


def prepared_turn(client, wid, agent):
    base = f"/api/workspaces/{wid}/conversations"
    conv = client.post(base, json={"request_id": str(uuid4()), "title": "Private", "agent_id": agent}).json()
    message = client.post(f"{base}/{conv['id']}/messages", json={
        "request_id": str(uuid4()), "content": "Explain this briefly"}).json()
    key = str(uuid4())
    turns = f"{base}/{conv['id']}/turns"
    turn = client.post(turns, json={"request_id": key, "message_id": message["id"]}).json()
    return conv, turns, turn, key


def price(client, wid, provider, model, revision, rate):
    path = f"/api/workspaces/{wid}/model-connections/{provider['id']}/models/{model['id']}/pricing"
    result = client.put(path, json={"expected_revision": revision, "expected_connection_version": 1,
        "expected_model_version": 1, "input_microusd_per_million": rate,
        "output_microusd_per_million": rate})
    assert result.status_code == 200, result.text


def test_priced_response_pins_rate_and_settles_once_with_private_reply(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'priced.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        conv, turns, turn, key = prepared_turn(client, wid, agent)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            with pytest.raises(ModelRunError, match="PRICE_NOT_CONFIGURED"):
                prepare_priced_model_run(session, wid, key, agent, 20, 20)
        price(client, wid, provider, model, 0, 1_000_000)
        with factory.begin() as session:
            run_id = prepare_priced_model_run(session, wid, key, agent, 20, 20).id
        price(client, wid, provider, model, 1, 2_000_000)
        with factory.begin() as session:
            assert prepare_priced_model_run(session, wid, key, agent, 20, 20).id == run_id
            with pytest.raises(ModelRunError, match="REQUEST_CONFLICT"):
                prepare_priced_model_run(session, wid, key, agent, 20, 21)
            link_queued_run(session, SecuritySettings(), "local-operator", wid, conv["id"], turn["id"], run_id)
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        with factory.begin() as session:
            with pytest.raises(ModelRunError, match="USAGE_EXCEEDS_BOUND"):
                finalize_conversation_run(session, wid, run_id, turn["id"], "A private reply", 21, 0)
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 40
            assert session.get(ConversationTurnRow, turn["id"]).response_text is None
        with factory.begin() as session:
            result = finalize_conversation_run(session, wid, run_id, turn["id"], "A private reply", 3, 4)
            assert result.state == "completed" and result.input_tokens_used == 3
        with factory.begin() as session:
            assert finalize_conversation_run(session, wid, run_id, turn["id"], "A private reply", 3, 4).id == run_id
            with pytest.raises(ModelRunError, match="RESULT_CONFLICT"):
                finalize_conversation_run(session, wid, run_id, turn["id"], "Different", 3, 4)
        with factory() as session:
            budget = session.get(ModelBudgetRow, wid)
            assert budget.spent_microusd == 7 and budget.reserved_microusd == 0
            reservation = session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).one()
            assert reservation.state == "settled" and reservation.actual_microusd == 7
            assert session.get(ConversationTurnRow, turn["id"]).response_text == "A private reply"
            assert [(row.run_version, row.state) for row in session.scalars(
                select(ModelRunStateEventRow).where(ModelRunStateEventRow.run_id == run_id)
                .order_by(ModelRunStateEventRow.id))] == [
                    (1, "queued"), (2, "dispatching"), (3, "completed")]
        visible = client.get(turns).json()["items"][0]
        assert visible["state"] == "completed" and visible["response_available"]
        assert visible["response_text"] == "A private reply"
        engine.dispose()


def test_known_usage_can_settle_a_priced_run_without_a_conversation(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'standalone-usage.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        engine, factory = make_session_factory(url)
        try:
            with factory.begin() as session:
                run_id = prepare_priced_model_run(session, wid, str(uuid4()), agent, 20, 10).id
            with factory.begin() as session:
                assert claim_model_dispatch(session, wid, run_id)
            with factory.begin() as session:
                budget = session.scalar(select(ModelBudgetRow).where(
                    ModelBudgetRow.workspace_id == wid).with_for_update())
                run = session.scalar(select(ModelRunRow).where(ModelRunRow.id == run_id,
                    ModelRunRow.workspace_id == wid).with_for_update())
                assert budget.reserved_microusd == 30
                settle_dispatched_model_usage(session, run, 5, 3)
            with factory.begin() as session:
                budget = session.get(ModelBudgetRow, wid)
                run = session.get(ModelRunRow, run_id)
                assert run.state == "completed" and run.input_tokens_used == 5 and run.output_tokens_used == 3
                assert budget.spent_microusd == 8 and budget.reserved_microusd == 0
                assert session.query(ConversationTurnRow).count() == 0
                with pytest.raises(ModelRunError, match="RESULT_NOT_ELIGIBLE"):
                    settle_dispatched_model_usage(session, run, 5, 3)
        finally:
            engine.dispose()


def test_missing_usage_never_releases_reservation_or_claims_success(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'unknown.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        conv, turns, turn, key = prepared_turn(client, wid, agent)
        price(client, wid, provider, model, 0, 1_000_000)
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_priced_model_run(session, wid, key, agent, 20, 20).id
            link_queued_run(session, SecuritySettings(), "local-operator", wid, conv["id"], turn["id"], run_id)
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        with factory.begin() as session:
            with pytest.raises(ModelRunError, match="RESULT_INVALID"):
                finalize_conversation_run(session, wid, run_id, turn["id"], "reply", None, 2)
            assert mark_model_outcome_unknown(session, wid, run_id)
        with factory() as session:
            assert session.get(ModelRunRow, run_id).state == "unknown"
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 40
            assert session.get(ConversationTurnRow, turn["id"]).response_text is None
        visible = client.get(turns).json()["items"][0]
        assert visible["state"] == "unknown" and visible["response_available"] is False
        engine.dispose()


def test_usage_migration_rejects_downgrade_with_private_response(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO conversation_turns (id,workspace_id,conversation_id,message_id,request_key,state,blocked_reason,response_text,created_at) VALUES ('turn','w','c','m','r','completed','','private answer',CURRENT_TIMESTAMP)"))
    assert_legacy_and_current_downgrade_guards(config, 'model_usage_finalization',
                                              'conversation_run_link', 'priced model responses')
    with engine.connect() as connection:
        assert connection.execute(text("SELECT response_text FROM conversation_turns WHERE id='turn'")).scalar_one() == "private answer"
    engine.dispose()


def test_two_step_reservation_rounds_each_possible_provider_call(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'rounding.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1)
        engine, factory = make_session_factory(url)
        try:
            with factory.begin() as session:
                run = prepare_priced_model_run(session, wid, str(uuid4()), agent, 2, 2, steps=2)
                assert run.budget_microusd == 4
            with factory() as session:
                assert session.get(ModelBudgetRow, wid).reserved_microusd == 4
        finally:
            engine.dispose()
