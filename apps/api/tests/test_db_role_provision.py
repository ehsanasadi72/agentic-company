"""Disposable PostgreSQL role lifecycle rehearsal; no real credentials or site data."""

import os
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest
from sqlalchemy import text

from agentic_company.db import make_session_factory
from agentic_company.db_role_config import DB_ROLE_FILES
from agentic_company.db_role_provision import provision_roles


GRANTS = Path(__file__).resolve().parents[3] / "scripts/db_role_grants.sql"


def test_worker_cannot_provision_roles(monkeypatch):
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with pytest.raises(RuntimeError, match="ROLE_PROVISION_DENIED"):
        provision_roles("postgresql+psycopg://fixture", {}, GRANTS)


@pytest.mark.skipif(not os.getenv("AGENTIC_COMPANY_TEST_DB_OWNER_URL"),
                    reason="Disposable PostgreSQL owner URL is required")
def test_role_creation_idempotence_authentication_and_revoke(monkeypatch):
    monkeypatch.delenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", raising=False)
    owner_url = os.environ["AGENTIC_COMPANY_TEST_DB_OWNER_URL"]
    target = urlsplit(owner_url)
    port = target.port
    urls = {role: f"postgresql+psycopg://{role}:fixture_{role}@127.0.0.1:{port}/agentic_company"
            for role in DB_ROLE_FILES.values()}
    provision_roles(owner_url, urls, GRANTS)
    provision_roles(owner_url, urls, GRANTS)
    for role, url in urls.items():
        engine, factory = make_session_factory(url, expected_role=role)
        try:
            with factory() as session:
                assert session.execute(text("SELECT current_user")).scalar() == role
        finally:
            engine.dispose()
    wrong = dict(urls)
    wrong["agentic_company_executor"] = wrong["agentic_company_executor"].replace(
        "fixture_agentic_company_executor", "invalid_fixture_password")
    with pytest.raises(psycopg.OperationalError):
        provision_roles(owner_url, wrong, GRANTS)
    with psycopg.connect(owner_url.replace("postgresql+psycopg://", "postgresql://", 1),
                         autocommit=True) as connection:
        connection.execute("REVOKE SELECT ON TABLE missions FROM agentic_company_executor")
    engine, _ = make_session_factory(urls["agentic_company_executor"], expected_role="agentic_company_executor")
    try:
        with pytest.raises(RuntimeError, match="privileges do not match"):
            with engine.connect():
                pass
    finally:
        engine.dispose()
    provision_roles(owner_url, urls, GRANTS)
    engine, factory = make_session_factory(urls["agentic_company_executor"], expected_role="agentic_company_executor")
    try:
        with factory() as session:
            assert session.execute(text("SELECT current_user")).scalar() == "agentic_company_executor"
    finally:
        engine.dispose()
