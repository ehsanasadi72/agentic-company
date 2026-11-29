"""Migration rejects orphan turns and the database enforces conversation scope."""
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError


def test_scope_migration_rejects_orphan_then_enforces_message_scope(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'scope.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "knowledge_scope_fk")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO conversation_turns
            (id, workspace_id, conversation_id, message_id, request_key, state, blocked_reason, created_at)
            VALUES ('orphan', 'w1', 'missing', 'missing', 'request', 'blocked', '', CURRENT_TIMESTAMP)"""))
    with pytest.raises(RuntimeError, match="Conversation scope audit failed"):
        command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM conversation_turns WHERE id='orphan'"))
    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.execute(text("INSERT INTO workspaces (id,name,description,blueprint_id,created_at) "
                                "VALUES ('w1','First','','blank',CURRENT_TIMESTAMP), "
                                "('w2','Second','','blank',CURRENT_TIMESTAMP)"))
        connection.execute(text("""INSERT INTO conversations
            (id, workspace_id, owner_principal_id, request_key, title, next_sequence, created_at)
            VALUES ('c1', 'w1', 'operator', :key, 'Fixture', 2, CURRENT_TIMESTAMP)"""), {"key": str(uuid4())})
        connection.execute(text("""INSERT INTO conversation_messages
            (id, workspace_id, conversation_id, request_key, sequence, author_principal_id, content, created_at)
            VALUES ('m1', 'w1', 'c1', :key, 1, 'operator', 'fixture', CURRENT_TIMESTAMP)"""),
            {"key": str(uuid4())})
        with pytest.raises(IntegrityError):
            connection.execute(text("""INSERT INTO conversation_turns
                (id, workspace_id, conversation_id, message_id, request_key, state, blocked_reason, created_at)
                VALUES ('t1', 'w2', 'c1', 'm1', :key, 'blocked', '', CURRENT_TIMESTAMP)"""),
                {"key": str(uuid4())})
    engine.dispose()
