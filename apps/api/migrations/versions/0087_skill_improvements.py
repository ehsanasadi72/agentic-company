"""Persist version-bound Skill improvements and independent comparisons."""
from alembic import op
import sqlalchemy as sa

revision = "skill_improvements"
down_revision = "assistant_image_inputs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "skill_improvements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("requested_by", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("source_event_id", sa.String(36), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("project_id", sa.String(36)),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("base_revision_id", sa.String(36), nullable=False),
        sa.Column("base_generation", sa.Integer(), nullable=False),
        sa.Column("proposal_turn_id", sa.String(36), nullable=False, unique=True),
        sa.Column("baseline_turn_id", sa.String(36), unique=True),
        sa.Column("candidate_turn_id", sa.String(36), unique=True),
        sa.Column("candidate_sha256", sa.String(64)),
        sa.Column("applied_revision_id", sa.String(36)),
        sa.Column("activation_sha256", sa.String(64)),
        sa.Column("applied_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "requested_by", "request_key", name="uq_skill_improvement_request"),
        sa.UniqueConstraint("workspace_id", "requested_by", "source_event_id", "base_generation",
                            "slug", name="uq_skill_improvement_target"),
        sa.ForeignKeyConstraint(["source_event_id"], ["mission_task_events.id"], name="fk_improvement_source_event"),
        sa.ForeignKeyConstraint(["workspace_id", "slug", "base_revision_id"],
                                ["skill_revisions.workspace_id", "skill_revisions.slug", "skill_revisions.id"],
                                name="fk_improvement_base_skill"),
        sa.ForeignKeyConstraint(["workspace_id", "slug", "applied_revision_id"],
                                ["skill_revisions.workspace_id", "skill_revisions.slug", "skill_revisions.id"],
                                name="fk_improvement_applied_skill"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_improvement_project"),
        *(sa.ForeignKeyConstraint(["workspace_id", turn], ["conversation_turns.workspace_id", "conversation_turns.id"],
                                  name=f"fk_improvement_{turn}")
          for turn in ("proposal_turn_id", "baseline_turn_id", "candidate_turn_id")),
    )
    op.create_index("ix_skill_improvement_owner", "skill_improvements",
                    ["workspace_id", "requested_by", "created_at", "id"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM skill_improvements LIMIT 1")):
        raise RuntimeError("Skill improvements exist. Restore a matching backup before downgrading.")
    op.drop_table("skill_improvements")
