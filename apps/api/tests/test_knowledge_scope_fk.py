"""Knowledge revisions cannot cross a Workspace boundary during migration or writes."""
from pathlib import Path
import hashlib
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError


def test_migration_checks_existing_scope_then_enforces_composite_fk(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'scope.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "chat_run_context")
    engine = create_engine(url)
    source_id, revision_id = str(uuid4()), str(uuid4())
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO workspaces (id,name,description,blueprint_id,created_at) "
                                "VALUES ('workspace-one','First','','blank',CURRENT_TIMESTAMP), "
                                "('workspace-two','Second','','blank',CURRENT_TIMESTAMP)"))
        connection.execute(text("""INSERT INTO knowledge_sources
            (id, workspace_id, owner_principal_id, request_key, title, format, visibility,
             status, current_revision, version, created_at)
            VALUES (:id, 'workspace-one', 'fixture', :key, 'Fixture', 'text', 'private',
                    'active', 1, 1, CURRENT_TIMESTAMP)"""), {"id": source_id, "key": str(uuid4())})
        connection.execute(text("""INSERT INTO knowledge_revisions
            (id, workspace_id, source_id, request_key, revision, content_sha256, content, created_at)
            VALUES (:id, 'workspace-two', :source, :key, 1, :digest, 'fixture', CURRENT_TIMESTAMP)"""),
            {"id": revision_id, "source": source_id, "key": str(uuid4()),
             "digest": hashlib.sha256(b"fixture").hexdigest()})
    with pytest.raises(RuntimeError, match="Knowledge source scope audit failed"):
        command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("UPDATE knowledge_revisions SET workspace_id='workspace-one' WHERE id=:id"),
                           {"id": revision_id})
    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        with pytest.raises(IntegrityError):
            connection.execute(text("UPDATE knowledge_revisions SET workspace_id='workspace-two' WHERE id=:id"),
                               {"id": revision_id})
    engine.dispose()
