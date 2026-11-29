"""Record upfront consent to approve and organize internal repair work."""
from alembic import op
import sqlalchemy as sa

revision = "repair_coordination_consent"
down_revision = "project_aliases"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assistant_repair_intents",
                  sa.Column("start_after_scope", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM assistant_repair_intents WHERE start_after_scope LIMIT 1")):
        raise RuntimeError("Repair coordination consents exist. Restore a matching backup before downgrading.")
    op.drop_column("assistant_repair_intents", "start_after_scope")
