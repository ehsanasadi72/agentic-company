"""Pin the resolved prompt Skill revisions for admitted chat and plan Runs."""
from alembic import op
import sqlalchemy as sa

revision = "model_prompt_skills"
down_revision = "reviewed_model_usage"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_runs", sa.Column("prompt_skill_pins_json", sa.Text()))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM model_runs WHERE prompt_skill_pins_json IS NOT NULL LIMIT 1")):
        raise RuntimeError("Pinned Skill runs exist. Restore a matching backup before downgrading.")
    op.drop_column("model_runs", "prompt_skill_pins_json")
