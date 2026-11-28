from uuid import uuid4

import pytest
from sqlalchemy import select
from agentic_company.db import Base, ModelBudgetRow, ModelBudgetReservationRow, WorkspaceRow, make_session_factory
from agentic_company.model_budgets import ModelBudgetError, reserve_model_budget, settle_model_budget


def test_budget_reservation_and_reconciliation_fail_closed(tmp_path):
    engine, factory = make_session_factory(f"sqlite:///{tmp_path / 'budget.db'}")
    Base.metadata.create_all(engine)
    wid, other, run = str(uuid4()), str(uuid4()), str(uuid4())
    with factory.begin() as session:
        session.add_all([WorkspaceRow(id=wid, name="Funded", blueprint_id="blank"),
                         WorkspaceRow(id=other, name="Unfunded", blueprint_id="blank")])
        session.flush()
        session.add(ModelBudgetRow(workspace_id=wid, limit_microusd=100, reserved_microusd=0, spent_microusd=0))
    with factory.begin() as session:
        first = reserve_model_budget(session, wid, run, 60)
        assert reserve_model_budget(session, wid, run, 60).id == first.id
        with pytest.raises(ModelBudgetError, match='RESERVATION_CONFLICT'):
            reserve_model_budget(session, wid, run, 61)
        with pytest.raises(ModelBudgetError, match='BUDGET_EXCEEDED'):
            reserve_model_budget(session, wid, str(uuid4()), 41)
        with pytest.raises(ModelBudgetError, match='BUDGET_NOT_CONFIGURED'):
            reserve_model_budget(session, other, str(uuid4()), 1)
        for invalid in [0, -1, True, 1.1, 1_000_000_000_001]:
            with pytest.raises(ModelBudgetError, match='INVALID_AMOUNT'):
                reserve_model_budget(session, wid, str(uuid4()), invalid)
    # Unknown outcome leaves the original amount reserved and blocks overspending.
    with factory.begin() as session:
        budget = session.get(ModelBudgetRow, wid)
        assert budget.reserved_microusd == 60 and budget.spent_microusd == 0
        settle_model_budget(session, wid, run, 110)
        assert settle_model_budget(session, wid, run, 110).state == 'settled'
        with pytest.raises(ModelBudgetError, match='RESERVATION_FINALIZED'):
            reserve_model_budget(session, wid, run, 60)
        with pytest.raises(ModelBudgetError, match='SETTLEMENT_CONFLICT'):
            settle_model_budget(session, wid, run, 109)
    with factory.begin() as session:
        budget = session.get(ModelBudgetRow, wid)
        assert budget.reserved_microusd == 0 and budget.spent_microusd == 110
        with pytest.raises(ModelBudgetError, match='BUDGET_EXCEEDED'):
            reserve_model_budget(session, wid, str(uuid4()), 1)
        assert len(session.scalars(select(ModelBudgetReservationRow)).all()) == 1
    engine.dispose()


def test_budget_updates_roll_back_with_run_transaction(tmp_path):
    engine, factory = make_session_factory(f"sqlite:///{tmp_path / 'rollback.db'}")
    Base.metadata.create_all(engine)
    wid, run = str(uuid4()), str(uuid4())
    with factory.begin() as session:
        session.add(WorkspaceRow(id=wid, name="Budget rollback", blueprint_id="blank"))
        session.flush()
        session.add(ModelBudgetRow(workspace_id=wid, limit_microusd=100, reserved_microusd=0, spent_microusd=0))
    with pytest.raises(RuntimeError):
        with factory.begin() as session:
            reserve_model_budget(session, wid, run, 80)
            raise RuntimeError('run creation failed')
    with factory.begin() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        assert session.scalar(select(ModelBudgetReservationRow)) is None
    engine.dispose()


def test_budget_migration_downgrade_preserves_existing_ledger(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    url = f"sqlite:///{tmp_path / 'budget-migrations.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'head')
    engine, factory = make_session_factory(url)
    wid = str(uuid4())
    with factory.begin() as session:
        session.add(WorkspaceRow(id=wid, name="Retained ledger", blueprint_id="blank"))
        session.flush()
        session.add(ModelBudgetRow(workspace_id=wid, limit_microusd=100, reserved_microusd=0, spent_microusd=0))
    assert_legacy_and_current_downgrade_guards(config, 'model_budgets',
                                              'agent_model_bindings', 'model budgets or reservations')
    with factory.begin() as session:
        assert session.get(ModelBudgetRow, wid).limit_microusd == 100
    engine.dispose()
