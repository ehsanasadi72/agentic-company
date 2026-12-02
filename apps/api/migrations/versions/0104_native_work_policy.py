"""Pin opt-in native read work envelopes without rewriting legacy Runs."""
from alembic import op
import sqlalchemy as sa

revision = "native_work_policy"
down_revision = "browser_session_inventory"
branch_labels = None
depends_on = None


def _drop_sqlite_model_run_outcomes_view() -> str | None:
    """Preserve the SQLite view while Alembic rebuilds model_runs."""
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        return None
    view_sql = bind.execute(sa.text(
        "SELECT sql FROM sqlite_master "
        "WHERE type = 'view' AND name = :name"
    ), {"name": "mission_plan_model_outcomes"}).scalar_one_or_none()
    if view_sql:
        op.execute("DROP VIEW mission_plan_model_outcomes")
    return view_sql


def _restore_sqlite_model_run_outcomes_view(view_sql: str | None) -> None:
    if view_sql:
        op.execute(view_sql)


def upgrade() -> None:
    view_sql = _drop_sqlite_model_run_outcomes_view()
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("native_policy_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("native_policy_sha256", sa.String(64), nullable=True))
        batch.create_check_constraint(
            "ck_model_run_native_policy_pair",
            "(native_policy_json IS NULL) = (native_policy_sha256 IS NULL)",
        )
    _restore_sqlite_model_run_outcomes_view(view_sql)


def downgrade() -> None:
    runs = sa.table("model_runs", sa.column("native_policy_json", sa.Text()))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(runs).where(
            runs.c.native_policy_json.is_not(None))):
        raise RuntimeError("Cannot discard recorded native work policies")
    view_sql = _drop_sqlite_model_run_outcomes_view()
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("ck_model_run_native_policy_pair", type_="check")
        batch.drop_column("native_policy_sha256")
        batch.drop_column("native_policy_json")
    _restore_sqlite_model_run_outcomes_view(view_sql)
