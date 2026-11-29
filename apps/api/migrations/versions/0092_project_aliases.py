"""Add optional alternate Project names for Assistant clarification."""
from alembic import op
import sqlalchemy as sa

revision = "project_aliases"
down_revision = "assistant_repair_intents"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("projects", sa.Column("aliases", sa.JSON(), nullable=True))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM projects WHERE aliases IS NOT NULL LIMIT 1")):
        raise RuntimeError("Project aliases exist. Restore a matching backup before downgrading.")
    op.drop_column("projects", "aliases")
