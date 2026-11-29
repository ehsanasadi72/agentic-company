"""Record whether a selected-reference reply met the bounded citation contract."""
from alembic import op
import sqlalchemy as sa

revision = "grounded_response"
down_revision = "run_pinned_references"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("conversation_turns") as batch:
        batch.add_column(sa.Column("grounding_state", sa.String(24), nullable=True))
        batch.add_column(sa.Column("response_evidence_json", sa.Text(), nullable=True))
        batch.create_check_constraint("ck_turn_grounding_pair",
            "(grounding_state IS NULL AND response_evidence_json IS NULL) OR "
            "(grounding_state IN ('cited','no_answer','unverified') AND response_evidence_json IS NOT NULL)")


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM conversation_turns WHERE grounding_state IS NOT NULL "
                                  "OR response_evidence_json IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while conversation turns retain grounding evidence")
    with op.batch_alter_table("conversation_turns") as batch:
        batch.drop_constraint("ck_turn_grounding_pair", type_="check")
        batch.drop_column("response_evidence_json")
        batch.drop_column("grounding_state")
