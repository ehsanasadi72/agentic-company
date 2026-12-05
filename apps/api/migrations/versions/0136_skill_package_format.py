"""Preserve explicit Skill package format without changing legacy byte pins."""
from alembic import op
import sqlalchemy as sa

revision = "0136_skill_package_format"
down_revision = "0135_routine_run_admissions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("registry_skill_packages", sa.Column("package_format", sa.String(16), nullable=False, server_default="native"))


def downgrade():
    bind = op.get_bind()
    count = bind.execute(sa.text("SELECT COUNT(*) FROM registry_skill_packages WHERE package_format <> 'native'")).scalar_one()
    if count:
        raise RuntimeError("Cannot downgrade while non-native quarantine packages exist")
    op.drop_column("registry_skill_packages", "package_format")
