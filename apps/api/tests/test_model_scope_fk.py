"""Model configuration cannot cross Workspace boundaries after migration."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from agentic_company.migration_check import verify_schema


def test_model_scope_preflight_and_composite_constraints(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'model-scope.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "conversation_scope_fk")
    engine = create_engine(url)
    with engine.begin() as connection:
        for workspace in ('w1', 'w2'):
            connection.execute(text("INSERT INTO workspaces (id,name,description,blueprint_id,created_at) "
                "VALUES (:id,'Synthetic workspace','','blank',CURRENT_TIMESTAMP)"), {'id': workspace})
        connection.execute(text("""INSERT INTO model_connections
            (id,workspace_id,request_key,name,provider_kind,transport,base_url,
             credential_envelope,enabled,version,created_at)
            VALUES ('c1','w1','request-c','Router','nine_router','openai_chat',
                    'https://example.com/v1','encrypted',1,1,CURRENT_TIMESTAMP)"""))
        connection.execute(text("""INSERT INTO model_profiles
            (id,workspace_id,connection_id,request_key,request_sha256,name,model_id,
             connection_version,reasoning_effort,timeout_seconds,enabled,version,created_at)
            VALUES ('p1','w2','c1','request-p',:digest,'Model','model-1',
                    1,'none',60,1,1,CURRENT_TIMESTAMP)"""), {"digest": "a" * 64})
    with pytest.raises(RuntimeError, match="Model scope audit failed"):
        command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("UPDATE model_profiles SET workspace_id='w1' WHERE id='p1'"))
        connection.execute(text("""INSERT INTO model_connections
            (id,workspace_id,request_key,name,provider_kind,transport,base_url,
             credential_envelope,enabled,version,created_at)
            VALUES ('c2','w1','request-c2','Other router','nine_router','openai_chat',
                    'https://example.com/v1','encrypted',1,1,CURRENT_TIMESTAMP)"""))
        connection.execute(text("""INSERT INTO model_price_revisions
            (id,workspace_id,connection_id,model_profile_id,revision,
             input_microusd_per_million,output_microusd_per_million,created_at)
            VALUES ('wrong-price','w1','c2','p1',1,1,1,CURRENT_TIMESTAMP)"""))
    with pytest.raises(RuntimeError, match="Model scope audit failed"):
        command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM model_price_revisions WHERE id='wrong-price'"))
    command.upgrade(config, "head")
    verify_schema(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        with pytest.raises(IntegrityError):
            connection.execute(text("""INSERT INTO model_profiles
                (id,workspace_id,connection_id,request_key,request_sha256,name,model_id,
                 connection_version,reasoning_effort,timeout_seconds,enabled,version,created_at)
                VALUES ('p2','w2','c1','request-p2',:digest,'Other','model-2',
                        1,'none',60,1,1,CURRENT_TIMESTAMP)"""), {"digest": "b" * 64})
        connection.execute(text("""INSERT INTO organization_agents
            (id,workspace_id,name,role,capabilities_json,skill_ids_json,enabled,version,created_at)
            VALUES ('a1','w1','Agent','Tester','[]','[]',1,1,CURRENT_TIMESTAMP)"""))
        with pytest.raises(IntegrityError):
            connection.execute(text("""INSERT INTO agent_model_bindings
                (agent_id,workspace_id,model_id,version) VALUES ('a1','w2','p1',1)"""))
        with pytest.raises(IntegrityError):
            connection.execute(text("""INSERT INTO model_price_revisions
                (id,workspace_id,connection_id,model_profile_id,revision,
                 input_microusd_per_million,output_microusd_per_million,created_at)
                VALUES ('price','w1','c1','missing',1,1,1,CURRENT_TIMESTAMP)"""))
        with pytest.raises(IntegrityError):
            connection.execute(text("""INSERT INTO model_runs
                (id,workspace_id,request_key,agent_id,budget_microusd,
                 config_snapshot_json,state,version,created_at)
                VALUES ('run','w2','request-run','a1',10,'{}','queued',1,CURRENT_TIMESTAMP)"""))
    engine.dispose()
