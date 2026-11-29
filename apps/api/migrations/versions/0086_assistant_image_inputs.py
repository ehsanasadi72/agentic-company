"""Pin consent and limit Worker image reads to one admitted Assistant call."""
from alembic import op
import sqlalchemy as sa

revision = "assistant_image_inputs"
down_revision = "assistant_intake"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_runs", sa.Column("attachment_manifest_sha256", sa.String(64)))
    if op.get_bind().dialect.name == "postgresql":
        op.execute("""
            CREATE FUNCTION public.agentic_company_assistant_images(p_workspace text, p_run text)
            RETURNS TABLE (id varchar, media_type varchar, size_bytes integer, sha256 varchar, content bytea)
            LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
                SELECT a.id, a.media_type, a.size_bytes, a.sha256, a.content
                FROM public.model_runs r
                JOIN public.conversation_turns t ON t.workspace_id = r.workspace_id AND t.run_id = r.id
                JOIN public.conversations c ON c.id = t.conversation_id AND c.workspace_id = t.workspace_id
                JOIN public.conversation_messages m ON m.id = t.message_id AND m.conversation_id = c.id
                    AND m.workspace_id = c.workspace_id AND m.author_principal_id = c.owner_principal_id
                CROSS JOIN LATERAL pg_catalog.jsonb_array_elements(m.attachments_json::jsonb) AS ref(value)
                JOIN public.managed_artifacts a ON a.id = ref.value ->> 'artifact_id'
                    AND a.sha256 = ref.value ->> 'sha256' AND a.workspace_id = c.workspace_id
                    AND a.owner_principal_id = c.owner_principal_id
                WHERE r.workspace_id = p_workspace AND r.id = p_run AND r.state = 'dispatching'
                    AND r.agent_id = c.agent_id AND t.state = 'queued' AND c.assistant_mode
                    AND r.attachment_manifest_sha256 = pg_catalog.encode(
                        pg_catalog.sha256(pg_catalog.convert_to(m.attachments_json, 'UTF8')), 'hex')
                    AND a.status = 'active' AND a.visibility = 'private'
                    AND a.media_type IN ('image/png', 'image/jpeg', 'image/webp')
                    AND NOT EXISTS (SELECT 1 FROM public.model_run_calls rc WHERE rc.run_id = r.id)
            $$;
            REVOKE ALL ON FUNCTION public.agentic_company_assistant_images(text, text) FROM PUBLIC;
        """)


def downgrade():
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT 1 FROM model_runs WHERE attachment_manifest_sha256 IS NOT NULL LIMIT 1")):
        raise RuntimeError("Restore a matching backup to downgrade runs with image consent.")
    if connection.dialect.name == "postgresql":
        op.execute("DROP FUNCTION public.agentic_company_assistant_images(text, text)")
    op.drop_column("model_runs", "attachment_manifest_sha256")
