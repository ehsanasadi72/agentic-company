"""Scope patch targets and bind static QA to an exact execution target."""
from alembic import op
import sqlalchemy as sa

revision = "patch_qa_scope_fk"
down_revision = "mission_lifecycle_scope_fk"
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ("mission_patch_drafts", "fk_patch_draft_mission_scope", "missions",
     ["workspace_id", "mission_id"], ["workspace_id", "id"]),
    ("mission_patch_drafts", "fk_patch_draft_worktree_scope", "git_worktrees",
     ["workspace_id", "worktree_id"], ["workspace_id", "id"]),
    ("qa_static_audits", "fk_static_qa_execution_target_scope", "mission_executions",
     ["workspace_id", "mission_id", "worktree_id", "execution_id"],
     ["workspace_id", "mission_id", "worktree_id", "id"]),
)
TARGET_SCOPE = ["workspace_id", "mission_id", "worktree_id", "id"]


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, remote in FOREIGN_KEYS:
        mismatches = " OR ".join(f"child.{a} <> parent.{b}" for a, b in zip(local[:-1], remote[:-1]))
        query = (f"SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent "
                 f"ON child.{local[-1]} = parent.id WHERE parent.id IS NULL OR {mismatches} LIMIT 1")
        if connection.execute(sa.text(query)).first():
            raise RuntimeError("Patch and QA scope audit failed; repair data before adding constraints")
    with op.batch_alter_table("mission_executions") as batch:
        batch.create_unique_constraint("uq_execution_target_scope", TARGET_SCOPE)
    postgresql = connection.dialect.name == "postgresql"
    for table, name, parent, local, remote in FOREIGN_KEYS:
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(name, parent, local, remote,
                                     **({"postgresql_not_valid": True} if postgresql else {}))
        if postgresql:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.execute(
                sa.text(f"SELECT 1 FROM {quote(table)} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade Patch and QA scope while application data exists")
    for table, name, _, _, _ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="foreignkey")
    with op.batch_alter_table("mission_executions") as batch:
        batch.drop_constraint("uq_execution_target_scope", type_="unique")
