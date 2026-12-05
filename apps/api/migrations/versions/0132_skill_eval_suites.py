"""Pin generalized Skill comparison suites without rewriting legacy records."""
from alembic import op
import sqlalchemy as sa

revision = "0132_skill_eval_suites"
down_revision = "0131_review_app_sessions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("skill_improvements", sa.Column("evaluation_suite_id", sa.String(64), nullable=True))
    op.add_column("skill_improvements", sa.Column("evaluation_suite_sha256", sa.String(64), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text(
            "SELECT 1 FROM skill_improvements WHERE evaluation_suite_id IS NOT NULL "
            "OR evaluation_suite_sha256 IS NOT NULL LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard pinned Skill evaluation identities")
    op.drop_column("skill_improvements", "evaluation_suite_sha256")
    op.drop_column("skill_improvements", "evaluation_suite_id")
