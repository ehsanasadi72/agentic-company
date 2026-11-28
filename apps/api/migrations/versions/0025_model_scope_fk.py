"""Enforce workspace and provider scope across model configuration and runs."""
from alembic import op
import sqlalchemy as sa

revision = "model_scope_fk"
down_revision = "conversation_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid = connection.execute(sa.text("""
        SELECT 1 FROM model_profiles AS p
        LEFT JOIN model_connections AS c ON p.connection_id = c.id
        WHERE c.id IS NULL OR p.workspace_id <> c.workspace_id LIMIT 1
    """)).first() or connection.execute(sa.text("""
        SELECT 1 FROM agent_model_bindings AS b
        LEFT JOIN organization_agents AS a ON b.agent_id = a.id
        LEFT JOIN model_profiles AS p ON b.model_id = p.id
        WHERE a.id IS NULL OR b.workspace_id <> a.workspace_id
           OR (b.model_id IS NOT NULL AND (p.id IS NULL OR b.workspace_id <> p.workspace_id))
        LIMIT 1
    """)).first() or connection.execute(sa.text("""
        SELECT 1 FROM model_price_revisions AS r
        LEFT JOIN model_connections AS c ON r.connection_id = c.id
        LEFT JOIN model_profiles AS p ON r.model_profile_id = p.id
        WHERE c.id IS NULL OR p.id IS NULL OR r.workspace_id <> c.workspace_id
           OR r.workspace_id <> p.workspace_id OR r.connection_id <> p.connection_id
        LIMIT 1
    """)).first() or connection.execute(sa.text("""
        SELECT 1 FROM model_runs AS r
        LEFT JOIN organization_agents AS a ON r.agent_id = a.id
        LEFT JOIN model_price_revisions AS p ON r.price_revision_id = p.id
        WHERE a.id IS NULL OR r.workspace_id <> a.workspace_id
           OR (r.price_revision_id IS NOT NULL AND (p.id IS NULL OR r.workspace_id <> p.workspace_id))
        LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("Model scope audit failed; repair data before adding FKs")
    with op.batch_alter_table("model_connections") as batch:
        batch.create_unique_constraint("uq_model_connection_scope_id", ["workspace_id", "id"])
    with op.batch_alter_table("organization_agents") as batch:
        batch.create_unique_constraint("uq_agent_scope_id", ["workspace_id", "id"])
    with op.batch_alter_table("model_profiles") as batch:
        batch.create_unique_constraint("uq_model_profile_scope_id", ["workspace_id", "id"])
        batch.create_unique_constraint("uq_model_profile_connection_scope_id", ["workspace_id", "connection_id", "id"])
        batch.create_foreign_key("fk_model_profile_connection_scope", "model_connections",
                                 ["workspace_id", "connection_id"], ["workspace_id", "id"])
    with op.batch_alter_table("model_price_revisions") as batch:
        batch.create_unique_constraint("uq_model_price_scope_id", ["workspace_id", "id"])
        batch.create_foreign_key("fk_model_price_connection_scope", "model_connections",
                                 ["workspace_id", "connection_id"], ["workspace_id", "id"])
        batch.create_foreign_key("fk_model_price_profile_scope", "model_profiles",
                                 ["workspace_id", "connection_id", "model_profile_id"],
                                 ["workspace_id", "connection_id", "id"])
    with op.batch_alter_table("agent_model_bindings") as batch:
        batch.create_foreign_key("fk_model_binding_agent_scope", "organization_agents",
                                 ["workspace_id", "agent_id"], ["workspace_id", "id"])
        batch.create_foreign_key("fk_model_binding_profile_scope", "model_profiles",
                                 ["workspace_id", "model_id"], ["workspace_id", "id"])
    with op.batch_alter_table("model_runs") as batch:
        batch.create_foreign_key("fk_model_run_agent_scope", "organization_agents",
                                 ["workspace_id", "agent_id"], ["workspace_id", "id"])
        batch.create_foreign_key("fk_model_run_price_scope", "model_price_revisions",
                                 ["workspace_id", "price_revision_id"], ["workspace_id", "id"])


def downgrade():
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("fk_model_run_price_scope", type_="foreignkey")
        batch.drop_constraint("fk_model_run_agent_scope", type_="foreignkey")
    with op.batch_alter_table("agent_model_bindings") as batch:
        batch.drop_constraint("fk_model_binding_profile_scope", type_="foreignkey")
        batch.drop_constraint("fk_model_binding_agent_scope", type_="foreignkey")
    with op.batch_alter_table("model_price_revisions") as batch:
        batch.drop_constraint("fk_model_price_profile_scope", type_="foreignkey")
        batch.drop_constraint("fk_model_price_connection_scope", type_="foreignkey")
        batch.drop_constraint("uq_model_price_scope_id", type_="unique")
    with op.batch_alter_table("model_profiles") as batch:
        batch.drop_constraint("fk_model_profile_connection_scope", type_="foreignkey")
        batch.drop_constraint("uq_model_profile_connection_scope_id", type_="unique")
        batch.drop_constraint("uq_model_profile_scope_id", type_="unique")
    with op.batch_alter_table("organization_agents") as batch:
        batch.drop_constraint("uq_agent_scope_id", type_="unique")
    with op.batch_alter_table("model_connections") as batch:
        batch.drop_constraint("uq_model_connection_scope_id", type_="unique")
