"""Preserve owner-consented native routine outputs and exact independent decisions."""
from alembic import op
import sqlalchemy as sa

revision = "0138_routine_outputs"
down_revision = "0137_signed_skill_packages"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("routine_output_candidates",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("occurrence_id", sa.String(36), primary_key=True),
        sa.Column("routine_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("response_sha256", sa.String(64), nullable=False),
        sa.Column("call_sha256", sa.String(64), nullable=False),
        sa.Column("candidate_sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("occurrence_id", name="uq_routine_output_occurrence"),
        sa.ForeignKeyConstraint(["occurrence_id"], ["routine_run_admissions.occurrence_id"]),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["routine_run_admissions.workspace_id", "routine_run_admissions.run_id"]),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["routine_run_admissions.workspace_id", "routine_run_admissions.turn_id"]),
        sa.ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"]),
        sa.CheckConstraint("size_bytes > 0 AND size_bytes <= 48000", name="ck_routine_output_size"))
    op.create_table("routine_output_decisions",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("occurrence_id", sa.String(36), primary_key=True),
        sa.Column("candidate_sha256", sa.String(64), nullable=False),
        sa.Column("reviewer", sa.String(64), nullable=False),
        sa.Column("authority", sa.String(24), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("decision_sha256", sa.String(64), nullable=False),
        sa.Column("artifact_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "occurrence_id"],
                                ["routine_output_candidates.workspace_id", "routine_output_candidates.occurrence_id"]),
        sa.ForeignKeyConstraint(["workspace_id", "artifact_id"], ["managed_artifacts.workspace_id", "managed_artifacts.id"]),
        sa.UniqueConstraint("workspace_id", "artifact_id", name="uq_routine_publication_artifact"),
        sa.CheckConstraint("decision IN ('accepted','rejected','withdrawn')", name="ck_routine_output_decision"),
        sa.CheckConstraint("(decision = 'withdrawn' AND authority = 'owner_withdrawal') OR (decision IN ('accepted','rejected') AND authority IN ('human_reviewer','local_confirmation'))", name="ck_routine_output_authority"),
        sa.CheckConstraint("(decision = 'accepted' AND artifact_id IS NOT NULL) OR "
                           "(decision IN ('rejected','withdrawn') AND artifact_id IS NULL)", name="ck_routine_output_publication"))


def downgrade():
    for table in ("routine_output_candidates", "routine_output_decisions"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard routine output consent or decision provenance")
    op.drop_table("routine_output_decisions")
    op.drop_table("routine_output_candidates")
