"""Verify operator stop and accounting at the native worker's real send boundary."""

import pytest
from sqlalchemy import event, select

from agentic_company import chat_dispatch
from agentic_company.db import ModelBudgetRow, ModelRunCallRow, ModelRunRow
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.tool_models import ToolInvocationRow
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_run_capabilities import bundle, dispatch, proposal, queue  # noqa: F401
from test_workspace_invitations import parallel


@pytest.mark.parametrize("operation", ["pause", "cancel"])
def test_stop_wins_before_provider_claim(bundle, operation):
    run_id = queue(bundle, bundle["grants"])
    route = bundle["path"] + "/run"
    client = bundle["client"]

    def stop():
        return client.post(f"{route}/{operation}")

    first, replay = parallel(stop, stop)
    assert first.status_code == replay.status_code == 200, (first.text, replay.text)
    sends = []
    assert dispatch(bundle, run_id, lambda *_args, **_kwargs: sends.append(run_id)).state == "not_claimed"
    assert not sends
    with bundle["factory"]() as session:
        run = session.get(ModelRunRow, run_id)
        assert run.state == {"pause": "paused", "cancel": "cancelled"}[operation]
        assert session.get(ModelRunCallRow, (run_id, 1)) is None
        budget = session.get(ModelBudgetRow, bundle["wid"])
        assert budget.spent_microusd == budget.reserved_microusd == 0


@pytest.mark.parametrize("operation", ["pause", "cancel"])
@pytest.mark.parametrize("transport_result", ["completed", "unknown"])
def test_stop_during_send_keeps_evidenced_outcome(bundle, operation, transport_result):
    run_id = queue(bundle, bundle["grants"])
    client, route = bundle["client"], bundle["path"] + "/run"
    sends = []

    def send(_url, _key, _payload, **_kwargs):
        sends.append(run_id)
        stopped = client.post(f"{route}/{operation}")
        assert stopped.status_code == 200, stopped.text
        observed = client.get(route).json()
        assert observed["state"] == "dispatching" and observed["stop_requested"]
        if transport_result == "unknown":
            raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)
        return answer(bundle["model"])

    assert dispatch(bundle, run_id, send).state == transport_result
    assert dispatch(bundle, run_id, send).state == "not_claimed"
    assert sends == [run_id]
    view = client.get(route).json()
    with bundle["factory"]() as session:
        run = session.get(ModelRunRow, run_id)
        budget = session.get(ModelBudgetRow, bundle["wid"])
        assert run.state == transport_result and view["state"] == transport_result
        call = session.get(ModelRunCallRow, (run_id, 1))
        if transport_result == "completed":
            assert call.state == "recorded"
            assert budget.spent_microusd > 0 and budget.reserved_microusd == 0
            assert view["reservation"]["state"] == "settled"
        else:
            assert call.state == "started"
            assert view["model_calls"][0]["state"] == "unknown"
            assert budget.spent_microusd == 0 and budget.reserved_microusd == run.budget_microusd
            assert view["reservation"]["state"] == "reserved"


@pytest.mark.parametrize("operation", ["pause", "cancel"])
def test_stop_after_committed_read_prevents_next_send(bundle, monkeypatch, operation):
    run_id = queue(bundle, bundle["grants"])
    record = chat_dispatch.record_model_tool_invocation
    sends = []

    def stop_after_commit(_session):
        response = bundle["client"].post(bundle["path"] + f"/run/{operation}")
        assert response.status_code == 200, response.text

    def record_and_stop(session, *args, **kwargs):
        recorded = record(session, *args, **kwargs)
        event.listen(session, "after_commit", stop_after_commit, once=True)
        return recorded

    def send(_url, _key, _payload, **_kwargs):
        sends.append(run_id)
        assert len(sends) == 1
        return proposal(bundle)

    monkeypatch.setattr(chat_dispatch, "record_model_tool_invocation", record_and_stop)
    dispatch(bundle, run_id, send)
    assert sends == [run_id]
    with bundle["factory"]() as session:
        run = session.get(ModelRunRow, run_id)
        assert run.state == {"pause": "paused", "cancel": "cancelled"}[operation]
        assert session.query(ToolInvocationRow).filter_by(run_id=run_id, state="completed").count() == 1
        assert list(session.scalars(select(ModelRunCallRow.state).where(ModelRunCallRow.run_id == run_id))) == [
            "recorded"]
        budget = session.get(ModelBudgetRow, bundle["wid"])
        assert budget.spent_microusd > 0 and budget.reserved_microusd == 0
