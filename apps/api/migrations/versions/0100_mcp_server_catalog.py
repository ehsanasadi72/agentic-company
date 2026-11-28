"""Keep a reviewed MCP discovery catalog under its workspace."""
from alembic import op
import sqlalchemy as sa

revision = 'mcp_server_catalog'
down_revision = 'assistant_followup_kind'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('mcp_servers',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('workspace_id', sa.String(36), sa.ForeignKey('workspaces.id'), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('endpoint', sa.String(500), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('catalog_json', sa.Text()),
        sa.Column('catalog_sha256', sa.String(64)),
        sa.UniqueConstraint('workspace_id', 'endpoint', name='uq_mcp_server_endpoint'))
    op.create_index('ix_mcp_servers_workspace_id', 'mcp_servers', ['workspace_id'])


def downgrade():
    if op.get_bind().scalar(sa.text('SELECT 1 FROM mcp_servers LIMIT 1')):
        raise RuntimeError('MCP registrations exist. Restore a matching backup to downgrade.')
    op.drop_table('mcp_servers')
