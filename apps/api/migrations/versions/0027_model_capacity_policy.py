"""Pin operator-attested context limits to priced model Runs."""
from alembic import op
import sqlalchemy as sa

revision = "model_capacity_policy"
down_revision = "model_reservation_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "model_capacity_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("model_profile_id", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("context_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("source_kind", sa.String(32), nullable=False),
        sa.Column("confirmed_by_principal_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "model_profile_id", "revision", name="uq_model_capacity_revision"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_model_capacity_scope_id"),
        sa.ForeignKeyConstraint(["workspace_id", "connection_id", "model_profile_id"],
            ["model_profiles.workspace_id", "model_profiles.connection_id", "model_profiles.id"],
            name="fk_model_capacity_profile_scope"),
    )
    op.create_index("ix_model_capacity_revisions_workspace_id", "model_capacity_revisions", ["workspace_id"])
    op.create_index("ix_model_capacity_revisions_model_profile_id", "model_capacity_revisions", ["model_profile_id"])
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("capacity_revision_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_model_run_capacity_scope", "model_capacity_revisions",
                                 ["workspace_id", "capacity_revision_id"], ["workspace_id", "id"])


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM model_runs WHERE capacity_revision_id IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model Runs pin a capacity revision")
    if connection.execute(sa.text("SELECT 1 FROM model_capacity_revisions LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model capacity revisions exist")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("fk_model_run_capacity_scope", type_="foreignkey")
        batch.drop_column("capacity_revision_id")
    op.drop_index("ix_model_capacity_revisions_model_profile_id", table_name="model_capacity_revisions")
    op.drop_index("ix_model_capacity_revisions_workspace_id", table_name="model_capacity_revisions")
    op.drop_table("model_capacity_revisions")
