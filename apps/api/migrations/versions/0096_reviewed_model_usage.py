"""Record operator-reviewed usage separately from the model outcome."""
from alembic import op
import sqlalchemy as sa

revision = "reviewed_model_usage"
down_revision = "agent_knowledge_policy"
branch_labels = None
depends_on = None

TABLE = "model_unknown_closures"
CHARGE_CONSTRAINT = "ck_unknown_close_charge"
FULL_CHARGE = ("(charged_microcredits IS NULL AND charged_microusd > 0) OR "
               "(charged_microcredits IS NOT NULL AND charged_microcredits > 0 AND charged_microusd = 0)")
REVIEWED_CHARGE = ("((charged_microcredits IS NULL AND charged_microusd >= 0) OR "
                   "(charged_microcredits >= 0 AND charged_microusd = 0)) AND "
                   "(receipt_json IS NOT NULL OR charged_microusd > 0 OR COALESCE(charged_microcredits, 0) > 0)")


def upgrade():
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_constraint(CHARGE_CONSTRAINT, type_="check")
        batch.add_column(sa.Column("receipt_json", sa.Text(), nullable=True))
        batch.create_check_constraint(CHARGE_CONSTRAINT, REVIEWED_CHARGE)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM model_unknown_closures WHERE receipt_json IS NOT NULL LIMIT 1")):
        raise RuntimeError("Reviewed usage receipts exist. Restore a matching backup before downgrading.")
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_constraint(CHARGE_CONSTRAINT, type_="check")
        batch.drop_column("receipt_json")
        batch.create_check_constraint(CHARGE_CONSTRAINT, FULL_CHARGE)
