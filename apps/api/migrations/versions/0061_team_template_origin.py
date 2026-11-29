"""Record the applied team template without inferring a legacy team's origin."""

from alembic import op
import sqlalchemy as sa

revision = "team_template_origin"
down_revision = "model_plan_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("organization_teams", sa.Column("template_application_json", sa.Text(), nullable=True))


def downgrade():
    connection = op.get_bind()
    if connection.exec_driver_sql(
        "SELECT 1 FROM organization_teams WHERE template_application_json IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while team template provenance exists")
    with op.batch_alter_table("organization_teams") as batch:
        batch.drop_column("template_application_json")
