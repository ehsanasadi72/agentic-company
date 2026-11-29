"""Link a Mission planning attempt to a settled model turn."""
from alembic import op
import sqlalchemy as sa

revision = "mission_plan_model_runs"
down_revision = "model_credit_budgets"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mission_plan_model_runs",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("mission_id", sa.String(36), primary_key=True),
        sa.Column("attempt", sa.Integer(), primary_key=True),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False, unique=True),
        sa.Column("run_id", sa.String(36), nullable=False, unique=True),
        sa.UniqueConstraint("workspace_id", "mission_id", "request_key", name="uq_mission_plan_model_request"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id"], ["missions.workspace_id", "missions.id"],
                                name="fk_mission_plan_model_mission"),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"],
                                name="fk_mission_plan_model_turn"),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_mission_plan_model_run"),
    )
    op.execute("""
        CREATE VIEW mission_plan_model_outcomes AS
        SELECT link.workspace_id, link.mission_id, link.attempt,
            CASE
                WHEN run.id IS NULL THEN 'invalid'
                WHEN run.state IN ('queued', 'dispatching') THEN 'pending'
                WHEN run.state = 'unknown' AND COALESCE(receipt.state, '') <> 'settled' THEN 'unknown'
                WHEN turn.state = 'completed' AND turn.response_text IS NOT NULL
                    AND turn.blocked_reason = '' AND run.state = 'completed'
                    AND receipt.state = 'settled' THEN 'ready'
                ELSE 'unavailable'
            END AS outcome,
            CASE WHEN turn.state = 'completed' AND turn.blocked_reason = ''
                AND run.state = 'completed' AND receipt.state = 'settled'
                THEN turn.response_text END AS draft_text
        FROM mission_plan_model_runs AS link
        LEFT JOIN conversation_turns AS turn ON turn.workspace_id = link.workspace_id
            AND turn.id = link.turn_id AND turn.run_id = link.run_id
        LEFT JOIN model_runs AS run ON run.workspace_id = turn.workspace_id AND run.id = turn.run_id
        LEFT JOIN model_budget_reservations AS receipt ON receipt.workspace_id = run.workspace_id
            AND receipt.run_id = run.id
    """)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM mission_plan_model_runs LIMIT 1")):
        raise RuntimeError("Mission model attempts exist. Restore the matching backup before downgrading.")
    op.execute("DROP VIEW mission_plan_model_outcomes")
    op.drop_table("mission_plan_model_runs")
