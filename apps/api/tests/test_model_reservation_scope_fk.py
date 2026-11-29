"""A reservation may flush before its Run but must match by commit."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from agentic_company.migration_check import verify_schema


def test_reservation_scope_preflight_and_deferred_fk(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'reservation-scope.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "model_scope_fk")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO workspaces (id,name,description,blueprint_id,created_at) "
                                "VALUES ('w1','First','','blank',CURRENT_TIMESTAMP), "
                                "('w2','Second','','blank',CURRENT_TIMESTAMP)"))
        connection.execute(text("""INSERT INTO model_budget_reservations
            (id,workspace_id,run_id,reserved_microusd,state)
            VALUES ('orphan','w1','missing',10,'reserved')"""))
    with pytest.raises(RuntimeError, match="Model reservation scope audit failed"):
        command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM model_budget_reservations WHERE id='orphan'"))
    command.upgrade(config, "head")
    verify_schema(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.execute(text("""INSERT INTO organization_agents
            (id,workspace_id,name,role,capabilities_json,skill_ids_json,enabled,version,created_at)
            VALUES ('agent','w1','Agent','Tester','[]','[]',1,1,CURRENT_TIMESTAMP)"""))
        # This order matches prepare_model_run: reserve/flush, then add Run.
        connection.execute(text("""INSERT INTO model_budget_reservations
            (id,workspace_id,run_id,reserved_microusd,state)
            VALUES ('valid','w1','run',10,'reserved')"""))
        connection.execute(text("""INSERT INTO model_runs
            (id,workspace_id,request_key,agent_id,budget_microusd,
             config_snapshot_json,state,version,created_at)
            VALUES ('run','w1','request','agent',10,'{}','queued',1,CURRENT_TIMESTAMP)"""))
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.execute(text("""INSERT INTO model_budget_reservations
                (id,workspace_id,run_id,reserved_microusd,state)
                VALUES ('cross','w2','run',10,'reserved')"""))
    engine.dispose()
