"""Associate optional Projects with scoped Missions and Tasks."""
from alembic import op
import sqlalchemy as sa

revision = "project_work_links"
down_revision = "workspace_projects"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("missions") as batch:
        batch.create_unique_constraint("uq_mission_workspace_identity", ["workspace_id", "id"])
    with op.batch_alter_table("mission_tasks") as batch:
        batch.create_unique_constraint("uq_task_workspace_identity", ["workspace_id", "id"])
    op.create_table(
        "project_mission_links",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("mission_id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"], name="fk_project_mission_project_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id"],
            ["missions.workspace_id", "missions.id"], name="fk_project_mission_mission_scope"),
    )
    op.create_table(
        "project_task_links",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("task_id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"], name="fk_project_task_project_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"],
            ["mission_tasks.workspace_id", "mission_tasks.id"], name="fk_project_task_task_scope"),
    )


def downgrade():
    connection = op.get_bind()
    for table in ("project_mission_links", "project_task_links"):
        if connection.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade while Project work links exist")
    op.drop_table("project_task_links")
    op.drop_table("project_mission_links")
    with op.batch_alter_table("mission_tasks") as batch:
        batch.drop_constraint("uq_task_workspace_identity", type_="unique")
    with op.batch_alter_table("missions") as batch:
        batch.drop_constraint("uq_mission_workspace_identity", type_="unique")
