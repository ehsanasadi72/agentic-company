"""Register workspace Sites, environment identities and Project links."""

from alembic import op
import sqlalchemy as sa

revision = "site_registry"
down_revision = "advisory_model_bridge"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "workspace_sites",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_site_workspace"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_site_scope_id"),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_site_scope_slug"),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_site_status"),
    )
    op.create_table(
        "site_environments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("origin", sa.String(253), nullable=False),
        sa.Column("platform_version", sa.String(32), nullable=False),
        sa.Column("commerce_version", sa.String(32), nullable=False),
        sa.Column("theme_version", sa.String(32), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "site_id"], ["workspace_sites.workspace_id", "workspace_sites.id"],
                                name="fk_environment_site_scope"),
        sa.UniqueConstraint("workspace_id", "site_id", "slug", name="uq_site_environment_slug"),
        sa.UniqueConstraint("workspace_id", "origin", name="uq_site_environment_origin"),
        sa.CheckConstraint("kind IN ('staging','production')", name="ck_site_environment_kind"),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_site_environment_status"),
    )
    op.create_table(
        "project_site_links",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("site_id", sa.String(36), primary_key=True),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_project_site_project_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "site_id"], ["workspace_sites.workspace_id", "workspace_sites.id"],
                                name="fk_project_site_site_scope"),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM workspace_sites LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while site records exist")
    op.drop_table("project_site_links")
    op.drop_table("site_environments")
    op.drop_table("workspace_sites")
