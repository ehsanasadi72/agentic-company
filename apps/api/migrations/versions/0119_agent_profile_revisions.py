"""Preserve one actual current Agent profile per existing Agent, not invented history."""
from datetime import datetime, timezone
from uuid import uuid4

from alembic import op
import sqlalchemy as sa

from agentic_company.agent_revision_codec import profile_snapshot

revision = "0119_agent_profile_revisions"
down_revision = "0118_task_context_packets"
branch_labels = None
depends_on = None


def upgrade():
    table = op.create_table(
        "agent_profile_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("content_json", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=True),
        sa.Column("reason", sa.String(24), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "agent_id", "profile_version", name="uq_agent_profile_revision"),
        sa.UniqueConstraint("workspace_id", "agent_id", "id", name="uq_agent_profile_revision_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "agent_id"],
                                ["organization_agents.workspace_id", "organization_agents.id"],
                                name="fk_agent_profile_revision_agent"),
        sa.CheckConstraint("profile_version >= 1", name="ck_agent_profile_revision_version"),
        sa.CheckConstraint("reason IN ('baseline', 'created', 'edited', 'template_created', 'template_upgrade')",
                           name="ck_agent_profile_revision_reason"),
    )
    bind = op.get_bind()
    # Quiesce older API instances before migrating. Page by the existing Agent
    # primary key to bound memory without keeping an open cursor during writes.
    last_id = None
    recorded_at = datetime.now(timezone.utc)
    while True:
        where = " WHERE id > :last_id" if last_id is not None else ""
        rows = bind.execute(sa.text(
            "SELECT id, workspace_id, version, name, role, capabilities_json, "
            "skill_ids_json, model_profile, enabled FROM organization_agents"
            + where + " ORDER BY id LIMIT 200"
        ), {"last_id": last_id} if last_id is not None else {}).mappings().all()
        if not rows:
            break
        values = []
        for row in rows:
            try:
                raw, digest = profile_snapshot(
                    row["workspace_id"], row["id"], row["version"], row["name"], row["role"],
                    row["capabilities_json"], row["skill_ids_json"], row["model_profile"], bool(row["enabled"]))
            except (TypeError, ValueError, UnicodeError):
                raise RuntimeError("Cannot preserve an invalid existing Agent profile") from None
            values.append(dict(id=str(uuid4()), workspace_id=row["workspace_id"], agent_id=row["id"],
                profile_version=row["version"], content_json=raw, content_sha256=digest,
                created_by=None, reason="baseline", recorded_at=recorded_at))
        bind.execute(table.insert(), values)
        last_id = rows[-1]["id"]


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM agent_profile_revisions LIMIT 1")).first():
        raise RuntimeError("Cannot discard recorded immutable Agent profile history")
    op.drop_table("agent_profile_revisions")
