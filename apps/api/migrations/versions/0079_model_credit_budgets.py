"""Track Codex credits alongside existing dollar balances and reservations."""
from alembic import op
import sqlalchemy as sa

revision = "model_credit_budgets"
down_revision = "bounded_model_loop"
branch_labels = None
depends_on = None

BUDGETS = ("model_budgets", "project_model_budgets")
AMOUNTS = {
    "model_runs": ("budget_microcredits",),
    "model_budget_reservations": ("reserved_microcredits", "actual_microcredits"),
    "model_price_revisions": ("input_microcredits_per_million", "output_microcredits_per_million"),
    "model_unknown_closures": ("charged_microcredits",),
}
USD_CLOSURE = "charged_microusd > 0"
CLOSURE = "(charged_microcredits IS NULL AND charged_microusd > 0) OR " \
          "(charged_microcredits IS NOT NULL AND charged_microcredits > 0 AND charged_microusd = 0)"
CLAIM_SIGNATURE = "public.agentic_company_claim_advisory_model(text,text,text,text,text,integer,integer)"
ADVISORY_CHANGES = (
    ("    cost bigint;", "    cost bigint;\n    uses_credits boolean;"),
    ("""    SELECT GREATEST(1, CEIL(input_bound * p.input_microusd_per_million::numeric / 1000000)
                    + CEIL(output_bound * p.output_microusd_per_million::numeric / 1000000)) INTO cost""",
     """    SELECT GREATEST(1, CEIL(input_bound * COALESCE(p.input_microcredits_per_million, p.input_microusd_per_million)::numeric / 1000000)
                    + CEIL(output_bound * COALESCE(p.output_microcredits_per_million, p.output_microusd_per_million)::numeric / 1000000)),
           p.input_microcredits_per_million IS NOT NULL INTO cost, uses_credits"""),
    ("      AND input_bound = c.context_tokens AND input_bound BETWEEN 1 AND 10000000",
     """      AND n.version = m.connection_version
      AND p.revision >= COALESCE(m.minimum_price_revision, 1)
      AND c.revision >= COALESCE(m.minimum_capacity_revision, 1)
      AND input_bound = c.context_tokens AND input_bound BETWEEN 1 AND 10000000"""),
    ("""    UPDATE public.model_budgets SET reserved_microusd = reserved_microusd + cost, version = version + 1
     WHERE workspace_id = bridge.workspace_id AND limit_microusd BETWEEN 0 AND 1000000000000
       AND spent_microusd >= 0 AND reserved_microusd >= 0
       AND spent_microusd::numeric + reserved_microusd::numeric + cost <= limit_microusd;""",
     """    UPDATE public.model_budgets SET
       reserved_microusd = reserved_microusd + CASE WHEN uses_credits THEN 0 ELSE cost END,
       reserved_microcredits = reserved_microcredits + CASE WHEN uses_credits THEN cost ELSE 0 END,
       version = version + 1
     WHERE workspace_id = bridge.workspace_id AND CASE WHEN uses_credits THEN
       limit_microcredits BETWEEN 0 AND 1000000000000 AND spent_microcredits >= 0 AND reserved_microcredits >= 0
       AND spent_microcredits::numeric + reserved_microcredits::numeric + cost <= limit_microcredits
     ELSE
       limit_microusd BETWEEN 0 AND 1000000000000 AND spent_microusd >= 0 AND reserved_microusd >= 0
       AND spent_microusd::numeric + reserved_microusd::numeric + cost <= limit_microusd
     END;"""),
    ("agent_id, budget_microusd,\n        config_snapshot_json",
     "agent_id, budget_microusd, budget_microcredits,\n        config_snapshot_json"),
    ("bridge.id, bridge.agent_id, cost, snapshot,",
     "bridge.id, bridge.agent_id, CASE WHEN uses_credits THEN 0 ELSE cost END,\n        CASE WHEN uses_credits THEN cost ELSE NULL END, snapshot,"),
    ("""    INSERT INTO public.model_budget_reservations(id, workspace_id, run_id, reserved_microusd, state)
    VALUES(new_run_id, bridge.workspace_id, new_run_id, cost, 'reserved');""",
     """    INSERT INTO public.model_budget_reservations(id, workspace_id, run_id, reserved_microusd, reserved_microcredits, state)
    VALUES(new_run_id, bridge.workspace_id, new_run_id, CASE WHEN uses_credits THEN 0 ELSE cost END,
        CASE WHEN uses_credits THEN cost ELSE NULL END, 'reserved');"""),
)


def change_closure_constraint(condition):
    with op.batch_alter_table("model_unknown_closures") as batch:
        batch.drop_constraint("ck_unknown_close_charge", type_="check")
        batch.create_check_constraint("ck_unknown_close_charge", condition)


def change_advisory_claim(*, add_credits):
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    # Preserve the already-installed function's owner and restricted ACL. Each
    # edited fragment must match the immutable earlier revision exactly.
    sql = bind.exec_driver_sql(f"SELECT pg_get_functiondef('{CLAIM_SIGNATURE}'::regprocedure)").scalar_one()
    for legacy, with_credits in ADVISORY_CHANGES:
        before, after = (legacy, with_credits) if add_credits else (with_credits, legacy)
        if sql.count(before) != 1:
            raise RuntimeError("Unexpected advisory claim function definition")
        sql = sql.replace(before, after, 1)
    bind.exec_driver_sql(sql)


def upgrade():
    for table in BUDGETS:
        op.add_column(table, sa.Column("limit_microcredits", sa.BigInteger()))
        for field in ("reserved_microcredits", "spent_microcredits"):
            op.add_column(table, sa.Column(field, sa.BigInteger(), nullable=False, server_default="0"))
    for table, fields in AMOUNTS.items():
        for field in fields:
            op.add_column(table, sa.Column(field, sa.BigInteger()))
    change_closure_constraint(CLOSURE)
    change_advisory_claim(add_credits=True)


def downgrade():
    for table, fields in {**AMOUNTS, **{name: ("limit_microcredits",) for name in BUDGETS}}.items():
        if op.get_bind().exec_driver_sql(f"SELECT 1 FROM {table} WHERE {fields[0]} IS NOT NULL LIMIT 1").first():
            raise RuntimeError("Cannot downgrade while Codex credit policies or records exist")
    change_closure_constraint(USD_CLOSURE)
    change_advisory_claim(add_credits=False)
    for table, fields in AMOUNTS.items():
        for field in fields:
            op.drop_column(table, field)
    for table in BUDGETS:
        for field in ("limit_microcredits", "reserved_microcredits", "spent_microcredits"):
            op.drop_column(table, field)
