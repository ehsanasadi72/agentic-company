"""A data-bearing upgrade retains private rows and refuses invalid scope."""

import hashlib
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from migration_test_helpers import LegacyAgentProfileRow, LegacyConversationRow, LegacyWorkspaceRow, schema_signature
from agentic_company.db import (
    KnowledgeSourceRow, ManagedArtifactRow, MemoryRecordRow,
)
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = "registry_workspace_scope_fk"
HEAD = "private_record_workspace_scope"
ROOTS = (LegacyConversationRow, KnowledgeSourceRow, ManagedArtifactRow, MemoryRecordRow)


@pytest.fixture
def populated(database):
    command.upgrade(database.config, PARENT)
    with Session(database.engine, expire_on_commit=False) as session:
        local = LegacyWorkspaceRow(name="Private records", blueprint_id="blank")
        foreign = LegacyWorkspaceRow(name="Other records", blueprint_id="blank")
        session.add_all([local, foreign])
        session.flush()
        local_agent = LegacyAgentProfileRow(workspace_id=local.id, name="Local", role="Assistant")
        foreign_agent = LegacyAgentProfileRow(workspace_id=foreign.id, name="Foreign", role="Assistant")
        session.add_all([local_agent, foreign_agent])
        session.flush()

        owner = {"workspace_id": local.id, "owner_principal_id": "test-owner"}
        private = {**owner, "visibility": "private"}
        sample = b"Small file"
        rows = [
            LegacyConversationRow(**owner, request_key=str(uuid4()), title="Private session", agent_id=local_agent.id),
            KnowledgeSourceRow(**private, request_key=str(uuid4()), title="Private source", format="markdown"),
            ManagedArtifactRow(**private, request_key=str(uuid4()), filename="small.txt", media_type="text/plain",
                               size_bytes=len(sample), sha256=hashlib.sha256(sample).hexdigest(), content=sample),
            MemoryRecordRow(**private, request_key=str(uuid4()), kind="fact"),
        ]
        standalone = LegacyConversationRow(**owner, request_key=str(uuid4()), title="Without assigned Agent")
        session.add_all([*rows, standalone])
        session.commit()
        return database, {row.__tablename__: row.id for row in rows}, standalone.id, foreign_agent.id


def snapshot(engine):
    with engine.connect() as connection:
        return {row.__tablename__: connection.execute(select(row.__table__).order_by(row.id)).all()
                for row in ROOTS}


@pytest.mark.parametrize("foreign_agent", [False, True], ids=["orphan-content", "cross-workspace-agent"])
def test_private_record_preflight_stops_before_ddl(populated, foreign_agent):
    database, rows, conversation, foreign = populated
    with database.engine.begin() as connection:
        if foreign_agent:
            connection.execute(text("UPDATE conversations SET agent_id=:agent WHERE id=:id"),
                               {"agent": foreign, "id": conversation})
        else:
            connection.execute(text("UPDATE memory_records SET workspace_id=:workspace WHERE id=:id"),
                               {"workspace": str(uuid4()), "id": rows["memory_records"]})
    before = schema_signature(database.engine)
    stored = snapshot(database.engine)
    with pytest.raises(RuntimeError, match="Private record workspace scope audit failed"):
        command.upgrade(database.config, HEAD)
    assert schema_signature(database.engine) == before and snapshot(database.engine) == stored
    with database.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == PARENT


def test_private_record_scope_enforced_with_legacy_rows_intact(populated):
    database, rows, conversation, foreign = populated
    stored = snapshot(database.engine)
    command.upgrade(database.config, HEAD)
    assert snapshot(database.engine) == stored
    with database.engine.connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
        for table, identifier in rows.items():
            with pytest.raises(IntegrityError), connection.begin():
                connection.execute(text(f"UPDATE {table} SET workspace_id=:workspace WHERE id=:id"),
                                   {"workspace": str(uuid4()), "id": identifier})
        with pytest.raises(IntegrityError), connection.begin():
            connection.execute(text("UPDATE conversations SET agent_id=:agent WHERE id=:id"),
                               {"agent": foreign, "id": conversation})
        if connection.dialect.name == "postgresql":
            validated = set(connection.exec_driver_sql(
                "SELECT conname FROM pg_constraint WHERE contype='f' AND convalidated"
            ).scalars())
            assert {"fk_conversation_workspace", "fk_knowledge_source_workspace", "fk_memory_record_workspace",
                    "fk_managed_artifact_workspace", "fk_conversation_agent_scope"} <= validated
    before = schema_signature(database.engine)
    with pytest.raises(RuntimeError, match="application data exists"):
        command.downgrade(database.config, PARENT)
    assert schema_signature(database.engine) == before and snapshot(database.engine) == stored
