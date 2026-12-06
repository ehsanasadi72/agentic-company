"""Bind explicitly reviewed native Task work to one immutable attempt and Run."""
from alembic import op
import sqlalchemy as sa

revision = "0140_task_native_admissions"
down_revision = "0139_task_document_returns"
branch_labels = None
depends_on = None

# Only this scoped boolean is available to the model worker. It cannot read
# Mission contract bodies, general Task content, or delegation documents.
CURRENT_SQL = """
CREATE FUNCTION public.agentic_company_task_native_current(wid text, rid text)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public
AS $function$
BEGIN
    PERFORM 1
      FROM public.mission_task_native_admissions b
      JOIN public.workspaces w ON w.id = b.workspace_id
      JOIN public.missions m ON m.workspace_id = b.workspace_id AND m.id = b.mission_id
      JOIN public.mission_approvals a ON a.workspace_id = b.workspace_id AND a.mission_id = b.mission_id
      JOIN public.mission_tasks t ON t.workspace_id = b.workspace_id AND t.mission_id = b.mission_id
                                AND t.id = b.task_id
      JOIN public.mission_contract_revisions c ON c.workspace_id = b.workspace_id
           AND c.mission_id = b.mission_id AND c.revision = b.contract_revision
     WHERE b.workspace_id = wid AND b.run_id = rid
       AND w.archived_at IS NULL
       AND m.state IN ('approved','review_ready','reviewed')
       AND a.plan_sha256 = b.plan_sha256
       AND encode(sha256(convert_to(m.proposal_json, 'UTF8')), 'hex') = b.plan_sha256
       AND encode(sha256(convert_to(m.objective, 'UTF8')), 'hex') = b.objective_sha256
       AND c.state = 'approved' AND c.source_plan_sha256 = b.plan_sha256
       AND c.contract_sha256 = b.contract_sha256
       AND encode(sha256(convert_to(c.contract_json, 'UTF8')), 'hex') = b.contract_sha256
       AND c.original_request = m.objective
       AND encode(sha256(convert_to(c.coverage_json, 'UTF8')), 'hex') = b.coverage_sha256
       AND NOT EXISTS (SELECT 1 FROM public.mission_contract_revisions c2
           WHERE c2.workspace_id = b.workspace_id AND c2.mission_id = b.mission_id
             AND c2.state = 'approved' AND c2.revision > c.revision)
       AND t.state = 'active' AND t.version = b.task_version AND t.attempts = b.task_attempt
       AND t.owner_agent_id = b.agent_id AND (t.owner_principal_id IS NULL OR t.owner_principal_id = b.actor)
       AND t.plan_sha256 = b.plan_sha256 AND t.contract_revision = b.contract_revision
       AND t.contract_sha256 = b.contract_sha256
       AND EXISTS (SELECT 1 FROM public.mission_task_events e
           WHERE e.workspace_id = b.workspace_id AND e.mission_id = b.mission_id AND e.task_id = b.task_id
             AND e.event_kind IN ('started','advisory_dispatched') AND e.to_state = 'active'
             AND e.version <= b.task_version)
       AND encode(sha256(convert_to(
              encode(sha256(convert_to(t.task_key, 'UTF8')), 'hex') ||
              encode(sha256(convert_to(t.title, 'UTF8')), 'hex') ||
              encode(sha256(convert_to(t.expected_result, 'UTF8')), 'hex') ||
              encode(sha256(convert_to(t.required_capabilities_json, 'UTF8')), 'hex'), 'UTF8')), 'hex')
           = b.task_content_sha256
       AND NOT EXISTS (SELECT 1 FROM public.project_mission_links p
           WHERE p.workspace_id = b.workspace_id AND p.mission_id = b.mission_id)
       AND NOT EXISTS (SELECT 1 FROM public.project_task_links p
           WHERE p.workspace_id = b.workspace_id AND (p.task_id = b.task_id OR p.task_id = b.parent_task_id))
       AND NOT EXISTS (SELECT 1 FROM public.mission_task_dependencies d
           WHERE d.workspace_id = b.workspace_id AND d.mission_id = b.mission_id AND d.task_id = b.task_id)
       AND NOT EXISTS (SELECT 1 FROM public.mission_task_consultations l
           WHERE l.workspace_id = b.workspace_id AND l.mission_id = b.mission_id AND l.task_id = b.task_id)
       AND NOT EXISTS (SELECT 1 FROM public.mission_task_dispatches d
           WHERE d.workspace_id = b.workspace_id AND d.mission_id = b.mission_id AND d.task_id = b.task_id)
       AND NOT EXISTS (SELECT 1 FROM public.mission_task_deliveries d
           WHERE d.workspace_id = b.workspace_id AND d.mission_id = b.mission_id AND d.task_id = b.task_id)
       AND NOT EXISTS (SELECT 1 FROM public.mission_task_interactions l
           WHERE l.workspace_id = b.workspace_id AND l.mission_id = b.mission_id AND l.task_id = b.task_id)
       AND (
          (b.parent_task_id IS NULL AND NOT EXISTS (SELECT 1 FROM public.mission_task_interactions l
             WHERE l.workspace_id = b.workspace_id AND l.mission_id = b.mission_id AND l.child_task_id = b.task_id))
          OR
          (b.parent_task_id IS NOT NULL AND EXISTS (
             SELECT 1 FROM public.mission_task_interactions l
               JOIN public.collaboration_requests r ON r.workspace_id = l.workspace_id
                  AND r.mission_id = l.mission_id AND r.id = l.collaboration_id
               JOIN public.mission_tasks p ON p.workspace_id = l.workspace_id
                  AND p.mission_id = l.mission_id AND p.id = l.task_id
              WHERE l.workspace_id = b.workspace_id AND l.mission_id = b.mission_id
                AND l.collaboration_id = b.collaboration_id AND l.child_task_id = b.task_id
                AND l.task_id = b.parent_task_id AND l.state = 'child_created'
                AND l.expected_owner_agent_id = b.parent_agent_id
                AND r.kind = 'delegate' AND r.state = 'accepted' AND r.hops = 1
                AND r.from_agent_id = b.parent_agent_id AND r.to_agent_id = b.agent_id
                AND p.state = 'active' AND p.version = b.parent_task_version AND p.attempts = b.parent_attempt
                AND p.owner_agent_id = b.parent_agent_id
                AND (p.owner_principal_id IS NULL OR p.owner_principal_id = b.actor)
                AND p.plan_sha256 = b.plan_sha256 AND p.contract_revision = b.contract_revision
                AND p.contract_sha256 = b.contract_sha256
                AND EXISTS (SELECT 1 FROM public.organization_agents g WHERE g.workspace_id = b.workspace_id
                     AND g.id = b.parent_agent_id AND g.enabled)
                AND EXISTS (SELECT 1 FROM public.organization_relations rel WHERE rel.workspace_id = b.workspace_id
                     AND rel.source_id = b.parent_agent_id AND rel.target_id = b.agent_id AND rel.kind = 'delegates_to')
                AND NOT EXISTS (SELECT 1 FROM public.mission_task_interactions other
                     WHERE other.workspace_id = b.workspace_id AND other.mission_id = b.mission_id
                       AND (other.child_task_id = b.parent_task_id OR
                            (other.child_task_id = b.task_id AND other.collaboration_id <> b.collaboration_id)))
           ))
       )
       FOR SHARE OF t, m, a, c;
    RETURN FOUND;
END;
$function$;
"""


def upgrade():
    op.create_table("mission_task_native_admissions",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("task_version", sa.Integer(), nullable=False),
        sa.Column("task_attempt", sa.Integer(), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("security_mode", sa.String(8), nullable=False),
        sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("plan_sha256", sa.String(64), nullable=False),
        sa.Column("contract_revision", sa.Integer(), nullable=False),
        sa.Column("contract_sha256", sa.String(64), nullable=False),
        sa.Column("coverage_sha256", sa.String(64), nullable=False),
        sa.Column("objective_sha256", sa.String(64), nullable=False),
        sa.Column("task_content_sha256", sa.String(64), nullable=False),
        sa.Column("parent_task_id", sa.String(36)),
        sa.Column("parent_task_version", sa.Integer()),
        sa.Column("parent_attempt", sa.Integer()),
        sa.Column("parent_agent_id", sa.String(36)),
        sa.Column("collaboration_id", sa.String(36)),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("quote_sha256", sa.String(64), nullable=False),
        sa.Column("prompt_sha256", sa.String(64), nullable=False),
        sa.Column("model_config_sha256", sa.String(64), nullable=False),
        sa.Column("skill_pins_sha256", sa.String(64), nullable=False),
        sa.Column("price_revision_id", sa.String(36), nullable=False),
        sa.Column("capacity_revision_id", sa.String(36), nullable=False),
        sa.Column("input_token_bound", sa.Integer(), nullable=False),
        sa.Column("output_token_bound", sa.Integer(), nullable=False),
        sa.Column("reserved_amount", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "task_id", "task_attempt", name="uq_native_task_attempt"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_native_task_request"),
        sa.UniqueConstraint("workspace_id", "turn_id", name="uq_native_task_turn"),
        sa.UniqueConstraint("workspace_id", "conversation_id", name="uq_native_task_conversation"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
            ["mission_tasks.workspace_id", "mission_tasks.mission_id", "mission_tasks.id"], name="fk_native_task_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "contract_revision"],
            ["mission_contract_revisions.workspace_id", "mission_contract_revisions.mission_id",
             "mission_contract_revisions.revision"], name="fk_native_task_contract"),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
            name="fk_native_task_run"),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"],
            name="fk_native_task_turn"),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id"], ["conversations.workspace_id", "conversations.id"],
            name="fk_native_task_conversation"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "parent_task_id", "task_id", "collaboration_id"],
            ["mission_task_interactions.workspace_id", "mission_task_interactions.mission_id",
             "mission_task_interactions.task_id", "mission_task_interactions.child_task_id",
             "mission_task_interactions.collaboration_id"], name="fk_native_task_delegation"),
        sa.CheckConstraint("task_version >= 1 AND task_attempt >= 1 AND task_attempt <= 3 AND contract_revision >= 1",
            name="ck_native_task_generations"),
        sa.CheckConstraint("reserved_amount > 0 AND currency IN ('USD','codex_credit')",
            name="ck_native_task_reservation"),
        sa.CheckConstraint("security_mode IN ('local','oidc')", name="ck_native_task_security_mode"),
        sa.CheckConstraint(
            "(parent_task_id IS NULL AND parent_task_version IS NULL AND parent_attempt IS NULL "
            "AND parent_agent_id IS NULL AND collaboration_id IS NULL) OR "
            "(parent_task_id IS NOT NULL AND parent_task_version IS NOT NULL AND parent_task_version >= 1 "
            "AND parent_attempt IS NOT NULL AND parent_attempt >= 1 "
            "AND parent_agent_id IS NOT NULL AND collaboration_id IS NOT NULL)", name="ck_native_task_parent_pin"))
    op.create_index("ix_mission_task_native_admissions_workspace_id", "mission_task_native_admissions", ["workspace_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute(CURRENT_SQL)
        op.execute("REVOKE ALL ON FUNCTION public.agentic_company_task_native_current(text,text) FROM PUBLIC")


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM mission_task_native_admissions LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard native Task admission history")
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP FUNCTION public.agentic_company_task_native_current(text,text)")
    op.drop_index("ix_mission_task_native_admissions_workspace_id", table_name="mission_task_native_admissions")
    op.drop_table("mission_task_native_admissions")
