"""Bind new advisory handoffs to bounded current Task context packets."""
from alembic import op
import sqlalchemy as sa

revision = "0118_task_context_packets"
down_revision = "0117_provider_logout"
branch_labels = None
depends_on = None

CLAIM = "public.agentic_company_claim_advisory_model(text,text,text,text,text,integer,integer)"
DECLARATIONS = """    auth_mode text;
    task_context record;
    current_contract record;
    packet jsonb;
    dependency jsonb;"""
CHECK = """    -- Validate only the versioned server-produced metadata packet, under the
    -- existing Mission/Task locks. Do not expose private source bodies.
    SELECT c.id AS link_id, c.state AS link_state, c.context_packet_version AS packet_version,
           t.id AS task_id, t.mission_id, t.task_key, t.title, t.expected_result,
           t.attempts, t.state AS task_state, t.owner_agent_id, t.plan_sha256,
           t.contract_revision, t.contract_sha256, t.required_capabilities_json,
           q.from_agent_id, q.to_agent_id, q.purpose, q.expected_result AS expected_answer,
           m.objective, m.proposal_json, a.plan_sha256 AS approved_sha
      INTO task_context FROM public.mission_task_consultations c
      JOIN public.mission_tasks t ON t.workspace_id = c.workspace_id AND t.mission_id = c.mission_id
        AND t.id = c.task_id
      JOIN public.collaboration_requests q ON q.workspace_id = c.workspace_id
        AND q.mission_id = c.mission_id AND q.id = c.collaboration_id
      JOIN public.missions m ON m.workspace_id = c.workspace_id AND m.id = c.mission_id
      LEFT JOIN public.mission_approvals a ON a.workspace_id = c.workspace_id AND a.mission_id = c.mission_id
      WHERE c.workspace_id = bridge.workspace_id AND c.collaboration_id = bridge.collaboration_id;
    IF NOT FOUND OR task_context.packet_version IS NULL THEN
        IF bridge.task_context_json IS NOT NULL OR bridge.task_context_sha256 IS NOT NULL THEN
            RETURN 'TASK_CONTEXT_PACKET_CHANGED';
        END IF;
    ELSE
        IF task_context.packet_version <> 1 OR bridge.task_context_json IS NULL
           OR bridge.task_context_sha256 IS NULL OR octet_length(bridge.task_context_json) > 12000
           OR encode(sha256(convert_to(bridge.task_context_json, 'UTF8')), 'hex') <> bridge.task_context_sha256 THEN
            RETURN 'TASK_CONTEXT_PACKET_CHANGED';
        END IF;
        packet := bridge.task_context_json::jsonb;
        IF jsonb_typeof(packet) IS DISTINCT FROM 'object'
           OR packet->>'schema_version' IS DISTINCT FROM '1'
           OR task_context.task_state <> 'active' OR task_context.link_state <> 'waiting'
           OR task_context.owner_agent_id IS DISTINCT FROM task_context.from_agent_id
           OR task_context.to_agent_id IS DISTINCT FROM bridge.agent_id
           OR task_context.plan_sha256 IS NULL OR task_context.proposal_json IS NULL
           OR task_context.approved_sha IS DISTINCT FROM task_context.plan_sha256
           OR encode(sha256(convert_to(task_context.proposal_json, 'UTF8')), 'hex') IS DISTINCT FROM task_context.plan_sha256
           OR packet->>'workspace_id' IS DISTINCT FROM bridge.workspace_id
           OR packet->>'mission_id' IS DISTINCT FROM task_context.mission_id
           OR packet->>'task_id' IS DISTINCT FROM task_context.task_id
           OR packet->>'consultation_id' IS DISTINCT FROM task_context.link_id
           OR packet->>'collaboration_id' IS DISTINCT FROM bridge.collaboration_id
           OR packet->>'task_key' IS DISTINCT FROM task_context.task_key
           OR packet->>'task_title' IS DISTINCT FROM task_context.title
           OR packet->>'expected_result' IS DISTINCT FROM task_context.expected_result
           OR packet->>'task_attempt' IS DISTINCT FROM task_context.attempts::text
           OR packet->>'owner_agent_id' IS DISTINCT FROM task_context.owner_agent_id
           OR packet->>'specialist_agent_id' IS DISTINCT FROM bridge.agent_id
           OR packet->>'plan_sha256' IS DISTINCT FROM task_context.plan_sha256
           OR packet->>'contract_revision' IS DISTINCT FROM task_context.contract_revision::text
           OR packet->>'contract_sha256' IS DISTINCT FROM task_context.contract_sha256
           OR packet->>'objective_sha256' IS DISTINCT FROM encode(sha256(convert_to(task_context.objective, 'UTF8')), 'hex')
           OR packet->>'purpose_sha256' IS DISTINCT FROM encode(sha256(convert_to(task_context.purpose, 'UTF8')), 'hex')
           OR packet->>'expected_answer_sha256' IS DISTINCT FROM encode(sha256(convert_to(task_context.expected_answer, 'UTF8')), 'hex')
           OR packet->'required_capabilities' IS DISTINCT FROM task_context.required_capabilities_json::jsonb
           OR packet->'acceptance_criteria' IS DISTINCT FROM COALESCE(task_context.proposal_json::jsonb->'acceptance_criteria', '[]'::jsonb)
           OR packet->'project_ids' IS DISTINCT FROM to_jsonb(project_ids)
           OR jsonb_typeof(packet->'dependencies') IS DISTINCT FROM 'array' THEN
            RETURN 'TASK_CONTEXT_PACKET_CHANGED';
        END IF;
        SELECT revision, contract_sha256, source_plan_sha256 INTO current_contract
          FROM public.mission_contract_revisions
          WHERE workspace_id = bridge.workspace_id AND mission_id = task_context.mission_id
            AND state = 'approved' ORDER BY revision DESC LIMIT 1 FOR SHARE;
        IF FOUND THEN
            IF current_contract.revision IS DISTINCT FROM task_context.contract_revision
               OR current_contract.contract_sha256 IS DISTINCT FROM task_context.contract_sha256
               OR current_contract.source_plan_sha256 IS DISTINCT FROM task_context.plan_sha256 THEN
                RETURN 'TASK_CONTEXT_PACKET_CHANGED';
            END IF;
        ELSIF task_context.contract_revision IS NOT NULL OR task_context.contract_sha256 IS NOT NULL THEN
            RETURN 'TASK_CONTEXT_PACKET_CHANGED';
        END IF;
        IF jsonb_array_length(packet->'dependencies') > 12
           OR jsonb_array_length(packet->'dependencies') <> (
               SELECT count(*) FROM public.mission_task_dependencies
               WHERE workspace_id = bridge.workspace_id AND mission_id = task_context.mission_id
                 AND task_id = task_context.task_id)
           OR jsonb_array_length(packet->'dependencies') <> (
               SELECT count(DISTINCT value->>'task_id') FROM jsonb_array_elements(packet->'dependencies')) THEN
            RETURN 'TASK_CONTEXT_PACKET_CHANGED';
        END IF;
        FOR dependency IN SELECT value FROM jsonb_array_elements(packet->'dependencies') LOOP
            PERFORM 1 FROM public.mission_task_dependencies d
              JOIN public.mission_tasks p ON p.workspace_id = d.workspace_id AND p.mission_id = d.mission_id
                AND p.id = d.prerequisite_id
              JOIN public.collaboration_requests q ON q.workspace_id = p.workspace_id AND q.mission_id = p.mission_id
                AND q.id = p.evidence_ref_id
              JOIN public.collaboration_runs cr ON cr.workspace_id = q.workspace_id AND cr.collaboration_id = q.id
              JOIN public.mission_task_consultations l ON l.workspace_id = p.workspace_id
                AND l.mission_id = p.mission_id AND l.task_id = p.id AND l.collaboration_id = q.id
              WHERE d.workspace_id = bridge.workspace_id AND d.mission_id = task_context.mission_id
                AND d.task_id = task_context.task_id AND p.id = dependency->>'task_id'
                AND p.id <> task_context.task_id AND p.version::text = dependency->>'task_version'
                AND p.state = 'reviewed' AND p.review_level = 'advisory_only' AND p.evidence_kind = 'consultation'
                AND p.plan_sha256 = task_context.plan_sha256
                AND p.contract_revision IS NOT DISTINCT FROM task_context.contract_revision
                AND p.contract_sha256 IS NOT DISTINCT FROM task_context.contract_sha256
                AND p.evidence_sha256 = dependency->>'evidence_sha256'
                AND q.id = dependency->>'consultation_id' AND q.kind = 'consult' AND q.state = 'answered'
                AND q.from_agent_id = p.owner_agent_id AND cr.state = 'completed' AND l.state = 'delivered'
                AND encode(sha256(convert_to(q.response, 'UTF8')), 'hex') = dependency->>'response_sha256'
                AND encode(sha256(convert_to(cr.trace_json, 'UTF8')), 'hex') = dependency->>'trace_sha256'
                AND ARRAY(
                    SELECT ml.project_id FROM public.project_mission_links ml
                    WHERE ml.workspace_id = p.workspace_id AND ml.mission_id = p.mission_id
                    UNION
                    SELECT tl.project_id FROM public.project_task_links tl
                    WHERE tl.workspace_id = p.workspace_id AND tl.task_id = p.id LIMIT 2
                ) = project_ids
              FOR SHARE OF d, p, q, cr, l;
            IF NOT FOUND THEN RETURN 'TASK_CONTEXT_PACKET_CHANGED'; END IF;
        END LOOP;
    END IF;
"""
ANCHOR = "    SELECT GREATEST(1, CEIL(input_bound"


def update_claim(*, enabled):
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    sql = bind.exec_driver_sql(f"SELECT pg_get_functiondef('{CLAIM}'::regprocedure)").scalar_one()
    pairs = (("    auth_mode text;", DECLARATIONS), (ANCHOR, CHECK + ANCHOR))
    for before, after in pairs:
        old, new = (before, after) if enabled else (after, before)
        if sql.count(old) != 1:
            raise RuntimeError("Unexpected advisory claim function definition")
        sql = sql.replace(old, new, 1)
    bind.exec_driver_sql(sql)


def upgrade():
    op.add_column("mission_task_consultations", sa.Column("context_packet_version", sa.Integer(), nullable=True))
    op.add_column("advisory_model_handoffs", sa.Column("task_context_json", sa.Text(), nullable=True))
    op.add_column("advisory_model_handoffs", sa.Column("task_context_sha256", sa.String(64), nullable=True))
    update_claim(enabled=True)


def downgrade():
    bind = op.get_bind()
    if (bind.execute(sa.text("SELECT 1 FROM mission_task_consultations WHERE context_packet_version IS NOT NULL LIMIT 1")).first()
            or bind.execute(sa.text("SELECT 1 FROM advisory_model_handoffs WHERE task_context_json IS NOT NULL LIMIT 1")).first()):
        raise RuntimeError("Cannot discard recorded Task context packets")
    update_claim(enabled=False)
    with op.batch_alter_table("advisory_model_handoffs") as batch:
        batch.drop_column("task_context_sha256")
        batch.drop_column("task_context_json")
    with op.batch_alter_table("mission_task_consultations") as batch:
        batch.drop_column("context_packet_version")
