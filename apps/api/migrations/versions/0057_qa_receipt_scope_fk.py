"""Bind functional QA jobs and reviews to their recorded receipt scope."""
from alembic import op
import sqlalchemy as sa

revision = "qa_receipt_scope_fk"
down_revision = "dispatch_delivery_scope_fk"
branch_labels = None
depends_on = None

RECEIPT = "task_qa_trusted_receipts"
JOB = "task_qa_jobs"
REVIEW = "task_qa_reviews"
RECEIPT_SCOPE = ["workspace_id", "mission_id", "task_id", "execution_id"]

UNIQUES = (
    (RECEIPT, "uq_task_qa_receipt_scope", RECEIPT_SCOPE + ["run_id"]),
    (JOB, "uq_task_qa_job_receipt_scope", ["receipt_run_id", "job_id"]),
)

FOREIGN_KEYS = (
    (JOB, "fk_task_qa_job_receipt_scope", RECEIPT,
     RECEIPT_SCOPE + ["receipt_run_id"], RECEIPT_SCOPE + ["run_id"]),
    (REVIEW, "fk_task_qa_review_job_receipt_scope", JOB,
     ["receipt_run_id", "job_id"], ["receipt_run_id", "job_id"]),
)


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, remote in FOREIGN_KEYS:
        child_key, parent_key = local[-1], remote[-1]
        mismatches = "".join(
            f" OR parent.{target} IS NULL OR child.{column} <> parent.{target}"
            for column, target in zip(local[:-1], remote[:-1])
        )
        query = (f"SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent "
                 f"ON child.{child_key} = parent.{parent_key} WHERE child.{child_key} IS NOT NULL "
                 f"AND (parent.{parent_key} IS NULL{mismatches}) LIMIT 1")
        if connection.execute(sa.text(query)).first():
            raise RuntimeError("QA receipt scope audit failed; repair data before adding constraints")
    postgresql = connection.dialect.name == "postgresql"
    for table in dict.fromkeys(link[0] for link in (*UNIQUES, *FOREIGN_KEYS)):
        with op.batch_alter_table(table) as batch:
            for target, name, columns in UNIQUES:
                if table == target:
                    batch.create_unique_constraint(name, columns)
            for target, name, parent, local, remote in FOREIGN_KEYS:
                if table == target:
                    batch.create_foreign_key(name, parent, local, remote,
                                             **({"postgresql_not_valid": True} if postgresql else {}))
    if postgresql:
        for table, name, *_ in FOREIGN_KEYS:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.execute(
                sa.text(f"SELECT 1 FROM {quote(table)} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade QA receipt scope while application data exists")
    for table, name, *_ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="foreignkey")
    for table, name, _ in reversed(UNIQUES):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="unique")
