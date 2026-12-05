"""API-only Skill package quarantine and exact native import provenance."""
from alembic import op
import sqlalchemy as sa

revision = "0126_registry_skill_packages"
down_revision = "0125_workbench_jobs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "registry_skill_packages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("archive_sha256", sa.String(64), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("archive", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_registry_package_scope"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_registry_package_request"),
        sa.UniqueConstraint("workspace_id", "archive_sha256", name="uq_registry_package_archive"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_registry_package_workspace"),
        sa.CheckConstraint("size_bytes > 0 AND size_bytes <= 4194304", name="ck_registry_package_size"),
    )
    op.create_index("ix_registry_skill_packages_workspace_id", "registry_skill_packages", ["workspace_id"])
    op.create_table(
        "registry_skill_imports",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("package_id", sa.String(36), primary_key=True),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("reviewer", sa.String(64), nullable=False),
        sa.Column("authority", sa.String(24), nullable=False),
        sa.Column("archive_sha256", sa.String(64), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("revision_id", sa.String(36), nullable=False),
        sa.Column("revision_version", sa.Integer(), nullable=False),
        sa.Column("native_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_registry_skill_import_request"),
        sa.UniqueConstraint("workspace_id", "slug", "revision_id", name="uq_registry_skill_import_revision"),
        sa.ForeignKeyConstraint(["workspace_id", "package_id"],
                                ["registry_skill_packages.workspace_id", "registry_skill_packages.id"],
                                name="fk_registry_skill_import_package"),
        sa.ForeignKeyConstraint(["workspace_id", "slug", "revision_id"],
                                ["skill_revisions.workspace_id", "skill_revisions.slug", "skill_revisions.id"],
                                name="fk_registry_skill_import_revision"),
        sa.CheckConstraint("revision_version >= 1", name="ck_registry_skill_import_version"),
    )


def downgrade():
    for table in ("registry_skill_imports", "registry_skill_packages"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard quarantined Skill provenance")
    op.drop_table("registry_skill_imports")
    op.drop_index("ix_registry_skill_packages_workspace_id", table_name="registry_skill_packages")
    op.drop_table("registry_skill_packages")
