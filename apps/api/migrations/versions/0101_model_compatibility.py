"""Version model compatibility with the existing profile."""
from alembic import op
import sqlalchemy as sa

revision = "model_compatibility"
down_revision = "mcp_server_catalog"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_profiles", sa.Column("image_input_enabled", sa.Boolean(),
                                               nullable=False, server_default=sa.false()))
    op.add_column("model_profiles", sa.Column("response_model_id", sa.String(200)))


def downgrade():
    if op.get_bind().scalar(sa.text(
        "SELECT 1 FROM model_profiles WHERE image_input_enabled OR response_model_id IS NOT NULL LIMIT 1"
    )):
        raise RuntimeError("Model compatibility settings exist. Restore a matching backup to downgrade.")
    op.drop_column("model_profiles", "response_model_id")
    op.drop_column("model_profiles", "image_input_enabled")
