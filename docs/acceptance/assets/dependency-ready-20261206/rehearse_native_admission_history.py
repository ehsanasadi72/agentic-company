"""Rehearse the populated native Task admission history downgrade guard on one disposable database."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import psycopg

from agentic_company.checkpoint_schema import provision
from agentic_company.db_role_config import DB_ROLE_FILES
from agentic_company.db_role_provision import provision_roles
from ci_postgres_roles import ROOT, command, database, postgres_image


with database() as (owner, port), tempfile.TemporaryDirectory() as home:
    environment = {"PATH": os.environ["PATH"], "HOME": home, "LANG": "C.UTF-8",
                   "PYTHONPATH": f"{ROOT}/apps/api:{ROOT}/scripts:{ROOT}/apps/api/tests",
                   "AGENTIC_COMPANY_DB_BOOTSTRAP": "false"}
    config = [sys.executable, "-m", "alembic", "-c", str(ROOT / "apps/api/alembic.ini")]
    migration_environment = {**environment, "DATABASE_URL": owner}
    command(*config, "upgrade", "head", environment=migration_environment, timeout=180)
    provision(owner)
    urls = {role: f"postgresql+psycopg://{role}:{secrets.token_urlsafe(32)}@127.0.0.1:{port}/agentic_company"
            for role in DB_ROLE_FILES.values()}
    provision_roles(owner, urls, ROOT / "scripts/db_role_grants.sql")
    environment.update({
        "AGENTIC_COMPANY_TEST_DB_" + name.removesuffix("_url").upper() + "_URL": urls[role]
        for name, role in DB_ROLE_FILES.items()
    })
    base = Path(sys.argv[1])
    junit = base.with_suffix(".xml")
    subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={junit}",
                    "apps/api/tests/test_task_native_execution.py::test_native_task_admission_pins_attempt_and_fences_worker[False]"],
                   cwd=ROOT, env=environment, timeout=150, check=True)

    table, checks = "mission_task_native_admissions", []
    privileges = ("SELECT", "INSERT", "UPDATE", "DELETE")
    for role, connection in urls.items():
        with psycopg.connect(connection.replace("postgresql+psycopg://", "postgresql://", 1)) as db:
            assert db.execute("SELECT current_user").fetchone()[0] == role
            permitted = [verb for verb in privileges
                         if db.execute("SELECT has_table_privilege(current_user, %s, %s)", (table, verb)).fetchone()[0]]
            expected = {"agentic_company_api": ["SELECT", "INSERT"], "agentic_company_model_worker": ["SELECT"]}
            assert permitted == expected.get(role, [])
            function = "public.agentic_company_task_native_current(text,text)"
            can_execute = db.execute("SELECT has_function_privilege(current_user, %s, 'EXECUTE')",
                                     (function,)).fetchone()[0]
            assert can_execute == (role == "agentic_company_model_worker")
            checks.append({"id": "native-admission-privileges/" + role, "status": "PASS",
                           "granted": permitted, "can_check_current_admission": can_execute})

    with psycopg.connect(owner.replace("postgresql+psycopg://", "postgresql://", 1), autocommit=True) as db:
        history = "SELECT task_attempt, quote_sha256 FROM mission_task_native_admissions ORDER BY task_attempt"
        original = db.execute(history).fetchall()
        assert [row[0] for row in original] == [1]
        attempted = subprocess.run([*config, "downgrade", "0139_task_document_returns"], cwd=ROOT,
                                   env=migration_environment, timeout=45, capture_output=True, text=True)
        assert attempted.returncode != 0 and "Refusing to discard native Task admission history" in attempted.stderr
        version = db.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        retained = db.execute(history).fetchall()
        assert version == "0140_task_native_admissions"
        assert retained == original
        checks.append({"id": "populated-native-admission-downgrade-refusal", "status": "PASS",
                       "installed_revision_after": version, "expected_downgrade_exit": "nonzero",
                       "before": [{"attempt": row[0], "quote_sha256": row[1]} for row in original],
                       "after": [{"attempt": row[0], "quote_sha256": row[1]} for row in retained]})

    result = {"source_commit": command("git", "rev-parse", "HEAD"), "tree": command("git", "rev-parse", "HEAD^{tree}"),
              "image": postgres_image(), "schema_revision": "0140_task_native_admissions", "checks": checks,
              "junit_sha256": sha256(junit.read_bytes()).hexdigest(), "fixture_selected": 1,
              "fixture_passed": 1, "failed": 0, "skipped": 0}
    base.write_text(json.dumps(result, indent=2) + "\n")
