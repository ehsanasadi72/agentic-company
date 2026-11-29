"""Bind Task dispatch, delivery and active Skill pointers to scoped records."""
from alembic import op
import sqlalchemy as sa

revision = "dispatch_delivery_scope_fk"
down_revision = "collaboration_scope_fk"
branch_labels = None
depends_on = None

SKILL = "skill_revisions"
CONSULTATION = "mission_task_consultations"
PATCH = "mission_patch_drafts"
DISPATCH = "mission_task_dispatches"
DELIVERY = "mission_task_deliveries"
TASK_SCOPE = ["workspace_id", "mission_id", "task_id"]
TARGET_SCOPE = ["workspace_id", "mission_id", "worktree_id"]

UNIQUES = (
    (SKILL, "uq_skill_revision_scope", ["workspace_id", "slug", "id"]),
    (CONSULTATION, "uq_consultation_task_scope", TASK_SCOPE + ["id"]),
    (PATCH, "uq_patch_target_scope", TARGET_SCOPE + ["id"]),
)

FOREIGN_KEYS = (
    (SKILL, "fk_skill_revision_workspace", "workspaces", ["workspace_id"], ["id"]),
    ("active_skills", "fk_active_skill_workspace", "workspaces", ["workspace_id"], ["id"]),
    ("active_skills", "fk_active_skill_revision_scope", SKILL,
     ["workspace_id", "slug", "revision_id"], ["workspace_id", "slug", "id"]),
    (DISPATCH, "fk_dispatch_task_scope", "mission_tasks", TASK_SCOPE, ["workspace_id", "mission_id", "id"]),
    (DISPATCH, "fk_dispatch_consultation_scope", CONSULTATION, TASK_SCOPE + ["consultation_id"], TASK_SCOPE + ["id"]),
    (DELIVERY, "fk_delivery_task_scope", "mission_tasks", TASK_SCOPE, ["workspace_id", "mission_id", "id"]),
    (DELIVERY, "fk_delivery_worktree_scope", "git_worktrees", ["workspace_id", "worktree_id"], ["workspace_id", "id"]),
    (DELIVERY, "fk_delivery_patch_scope", PATCH, TARGET_SCOPE + ["patch_id"], TARGET_SCOPE + ["id"]),
    (DELIVERY, "fk_delivery_execution_scope", "mission_executions",
     TARGET_SCOPE + ["execution_id"], TARGET_SCOPE + ["id"]),
)


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, remote in FOREIGN_KEYS:
        child_key, parent_key = local[-1], remote[-1]
        mismatches = "".join(
            f" OR parent.{target} IS NULL OR child.{column} <> parent.{target}"
            for column, target in zip(local[:-1], remote[:-1])
        )
        query = (f"SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent "
                 f"ON child.{child_key} = parent.{parent_key} WHERE child.{child_key} IS NOT NULL "
                 f"AND (parent.{parent_key} IS NULL{mismatches}) LIMIT 1")
        if connection.execute(sa.text(query)).first():
            raise RuntimeError("Dispatch, delivery and Skill scope audit failed; repair data before adding constraints")
    postgresql = connection.dialect.name == "postgresql"
    for table in dict.fromkeys(link[0] for link in (*UNIQUES, *FOREIGN_KEYS)):
        with op.batch_alter_table(table) as batch:
            for target, name, columns in UNIQUES:
                if table == target:
                    batch.create_unique_constraint(name, columns)
            for target, name, parent, local, remote in FOREIGN_KEYS:
                if table == target:
                    batch.create_foreign_key(name, parent, local, remote,
                                             **({"postgresql_not_valid": True} if postgresql else {}))
    if postgresql:
        for table, name, *_ in FOREIGN_KEYS:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.execute(
                sa.text(f"SELECT 1 FROM {quote(table)} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade Dispatch, delivery and Skill scope while application data exists")
    for table, name, *_ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="foreignkey")
    for table, name, _ in reversed(UNIQUES):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="unique")
