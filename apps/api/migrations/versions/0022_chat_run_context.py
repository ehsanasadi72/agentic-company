"""Pin a private transcript hash on a prepared model run."""
from alembic import op
import sqlalchemy as sa

revision = "chat_run_context"
down_revision = "knowledge_sources"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("context_sha256", sa.String(64), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_runs WHERE context_sha256 IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while chat run context hashes exist")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_column("context_sha256")
