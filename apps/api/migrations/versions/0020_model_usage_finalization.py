"""Pin declared token rates and persist measured model response usage."""
from alembic import op
import sqlalchemy as sa

revision = "model_usage_finalization"
down_revision = "conversation_run_link"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("price_revision_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("input_token_bound", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("output_token_bound", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("input_tokens_used", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("output_tokens_used", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_run_price_revision", "model_price_revisions", ["price_revision_id"], ["id"])
    with op.batch_alter_table("conversation_turns") as batch:
        batch.add_column(sa.Column("response_text", sa.Text(), nullable=True))


def downgrade():
    connection = op.get_bind()
    if (connection.execute(sa.text("SELECT 1 FROM model_runs WHERE price_revision_id IS NOT NULL OR input_tokens_used IS NOT NULL OR output_tokens_used IS NOT NULL LIMIT 1")).first() or
            connection.execute(sa.text("SELECT 1 FROM conversation_turns WHERE response_text IS NOT NULL LIMIT 1")).first()):
        raise RuntimeError("Cannot downgrade while priced model responses exist")
    with op.batch_alter_table("conversation_turns") as batch:
        batch.drop_column("response_text")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("fk_run_price_revision", type_="foreignkey")
        batch.drop_column("output_tokens_used")
        batch.drop_column("input_tokens_used")
        batch.drop_column("output_token_bound")
        batch.drop_column("input_token_bound")
        batch.drop_column("price_revision_id")
