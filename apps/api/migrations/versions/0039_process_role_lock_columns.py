"""Permit row locks without granting model workers configuration writes."""

import sqlalchemy as sa
from alembic import op

revision = "process_role_lock_columns"
down_revision = "model_run_state_events"
branch_labels = None
depends_on = None

LOCK_TABLES = ("organization_agents", "model_connections", "model_profiles", "agent_model_bindings")


def upgrade():
    for table in LOCK_TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("worker_lock", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    for table in reversed(LOCK_TABLES):
        with op.batch_alter_table(table) as batch:
            batch.drop_column("worker_lock")
