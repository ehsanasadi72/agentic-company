"""Bind budget reservations to the Run in the same Workspace."""
from alembic import op
import sqlalchemy as sa

revision = "model_reservation_scope_fk"
down_revision = "model_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid = connection.execute(sa.text("""
        SELECT 1 FROM model_budget_reservations AS reservation
        LEFT JOIN model_runs AS run ON reservation.run_id = run.id
        WHERE run.id IS NULL OR reservation.workspace_id <> run.workspace_id
        LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("Model reservation scope audit failed; repair data before adding FK")
    # prepare_model_run flushes the reservation before adding its Run. The FK
    # must be checked at transaction commit, once both records exist.
    with op.batch_alter_table("model_budget_reservations") as batch:
        batch.create_foreign_key("fk_model_reservation_run_scope", "model_runs",
                                 ["workspace_id", "run_id"], ["workspace_id", "id"],
                                 deferrable=True, initially="DEFERRED")


def downgrade():
    with op.batch_alter_table("model_budget_reservations") as batch:
        batch.drop_constraint("fk_model_reservation_run_scope", type_="foreignkey")
