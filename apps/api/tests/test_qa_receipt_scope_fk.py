"""QA receipt scope stays bound to the same job and human review."""
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.task_qa_flow import TaskQAJobRow, TaskQAReviewRow, job_summary, review_task_qa
from agentic_company.task_qa_registry import TaskQAReceiptRow, TaskQARecipeRow
from migration_test_helpers import schema_signature, verify_team_template_boundary_schema
from test_task_qa_flow import EXPECTED, queue_and_claim, sign_and_submit
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = "dispatch_delivery_scope_fk"
HEAD = "qa_receipt_scope_fk"
CONSTRAINTS = {"fk_task_qa_job_receipt_scope", "fk_task_qa_review_job_receipt_scope"}
MODELS = (TaskQAJobRow, TaskQAReceiptRow, TaskQAReviewRow)
CASES = ("workspace_id", "mission_id", "task_id", "execution_id", "review_receipt", "review_pending_job")


@pytest.fixture
def qa_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    with Session(engine, expire_on_commit=False) as session:
        scope = {field: str(uuid4()) for field in ("workspace_id", "mission_id", "task_id", "execution_id")}
        exact = TaskQAReceiptRow(run_id="exact", **scope, signer_key_id="fixture-key",
                                 receipt_sha256="a" * 64, receipt_json="{}",
                                 result_state="functional_qa_ready_for_independent_review", functional_tests="passed")
        alternate = TaskQAReceiptRow(run_id="alternate", **scope, signer_key_id="fixture-key",
                                     receipt_sha256="b" * 64, receipt_json="{}",
                                     result_state="functional_qa_ready_for_independent_review", functional_tests="passed")
        session.add_all([exact, alternate])
        session.flush()
        common = dict(worktree_id=str(uuid4()), owner_agent_id=str(uuid4()), owner_profile_version=1,
                      plan_sha256="a" * 64, source_sha256="b" * 64, static_qa_evidence_sha256="c" * 64,
                      test_revision_sha256="d" * 64, recipe_sha256="e" * 64, snapshot_sha256="f" * 64,
                      sandbox_image_id="sha256:" + "a" * 64)
        job = TaskQAJobRow(job_id=str(uuid4()), **scope, **common, receipt_run_id=exact.run_id,
                           state="review_accepted", functional_tests="passed")
        pending = TaskQAJobRow(job_id=str(uuid4()), **{**scope, "task_id": str(uuid4())}, **common)
        session.add_all([job, pending])
        session.flush()
        session.add(TaskQAReviewRow(job_id=job.job_id, receipt_run_id=exact.run_id, reviewer_subject="fixture-reviewer",
                                   verdict="accepted", note="Synthetic private marker"))
        session.commit()
        return {"job": job.job_id, "pending": pending.job_id, "receipt": exact.run_id,
                "alternate": alternate.run_id}


def mutation(case, ids):
    if case == "review_receipt":
        return text("UPDATE task_qa_reviews SET receipt_run_id=:value WHERE job_id=:row"), {
            "value": ids["alternate"], "row": ids["job"]}
    if case == "review_pending_job":
        return text("UPDATE task_qa_reviews SET job_id=:value WHERE job_id=:row"), {
            "value": ids["pending"], "row": ids["job"]}
    assert case in {"workspace_id", "mission_id", "task_id", "execution_id"}
    return text(f"UPDATE task_qa_trusted_receipts SET {case}=:value WHERE run_id=:row"), {
        "value": str(uuid4()), "row": ids["receipt"]}


def snapshot(engine):
    result = {}
    with engine.connect() as connection:
        for model in MODELS:
            result[model.__tablename__] = connection.execute(select(model.__table__)
                .order_by(*model.__table__.primary_key.columns)).all()
    return result


@pytest.mark.parametrize('case', CASES)
def test_qa_receipt_scope_preflight_refuses_invalid_rows_before_any_ddl(qa_database, case):
    db = qa_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='QA receipt scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'private marker' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_qa_receipt_scope_constraints_preserve_evidence_and_refuse_mismatched_targets(qa_database):
    db = qa_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    with db.engine.connect() as connection:
        if connection.dialect.name == 'sqlite':
            connection.exec_driver_sql('PRAGMA foreign_keys=ON'); connection.commit()
        with connection.begin():
            for case in CASES:
                with pytest.raises(IntegrityError) as error:
                    with connection.begin_nested():
                        connection.execute(*mutation(case, ids))
                if connection.dialect.name == 'postgresql':
                    assert error.value.orig.sqlstate == '23503'
            with pytest.raises(IntegrityError):
                with connection.begin_nested():
                    connection.execute(text("DELETE FROM task_qa_trusted_receipts WHERE run_id=:id"), {"id": ids["receipt"]})
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 2 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_qa_receipt_scope_empty_roundtrip_and_populated_downgrade_guard(qa_database):
    db = qa_database
    schema = schema_signature(db.engine)
    command.upgrade(db.config, HEAD)
    command.downgrade(db.config, PARENT)
    assert schema_signature(db.engine) == schema
    command.upgrade(db.config, HEAD)
    seed(db.engine)
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='application data exists'):
        command.downgrade(db.config, 'base')
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == HEAD


def test_verified_qa_lifecycle_works_with_receipt_scope_constraints(qa_database):
    # Execute today's QA lifecycle on the compatible schema. The separate
    # migration tests above exercise the historical boundary itself.
    command.upgrade(qa_database.config, "head")
    with qa_database.engine.connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
        with Session(connection) as session, session.begin():
            fields = ("task_id", "execution_id", "test_revision_sha256", "recipe_sha256",
                      "snapshot_sha256", "sandbox_image_id")
            session.add(TaskQARecipeRow(**{field: EXPECTED[field] for field in fields}))
            session.flush()
            job, lease = queue_and_claim(session)
            assert job.receipt_run_id is None
            sign_and_submit(session, job, lease)
            review = review_task_qa(
                session, job_id=job.job_id, expected_version=job.version,
                authenticated_reviewer_subject="human:qa-reviewer", owner_agent_id=job.owner_agent_id,
                verdict="accepted", note="Checks reviewed and accepted",
            )
            assert review.receipt_run_id == job.receipt_run_id
            assert not job_summary(job)["task_done"] and not job_summary(job)["release_ready"]
