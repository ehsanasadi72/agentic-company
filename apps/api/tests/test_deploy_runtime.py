import importlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, text

from agentic_company.deploy_check import check_database
from agentic_company.migration_check import verify_schema
from agentic_company.secrets import database_url
from agentic_company.storage_ops import create_archive, restore_archive, restore_stream, validate_archive

API_ROOT = Path(__file__).resolve().parents[1]


def test_database_url_file_and_conflict(tmp_path, monkeypatch):
    path = tmp_path / "url"
    path.write_text("postgresql+psycopg://user:fixture@db/database\n")
    path.chmod(0o600)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL_FILE", str(path))
    assert database_url() == "postgresql+psycopg://user:fixture@db/database"
    monkeypatch.setenv("DATABASE_URL", "another")
    with pytest.raises(RuntimeError):
        database_url()


@pytest.mark.parametrize("name", ["worker", "mission_worker", "mission_executor", "qa_worker",
    "task_dispatcher", "task_delivery_worker", "task_interaction_worker", "mission_task_worker",
    "collaboration_worker", "patch_snapshot_worker", "patch_model_worker"])
def test_every_worker_uses_the_mounted_database_url(name, tmp_path, monkeypatch):
    module = importlib.import_module("agentic_company." + name)
    path = tmp_path / "database-url"
    expected = "postgresql+psycopg://user:fixture@db/database"
    path.write_text(expected)
    path.chmod(0o600)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL_FILE", str(path))
    class Connected(Exception):
        pass
    def factory(actual, *, expected_role=None):
        assert actual == expected
        assert expected_role is None
        raise Connected()
    monkeypatch.setattr(module, "make_session_factory", factory)
    previous_mask = os.umask(0o077)
    try:
        with pytest.raises(Connected):
            module.main()
    finally:
        os.umask(previous_mask)


def test_migrations_and_readiness_from_database_file(tmp_path, monkeypatch):
    path = tmp_path / "database-url"
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    path.write_text(url)
    path.chmod(0o600)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL_FILE", str(path))
    monkeypatch.setenv("AGENTIC_COMPANY_ALEMBIC_CONFIG", str(API_ROOT / "alembic.ini"))
    with pytest.raises(RuntimeError, match="revision"):
        check_database()
    command.upgrade(Config(str(API_ROOT / "alembic.ini")), "head")
    # The production verifier starts without API routes or Alembic's import side effects.
    subprocess.run([sys.executable, "-m", "agentic_company.migration_check"], cwd=API_ROOT, check=True)
    with pytest.raises(RuntimeError, match="requires PostgreSQL"):
        check_database()
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE checkpoints (id INTEGER)"))
    verify_schema(engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE workspaces ADD COLUMN unexpected TEXT"))
    with pytest.raises(RuntimeError, match="columns"):
        verify_schema(engine)
    engine.dispose()


def test_workspace_archive_round_trip_with_links(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "calc.py").write_text("result = 42\n")
    (source / "relative-link").symlink_to("calc.py")
    os.link(source / "calc.py", source / "hard-link")
    archive = tmp_path / "workspaces.tar.gz"
    with archive.open("wb") as output:
        create_archive(source, output)
    target = tmp_path / "target"
    target.mkdir()
    validate_archive(archive, target)
    restore_archive(archive, target)
    assert (target / "calc.py").read_bytes() == (source / "calc.py").read_bytes()
    assert (target / "relative-link").is_symlink()
    assert (target / "relative-link").read_text() == "result = 42\n"
    assert (target / "hard-link").read_text() == "result = 42\n"
    with pytest.raises(ValueError, match="empty"):
        restore_archive(archive, target)


@pytest.mark.parametrize("kind", ["traversal", "absolute-link", "fifo"])
def test_unsafe_archive_is_rejected_before_extracting_any_files(tmp_path, kind):
    path = tmp_path / "unsafe.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        first = tarfile.TarInfo("valid.txt")
        first.size = 2
        archive.addfile(first, io.BytesIO(b"ok"))
        bad = tarfile.TarInfo("../escape" if kind == "traversal" else "bad")
        if kind == "absolute-link":
            bad.type, bad.linkname = tarfile.SYMTYPE, "/etc/passwd"
        if kind == "fifo":
            bad.type = tarfile.FIFOTYPE
        archive.addfile(bad)
    target = tmp_path / "target"
    target.mkdir()
    with pytest.raises(tarfile.TarError):
        restore_archive(path, target)
    assert list(target.iterdir()) == []
    assert not (tmp_path / "escape").exists()


def test_backup_rejects_an_outside_workspace_link(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "outside").symlink_to("/etc/passwd")
    with pytest.raises(tarfile.TarError):
        create_archive(source, io.BytesIO())


def test_stdin_restore_checks_all_members_before_writing_and_cleans_spool(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name in ("valid.txt", "../escape"):
            item = tarfile.TarInfo(name)
            item.size = 2
            archive.addfile(item, io.BytesIO(b"ok"))
    stream.seek(0)
    with pytest.raises(tarfile.TarError):
        restore_stream(stream, target)
    assert not list(target.iterdir()) and not (tmp_path / "escape").exists()
    with pytest.raises(tarfile.TarError):
        restore_stream(io.BytesIO(b"truncated"), target)
    assert not list(target.iterdir())


def test_stdin_restore_uses_target_storage_and_preserves_binary_links(tmp_path, monkeypatch):
    source, target = tmp_path / "source", tmp_path / "target"
    source.mkdir(); target.mkdir()
    content = bytes(range(256)) * 8192
    (source / "binary").write_bytes(content)
    (source / "link").symlink_to("binary")
    os.link(source / "binary", source / "hardlink")
    stream = io.BytesIO()
    create_archive(source, stream)
    stream.seek(0)
    # /tmp need not have room: the streamed archive is staged on the data volume.
    monkeypatch.setenv("TMPDIR", str(tmp_path / "missing-tmpfs"))
    restore_stream(stream, target)
    assert (target / "binary").read_bytes() == content
    assert (target / "link").is_symlink() and (target / "link").read_bytes() == content
    assert (target / "hardlink").stat().st_ino == (target / "binary").stat().st_ino
    assert {p.name for p in target.iterdir()} == {"binary", "link", "hardlink"}
    with pytest.raises(ValueError, match="empty"):
        restore_stream(io.BytesIO(b"ignored"), target)


def test_secret_permissions_only_touch_known_regular_files(tmp_path, monkeypatch):
    from agentic_company.deploy_check import fix_secret_permissions
    from agentic_company.secrets import SERVER_SECRET_NAMES
    touched = []
    for name in SERVER_SECRET_NAMES:
        (tmp_path / name).write_text("fixture")
    extra = tmp_path / "unrelated"
    extra.write_text("preserve")
    extra.chmod(0o644)
    monkeypatch.setattr(os, "fchown", lambda fd, uid, gid: touched.append((uid, gid)))
    fix_secret_permissions(tmp_path)
    assert touched == [(10001, 10001)] * len(SERVER_SECRET_NAMES)
    assert extra.stat().st_mode & 0o777 == 0o644
    assert all((tmp_path / name).stat().st_mode & 0o777 == 0o600 for name in SERVER_SECRET_NAMES)


def test_secret_permissions_reject_external_hard_link(tmp_path, monkeypatch):
    from agentic_company.deploy_check import fix_secret_permissions
    outside = tmp_path / "outside"
    outside.write_text("preserve")
    directory = tmp_path / "secrets"
    directory.mkdir()
    os.link(outside, directory / "db_password")
    def forbidden(*args):
        raise AssertionError("A linked file must not be re-owned")
    monkeypatch.setattr(os, "fchown", forbidden)
    with pytest.raises(RuntimeError, match="hard links"):
        fix_secret_permissions(directory)


@pytest.mark.parametrize("module_name,function_name,key_name,model_name", [
    ("mission_graph", "openai_planner", "AGENTIC_COMPANY_PLANNER_API_KEY", "AGENTIC_COMPANY_PLANNER_MODEL"),
    ("collaboration_graph", "runtime_adviser", "AGENTIC_COMPANY_COLLAB_API_KEY", "AGENTIC_COMPANY_COLLAB_MODEL"),
    ("patch_model_worker", "model_suggestor", "AGENTIC_COMPANY_PATCH_API_KEY", "AGENTIC_COMPANY_PATCH_MODEL"),
])
def test_placeholder_keys_never_call_a_model(module_name, function_name, key_name, model_name, monkeypatch):
    monkeypatch.delenv(key_name + "_FILE", raising=False)
    monkeypatch.setenv(key_name, "NOT_CONFIGURED")
    monkeypatch.setenv(model_name, "fixture-model")
    import langchain_openai
    def forbidden(*args, **kwargs):
        raise AssertionError("Placeholder credentials must not reach the provider")
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", forbidden)
    module = importlib.import_module("agentic_company." + module_name)
    with pytest.raises(RuntimeError, match="MODEL_NOT_CONFIGURED"):
        getattr(module, function_name)()
