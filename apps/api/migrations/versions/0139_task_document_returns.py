"""Add an append-only, exact reviewed-document delegation return variant."""
from alembic import op
import sqlalchemy as sa

revision = "0139_task_document_returns"
down_revision = "0138_routine_outputs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mission_task_document_returns",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("parent_task_id", sa.String(36), nullable=False),
        sa.Column("child_task_id", sa.String(36), nullable=False),
        sa.Column("collaboration_id", sa.String(36), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("output_id", sa.String(36), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("receipt_json", sa.Text(), nullable=False),
        sa.Column("receipt_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "collaboration_id", "generation",
                            name="uq_task_doc_return_generation"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_task_doc_return_request"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "mission_id", "parent_task_id", "child_task_id", "collaboration_id"],
            ["mission_task_interactions.workspace_id", "mission_task_interactions.mission_id",
             "mission_task_interactions.task_id", "mission_task_interactions.child_task_id",
             "mission_task_interactions.collaboration_id"], name="fk_task_doc_return_interaction"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "output_id", "review_version"],
            ["mission_document_reviews.workspace_id", "mission_document_reviews.output_id",
             "mission_document_reviews.review_version"], name="fk_task_doc_return_review"),
        sa.CheckConstraint("generation >= 1 AND review_version >= 1",
                           name="ck_task_doc_return_versions"),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM mission_task_document_returns LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard reviewed document return history")
    op.drop_table("mission_task_document_returns")
