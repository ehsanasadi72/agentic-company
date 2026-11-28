"""Create and verify opt-in least-privilege database roles during migration."""

import os
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

import psycopg
from psycopg import sql

from agentic_company.db_role_config import validated_role_urls
from agentic_company.db_role_policy import check_process_role_privileges
from agentic_company.secrets import database_url


def _psycopg_url(value: str) -> str:
    if not value.startswith("postgresql+psycopg://"):
        raise RuntimeError("ROLE_PROVISION_DENIED")
    return value.replace("postgresql+psycopg://", "postgresql://", 1)


def _grant_statements(path: Path) -> list[str]:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 200_000:
        raise RuntimeError("ROLE_GRANTS_UNAVAILABLE")
    lines = [line for line in path.read_text().splitlines()
             if not line.lstrip().startswith("--")]
    statements = [item.strip() for item in "\n".join(lines).split(";") if item.strip()]
    if not statements or statements[0] != "BEGIN" or statements[-1] != "COMMIT":
        raise RuntimeError("ROLE_GRANTS_UNAVAILABLE")
    return statements[1:-1]


def provision_roles(owner_url: str, urls: dict[str, str], grant_file: Path) -> None:
    """Create missing roles, apply reviewed grants and authenticate every role.

    Existing passwords are never changed here. A mismatch stops startup and
    requires a separate, explicit rotation procedure.
    """
    if os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"):
        raise RuntimeError("ROLE_PROVISION_DENIED")
    statements = _grant_statements(grant_file)
    if set(urls) != {
        "agentic_company_api", "agentic_company_model_worker", "agentic_company_executor", "agentic_company_git_worker",
        "agentic_company_qa_worker", "agentic_company_snapshot_worker", "agentic_company_dispatcher",
        "agentic_company_task_coordinator", "agentic_company_task_delivery", "agentic_company_interactions",
        "agentic_company_planner_worker", "agentic_company_advisory_worker", "agentic_company_patch_model_worker",
    }:
        raise RuntimeError("ROLE_PROVISION_DENIED")
    owner_target = urlsplit(owner_url)
    owner_password = unquote(owner_target.password or "")
    if not owner_password or owner_target.path != "/agentic_company":
        raise RuntimeError("ROLE_PROVISION_DENIED")
    role_passwords = set()
    for role, url in urls.items():
        target = urlsplit(url)
        password = unquote(target.password or "")
        if (target.scheme != owner_target.scheme or target.hostname != owner_target.hostname or
                target.port != owner_target.port or target.path != owner_target.path or
                target.query or target.fragment or unquote(target.username or "") != role or
                not password or password == owner_password or password in role_passwords):
            raise RuntimeError("ROLE_PROVISION_DENIED")
        role_passwords.add(password)
    with psycopg.connect(_psycopg_url(owner_url), autocommit=True, connect_timeout=5) as owner:
        with owner.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            if cursor.fetchone()[0] != "agentic_company":
                raise RuntimeError("ROLE_PROVISION_DENIED")
        with owner.transaction():
            for role, url in urls.items():
                with owner.cursor() as cursor:
                    cursor.execute("SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, "
                                   "rolbypassrls, rolinherit, oid FROM pg_roles WHERE rolname = %s", (role,))
                    found = cursor.fetchone()
                    if found:
                        cursor.execute("SELECT COUNT(*) FROM pg_auth_members WHERE member = %s", (found[6],))
                        if any(found[:5]) or found[5] or cursor.fetchone()[0]:
                            raise RuntimeError("ROLE_PROVISION_DENIED")
                    else:
                        password = unquote(urlsplit(url).password or "")
                        if not password:
                            raise RuntimeError("ROLE_PROVISION_DENIED")
                        # Utility DDL cannot bind PASSWORD directly. Keep the
                        # plaintext in a transaction-local parameter, not SQL
                        # statement text that may be logged on an error.
                        cursor.execute("SELECT set_config('agentic_company.role_password', %s, true)", (password,))
                        cursor.execute(sql.SQL("""
                            DO $agentic_company$
                            BEGIN
                              EXECUTE format('CREATE ROLE %I LOGIN NOINHERIT NOSUPERUSER '
                                || 'NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
                                {}, current_setting('agentic_company.role_password'));
                            END
                            $agentic_company$
                        """).format(sql.Literal(role)))
                        cursor.execute("SELECT set_config('agentic_company.role_password', '', true)")
        for role, url in urls.items():
            with psycopg.connect(_psycopg_url(url), connect_timeout=5) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_user")
                    if cursor.fetchone()[0] != role:
                        raise RuntimeError("ROLE_PROVISION_DENIED")
        with owner.transaction():
            with owner.cursor() as cursor:
                for statement in statements:
                    cursor.execute(statement)
        for role, url in urls.items():
            with psycopg.connect(_psycopg_url(url), connect_timeout=5) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_user")
                    if cursor.fetchone()[0] != role:
                        raise RuntimeError("ROLE_PROVISION_DENIED")
                    check_process_role_privileges(cursor, role)


def main() -> int:
    try:
        root = Path(os.environ["AGENTIC_COMPANY_ROLE_URL_ROOT"])
        urls = validated_role_urls(root, private_directory=False)
        provision_roles(database_url(), urls, Path("/app/db_role_grants.sql"))
        print("Database role provisioning: PASS")
        return 0
    except Exception:
        # Drivers may include DSNs in errors; never print those exceptions.
        print("Database role provisioning failed; inspect private role files and grants.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
