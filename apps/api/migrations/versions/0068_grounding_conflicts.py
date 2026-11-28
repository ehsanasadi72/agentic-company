"""Persist a provider-reported disagreement with its pinned references."""

from alembic import op

revision = "grounding_conflicts"
down_revision = "manual_task_relationships"
branch_labels = None
depends_on = None


def _replace_pair_constraint(states):
    with op.batch_alter_table("conversation_turns") as batch:
        batch.drop_constraint("ck_turn_grounding_pair", type_="check")
        batch.create_check_constraint(
            "ck_turn_grounding_pair",
            "(grounding_state IS NULL AND response_evidence_json IS NULL) OR "
            f"(grounding_state IN ({states}) AND response_evidence_json IS NOT NULL)",
        )


def upgrade():
    _replace_pair_constraint("'cited','conflicting_sources','no_answer','unverified'")


def downgrade():
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM conversation_turns WHERE grounding_state = 'conflicting_sources' LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while source disagreement evidence exists")
    _replace_pair_constraint("'cited','no_answer','unverified'")
