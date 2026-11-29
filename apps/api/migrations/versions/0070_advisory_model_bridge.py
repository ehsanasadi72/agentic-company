"""Allow the Model Worker to reserve only a scoped, active consultation."""

from alembic import op
import sqlalchemy as sa

revision = "advisory_model_bridge"
down_revision = "goal_observation_review"
branch_labels = None
depends_on = None

SIGNATURE = "public.agentic_company_claim_advisory_model(text,text,text,text,text,integer,integer)"


def upgrade():
    op.create_table(
        "advisory_model_handoffs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("collaboration_id", sa.String(36), nullable=False),
        sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("agent_version", sa.Integer(), nullable=False),
        sa.Column("payload_sha256", sa.String(64), nullable=False),
        sa.Column("messages_json", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_run_id", sa.String(36)),
        sa.Column("state", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("answer_json", sa.Text()),
        sa.Column("error_code", sa.String(64)),
        sa.ForeignKeyConstraint(["workspace_id", "collaboration_id"],
            ["collaboration_requests.workspace_id", "collaboration_requests.id"], name="fk_advisory_model_request_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "agent_id"], ["organization_agents.workspace_id", "organization_agents.id"],
                                name="fk_advisory_model_agent_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "model_run_id"], ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_advisory_model_run_scope"),
        sa.UniqueConstraint("model_run_id", name="uq_advisory_model_run"),
        sa.CheckConstraint("state IN ('queued','dispatching','completed','blocked','unknown','cancelled','invalid')",
                           name="ck_advisory_model_state"),
    )
    op.create_index("ix_advisory_model_pending", "advisory_model_handoffs", ["state", "expires_at"])
    if op.get_bind().dialect.name == "postgresql":
        op.get_bind().exec_driver_sql("""
CREATE FUNCTION public.agentic_company_claim_advisory_model(
    handoff_id text, new_run_id text, snapshot text, price_id text,
    capacity_id text, input_bound integer, output_bound integer
) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    bridge record;
    cost bigint;
BEGIN
    SELECT * INTO bridge FROM public.advisory_model_handoffs WHERE id = handoff_id FOR UPDATE;
    IF NOT FOUND OR bridge.state <> 'queued' OR bridge.model_run_id IS NOT NULL
        OR bridge.expires_at <= clock_timestamp() THEN RETURN 'ADVISORY_CLAIM_STALE'; END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.collaboration_runs r
        JOIN public.collaboration_requests q ON q.id = r.collaboration_id AND q.workspace_id = r.workspace_id
        JOIN public.workspaces w ON w.id = q.workspace_id
        WHERE q.id = bridge.collaboration_id AND q.workspace_id = bridge.workspace_id
          AND q.kind = 'consult' AND q.state = 'pending' AND q.to_agent_id = bridge.agent_id
          AND r.claim_token = bridge.id AND r.state = 'running' AND r.lease_until > clock_timestamp()
          AND w.archived_at IS NULL
    ) THEN RETURN 'ADVISORY_CLAIM_STALE'; END IF;
    SELECT GREATEST(1, CEIL(input_bound * p.input_microusd_per_million::numeric / 1000000)
                    + CEIL(output_bound * p.output_microusd_per_million::numeric / 1000000)) INTO cost
    FROM public.model_price_revisions p
    JOIN public.model_capacity_revisions c ON c.model_profile_id = p.model_profile_id
        AND c.workspace_id = p.workspace_id AND c.connection_id = p.connection_id
    JOIN public.agent_model_bindings b ON b.workspace_id = p.workspace_id AND b.model_id = p.model_profile_id
    JOIN public.organization_agents a ON a.workspace_id = b.workspace_id AND a.id = b.agent_id
    JOIN public.model_profiles m ON m.id = p.model_profile_id AND m.connection_id = p.connection_id
    JOIN public.model_connections n ON n.id = p.connection_id AND n.workspace_id = p.workspace_id
    WHERE p.id = price_id AND c.id = capacity_id AND p.workspace_id = bridge.workspace_id
      AND a.id = bridge.agent_id AND a.version = bridge.agent_version AND a.enabled AND m.enabled AND n.enabled
      AND p.revision = (SELECT MAX(x.revision) FROM public.model_price_revisions x
          WHERE x.workspace_id = p.workspace_id AND x.model_profile_id = p.model_profile_id)
      AND c.revision = (SELECT MAX(x.revision) FROM public.model_capacity_revisions x
          WHERE x.workspace_id = c.workspace_id AND x.model_profile_id = c.model_profile_id)
      AND input_bound = c.context_tokens AND input_bound BETWEEN 1 AND 10000000
      AND output_bound BETWEEN 1 AND LEAST(c.output_tokens, 256);
    IF NOT FOUND OR cost > 1000000000000 OR length(snapshot) > 8192 THEN RETURN 'MODEL_CONFIG_CHANGED'; END IF;
    UPDATE public.model_budgets SET reserved_microusd = reserved_microusd + cost, version = version + 1
     WHERE workspace_id = bridge.workspace_id AND limit_microusd BETWEEN 0 AND 1000000000000
       AND spent_microusd >= 0 AND reserved_microusd >= 0
       AND spent_microusd::numeric + reserved_microusd::numeric + cost <= limit_microusd;
    IF NOT FOUND THEN RETURN 'ADVISORY_BUDGET_UNAVAILABLE'; END IF;
    INSERT INTO public.model_runs(id, workspace_id, request_key, agent_id, budget_microusd,
        config_snapshot_json, context_sha256, price_revision_id, capacity_revision_id, input_token_bound,
        output_token_bound, state, version, created_at)
    VALUES(new_run_id, bridge.workspace_id, bridge.id, bridge.agent_id, cost, snapshot, bridge.payload_sha256,
        price_id, capacity_id, input_bound, output_bound, 'dispatching', 2, clock_timestamp());
    INSERT INTO public.model_budget_reservations(id, workspace_id, run_id, reserved_microusd, state)
    VALUES(new_run_id, bridge.workspace_id, new_run_id, cost, 'reserved');
    UPDATE public.advisory_model_handoffs SET state = 'dispatching', model_run_id = new_run_id,
           messages_json = NULL WHERE id = handoff_id;
    RETURN 'CLAIMED';
END;
$$
""")
        op.get_bind().exec_driver_sql(f"REVOKE ALL ON FUNCTION {SIGNATURE} FROM PUBLIC")


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM advisory_model_handoffs LIMIT 1").first():
        raise RuntimeError("Cannot downgrade while advisory model handoffs exist")
    if op.get_bind().dialect.name == "postgresql":
        op.get_bind().exec_driver_sql(f"DROP FUNCTION {SIGNATURE}")
    op.drop_index("ix_advisory_model_pending", table_name="advisory_model_handoffs")
    op.drop_table("advisory_model_handoffs")
