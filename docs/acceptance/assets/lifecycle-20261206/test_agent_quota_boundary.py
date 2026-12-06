"""Verify Agent quota accounting at the real installation default."""
import os
from uuid import uuid4

import pytest

from agentic_company.db import ModelBudgetReservationRow, ModelRunRow, make_session_factory
from agentic_company.model_budgets import ModelBudgetError
from agentic_company.model_runs import cancel_unstarted_model_run, prepare_priced_model_run
from agentic_company.workload_quotas import model_quota_summary
from test_model_connections import master_key  # noqa: F401
from test_run_capabilities import bundle  # noqa: F401
from test_workspace_invitations import parallel


def test_agent_quota_contention_preserves_replay_and_releases_one_slot(bundle):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or str(bundle["factory"].kw["bind"].url)
    engine, factory = make_session_factory(url, expected_role="agentic_company_api" if api_url else None)
    wid, agent = bundle["wid"], bundle["agent"]

    def prepare(key):
        with factory.begin() as session:
            return prepare_priced_model_run(session, wid, key, agent, 40, 20).id

    def attempt(key):
        try:
            return key, prepare(key)
        except ModelBudgetError as error:
            assert error.code == "AGENT_MODEL_QUOTA_EXCEEDED"
            return key, None

    pending = []
    try:
        for _ in range(15):
            pending.append(prepare(str(uuid4())))
        first, second = parallel(lambda: attempt(str(uuid4())), lambda: attempt(str(uuid4())))
        assert [result[1] is not None for result in (first, second)].count(True) == 1
        winner, loser = (first, second) if first[1] else (second, first)
        pending.append(winner[1])
        assert prepare(winner[0]) == winner[1]
        with pytest.raises(ModelBudgetError, match="AGENT_MODEL_QUOTA_EXCEEDED"):
            prepare(loser[0])
        with factory() as session:
            assert session.query(ModelRunRow).filter_by(workspace_id=wid).count() == 16
            assert session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid, state="reserved").count() == 16
            summary = model_quota_summary(session, wid)
            assert summary["outstanding_reservations"] == 16
            assert summary["agents"] == {"limit_per_scope": 16, "peak_outstanding": 16, "scopes_at_limit": 1}
            assert summary["projects"]["scopes_at_limit"] == 0
            assert agent not in str(summary)
        with factory.begin() as session:
            assert cancel_unstarted_model_run(session, wid, pending.pop())
        pending.append(prepare(loser[0]))
        with factory() as session:
            assert session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid, state="reserved").count() == 16
    finally:
        for run_id in pending:
            with factory.begin() as session:
                cancel_unstarted_model_run(session, wid, run_id)
        engine.dispose()
