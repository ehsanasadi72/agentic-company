from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agentic_company.main import create_app
from agentic_company.model_prices import estimate_text_cost
from test_model_connections import master_key, body  # noqa: F401
from test_model_profiles import profile
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_cost_estimate_is_integer_bounded_and_rounds_up():
    assert estimate_text_cost(1,1,1,1)==2
    assert estimate_text_cost(1_000_000,2_000_000,10,20)==50
    assert estimate_text_cost(0,0,0,0)==0
    for values in [(True,1,1,1),(-1,1,1,1),(1,1,1.0,1),(10_000_001,1,1,1),(1,1,1_000_000_000_001,1)]:
        with pytest.raises(ValueError): estimate_text_cost(*values)


def test_model_prices_are_scoped_revisioned_and_unverified(tmp_path, master_key):
    url=f"sqlite:///{tmp_path / 'prices.db'}"
    with TestClient(create_app(url)) as client:
        def wid(name): return client.post('/api/workspaces',json={'name':name,'blueprint_id':'blank'}).json()['id']
        one, two=wid('One workspace'),wid('Other workspace')
        base=f'/api/workspaces/{one}/model-connections'
        connection=client.post(base,json=body()).json()
        model=client.post(f"{base}/{connection['id']}/models",json=profile()).json()
        path=f"{base}/{connection['id']}/models/{model['id']}/pricing"
        assert client.get(path).json()['configured'] is False
        data={'expected_revision':0,'expected_connection_version':1,'expected_model_version':1,
              'input_microusd_per_million':500000,'output_microusd_per_million':1000000}
        result=client.put(path,json=data)
        assert result.status_code==200 and result.json()['revision']==1 and result.json()['verified'] is False
        assert result.json()['estimation_available'] is False
        assert client.put(path,json=data).status_code==409
        assert client.put(path,json={**data,'expected_revision':1,'input_microusd_per_million':True}).status_code==422
        assert client.put(path,json={**data,'expected_revision':1,'output_microusd_per_million':2000000}).json()['revision']==2
        from sqlalchemy import select
        from agentic_company.db import ModelPriceRevisionRow, make_session_factory
        engine, factory = make_session_factory(url)
        with factory() as session:
            revisions = session.scalars(select(ModelPriceRevisionRow).order_by(ModelPriceRevisionRow.revision)).all()
            assert [(item.revision, item.output_microusd_per_million) for item in revisions] == [(1, 1000000), (2, 2000000)]
        engine.dispose()
        assert client.get(f"/api/workspaces/{two}/model-connections/{connection['id']}/models/{model['id']}/pricing").status_code==404
        assert client.post(f"{base}/{connection['id']}/disable",json={'expected_version':1}).status_code==200
        assert client.put(path,json={**data,'expected_revision':2,'expected_connection_version':2}).status_code==409


def test_model_prices_are_admin_only(secured, master_key):
    client,_,token,_=secured
    wid=workspace(client,token); admin={'Authorization':'Bearer '+token('admin')}
    base=f'/api/workspaces/{wid}/model-connections'
    connection=client.post(base,headers=admin,json=body()).json()
    model=client.post(f"{base}/{connection['id']}/models",headers=admin,json=profile()).json()
    path=f"{base}/{connection['id']}/models/{model['id']}/pricing"
    grant(client,token,wid,'editor','editor'); editor={'Authorization':'Bearer '+token('editor')}
    assert client.get(path,headers=editor).status_code==403
    assert client.get(path,headers=admin).status_code==200


def test_price_migration_refuses_to_discard_history(tmp_path,monkeypatch,master_key):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    url=f"sqlite:///{tmp_path / 'prices-migration.db'}"
    monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config,'head')
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/model-connections'
        connection=client.post(base,json=body()).json()
        model=client.post(f"{base}/{connection['id']}/models",json=profile()).json()
        path=f"{base}/{connection['id']}/models/{model['id']}/pricing"
        assert client.put(path,json={'expected_revision':0,'expected_connection_version':1,'expected_model_version':1,
            'input_microusd_per_million':1,'output_microusd_per_million':2}).status_code==200
        assert_legacy_and_current_downgrade_guards(config, 'model_prices', 'model_runs', 'model price revisions')
        assert client.get(path).json()['revision']==1
