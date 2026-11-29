"""Add independent, scoped Goal observation reviews."""

from alembic import op
import sqlalchemy as sa

revision = "goal_observation_review"
down_revision = "grounding_conflicts"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("goal_observations") as batch:
        batch.create_unique_constraint("uq_goal_observation_scope_id", ["workspace_id", "goal_id", "id"])
    op.create_table(
        "goal_observation_review_events",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("observation_id", sa.String(36), primary_key=True),
        sa.Column("review_version", sa.Integer(), primary_key=True),
        sa.Column("goal_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("reviewer_id", sa.String(64), nullable=False),
        sa.Column("verdict", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("policy_version", sa.String(32), nullable=False),
        sa.Column("evidence_json", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id", "observation_id"],
            ["goal_observations.workspace_id", "goal_observations.goal_id", "goal_observations.id"],
            name="fk_goal_review_observation_scope"),
        sa.UniqueConstraint("workspace_id", "observation_id", "request_key", name="uq_goal_review_request"),
        sa.CheckConstraint("review_version > 0", name="ck_goal_review_version"),
        sa.CheckConstraint("(verdict = 'accepted' AND evidence_json IS NOT NULL) OR "
                           "(verdict = 'rejected' AND evidence_json IS NULL)", name="ck_goal_review_evidence"),
    )


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM goal_observation_review_events LIMIT 1").first():
        raise RuntimeError("Cannot downgrade while independent Goal review evidence exists")
    op.drop_table("goal_observation_review_events")
    with op.batch_alter_table("goal_observations") as batch:
        batch.drop_constraint("uq_goal_observation_scope_id", type_="unique")
