"""Add explicit model capability attestations and agent task presets."""

from alembic import op
import sqlalchemy as sa


revision = "agent_model_presets"
down_revision = "native_run_continuations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "model_profiles",
        sa.Column("tool_calling_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.add_column(
        "model_profiles",
        sa.Column("structured_output_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "agent_model_presets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=False),
        sa.Column("preset_key", sa.String(length=24), nullable=False),
        sa.Column("model_profile_id", sa.String(length=36), nullable=False),
        sa.Column("required_capabilities_json", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "preset_key IN ('economy','balanced','vision','tool_use','structured_output')",
            name="ck_agent_model_preset_key",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "agent_id"],
            ["organization_agents.workspace_id", "organization_agents.id"],
            name="fk_agent_model_preset_agent_scope",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "model_profile_id"],
            ["model_profiles.workspace_id", "model_profiles.id"],
            name="fk_agent_model_preset_profile_scope",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "agent_id", "preset_key", name="uq_agent_model_preset_key"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_agent_model_preset_scope_id"),
    )
    op.create_index(
        "ix_agent_model_presets_agent_enabled",
        "agent_model_presets",
        ["workspace_id", "agent_id", "enabled"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.exec_driver_sql("SELECT 1 FROM agent_model_presets LIMIT 1").first():
        raise RuntimeError("Cannot downgrade while reviewed agent model presets exist")
    if bind.exec_driver_sql(
        "SELECT 1 FROM model_profiles WHERE tool_calling_enabled IS NOT TRUE "
        "OR structured_output_enabled IS TRUE LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while non-default model capability attestations exist")
    op.drop_index("ix_agent_model_presets_agent_enabled", table_name="agent_model_presets")
    op.drop_table("agent_model_presets")
    op.drop_column("model_profiles", "structured_output_enabled")
    op.drop_column("model_profiles", "tool_calling_enabled")
