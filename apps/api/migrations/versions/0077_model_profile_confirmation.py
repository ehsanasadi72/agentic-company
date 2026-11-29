"""Require fresh rate and capacity attestations after connection confirmation."""
from alembic import op
import sqlalchemy as sa

revision = "model_profile_confirmation"
down_revision = "task_qa_artifacts"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_profiles", sa.Column("minimum_price_revision", sa.Integer()))
    op.add_column("model_profiles", sa.Column("minimum_capacity_revision", sa.Integer()))


def downgrade():
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM model_profiles WHERE minimum_price_revision IS NOT NULL "
        "OR minimum_capacity_revision IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while re-confirmed model profiles exist")
    op.drop_column("model_profiles", "minimum_capacity_revision")
    op.drop_column("model_profiles", "minimum_price_revision")
