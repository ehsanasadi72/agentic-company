"""Preserve detached signature identity without changing legacy archive pins."""
from alembic import op
import sqlalchemy as sa

revision = "0137_signed_skill_packages"
down_revision = "0136_skill_package_format"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("registry_skill_packages", sa.Column("signer_key_id", sa.String(64), nullable=True))
    op.add_column("registry_skill_packages", sa.Column("detached_signature", sa.String(88), nullable=True))


def downgrade():
    bind = op.get_bind()
    count = bind.execute(sa.text(
        "SELECT COUNT(*) FROM registry_skill_packages WHERE signer_key_id IS NOT NULL OR detached_signature IS NOT NULL"
    )).scalar_one()
    if count:
        raise RuntimeError("Cannot downgrade while signed quarantine provenance exists")
    op.drop_column("registry_skill_packages", "detached_signature")
    op.drop_column("registry_skill_packages", "signer_key_id")
