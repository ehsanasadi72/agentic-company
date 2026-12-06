"""Verify direct and continuation admission fences introduced in the lifecycle merge."""
import os
from uuid import uuid4

import pytest

from agentic_company.db import (
    ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow, ModelRunRow,
    make_session_factory,
)
from agentic_company.model_runs import (
    ModelRunError, cancel_unstarted_model_run, prepare_model_run, prepare_priced_model_run,
)
from test_model_connections import master_key  # noqa: F401
from test_native_continuations import paused_with_read
from test_run_capabilities import bundle, queue  # noqa: F401
from test_workspace_invitations import parallel


@pytest.mark.parametrize("kind", ["priced", "unpriced"])
def test_direct_preparation_serializes_request_key(bundle, kind):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or str(bundle["factory"].kw["bind"].url)
    engine, factory = make_session_factory(url, expected_role="agentic_company_api" if api_url else None)
    wid, agent, request_id = bundle["wid"], bundle["agent"], str(uuid4())

    def prepare():
        with factory.begin() as session:
            if kind == "priced":
                return prepare_priced_model_run(session, wid, request_id, agent, 40, 20).id
            return prepare_model_run(session, wid, request_id, agent, 40).id

    try:
        first, replay = parallel(prepare, prepare)
        assert replay == first
        with factory() as session:
            assert session.query(ModelRunRow).filter_by(workspace_id=wid, request_key=request_id).count() == 1
            hold = session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid, run_id=first).one()
            assert hold.state == "reserved" and hold.reserved_microusd > 0
            assert session.get(ModelBudgetRow, wid).reserved_microusd == hold.reserved_microusd
        with factory.begin() as session:
            assert cancel_unstarted_model_run(session, wid, first)
        with factory() as session:
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
    finally:
        engine.dispose()


@pytest.mark.parametrize("reason", ["RUN_CANCELLED", "RESUME_REVIEW_REQUIRED"])
def test_contradictory_child_generation_retains_reserved_budget(bundle, reason):
    wid, factory = bundle["wid"], bundle["factory"]
    parent = paused_with_read(bundle)
    child = queue(bundle, bundle["grants"])
    try:
        with factory.begin() as session:
            session.get(ModelRunRow, child).version = 2
        with factory() as session:
            before = session.get(ModelBudgetRow, wid).reserved_microusd
            assert before > 0
        with pytest.raises(ModelRunError, match="RESUME_RELEASE_UNPROVED"):
            with factory.begin() as session:
                cancel_unstarted_model_run(session, wid, child, reason=reason)
        with factory() as session:
            assert session.get(ModelRunRow, child).state == "queued"
            assert session.get(ModelRunRow, parent).state == "paused"
            assert session.get(ConversationTurnRow, bundle["turn"]).run_id == child
            assert session.get(ModelRunCallRow, (child, 1)) is None
            assert session.get(ModelBudgetRow, wid).reserved_microusd == before
            assert session.query(ModelBudgetReservationRow).filter_by(run_id=child).one().state == "reserved"
    finally:
        with factory.begin() as session:
            session.get(ModelRunRow, child).version = 1
        with factory.begin() as session:
            cancel_unstarted_model_run(session, wid, child)
