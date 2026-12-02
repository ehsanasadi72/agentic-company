"""Persist mission contract revisions, criterion evidence and document outputs."""
from alembic import op
import sqlalchemy as sa

revision = "mission_contracts_and_documents"
down_revision = "call_context_manifest"
branch_labels = None
depends_on = None


def _drop_sqlite_views() -> list[str]:
    # SQLite validates dependent views during Alembic's table rename. Preserve
    # their original definitions while rebuilding the two existing Task tables.
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        return []
    views = bind.execute(sa.text(
        "SELECT name, sql FROM sqlite_master WHERE type = 'view' AND sql IS NOT NULL ORDER BY rowid"
    )).all()
    quote = bind.dialect.identifier_preparer.quote
    for name, _ in reversed(views):
        op.execute(f"DROP VIEW {quote(name)}")
    return [sql for _, sql in views]


def _restore_sqlite_views(views: list[str]) -> None:
    for sql in views:
        op.execute(sql)


def _add_contract_pins(table: str, prefix: str) -> None:
    with op.batch_alter_table(table) as batch:
        batch.add_column(sa.Column("contract_revision", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("contract_sha256", sa.String(64), nullable=True))
        batch.create_foreign_key(
            f"fk_{prefix}_contract_revision", "mission_contract_revisions",
            ["workspace_id", "mission_id", "contract_revision"],
            ["workspace_id", "mission_id", "revision"],
        )
        batch.create_check_constraint(
            f"ck_{prefix}_contract_revision_pair",
            "(contract_revision IS NULL AND contract_sha256 IS NULL) OR "
            "(contract_revision IS NOT NULL AND contract_sha256 IS NOT NULL)",
        )


def _remove_contract_pins(table: str, prefix: str) -> None:
    with op.batch_alter_table(table) as batch:
        batch.drop_constraint(f"ck_{prefix}_contract_revision_pair", type_="check")
        batch.drop_constraint(f"fk_{prefix}_contract_revision", type_="foreignkey")
        batch.drop_column("contract_sha256")
        batch.drop_column("contract_revision")


def upgrade() -> None:
    op.create_table(
        "mission_contract_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("original_request", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("parent_revision", sa.Integer(), nullable=True),
        sa.Column("source_plan_sha256", sa.String(64), nullable=False),
        sa.Column("contract_sha256", sa.String(64), nullable=False),
        sa.Column("contract_json", sa.Text(), nullable=False),
        sa.Column("coverage_json", sa.Text(), nullable=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("change_summary", sa.String(1200), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("approved_by", sa.String(64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "mission_id", "revision",
                            name="uq_mission_contract_revision"),
        sa.UniqueConstraint("workspace_id", "request_key",
                            name="uq_mission_contract_request"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id"],
                                ["missions.workspace_id", "missions.id"],
                                name="fk_mission_contract_mission"),
        sa.CheckConstraint("revision >= 1", name="ck_mission_contract_revision_positive"),
        sa.CheckConstraint("state IN ('draft','approved','superseded')",
                           name="ck_mission_contract_state"),
        sa.CheckConstraint("(approved_by IS NULL AND approved_at IS NULL) OR "
                           "(approved_by IS NOT NULL AND approved_at IS NOT NULL)",
                           name="ck_mission_contract_approval_pair"),
    )
    op.create_index("ix_mission_contract_history", "mission_contract_revisions",
                    ["workspace_id", "mission_id", "revision"])

    views = _drop_sqlite_views()
    _add_contract_pins("mission_tasks", "task")
    _add_contract_pins("mission_task_dispatches", "task_dispatch")
    _restore_sqlite_views(views)

    op.create_table(
        "mission_criterion_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("contract_revision", sa.Integer(), nullable=False),
        sa.Column("criterion_id", sa.String(64), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=True),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("evidence_type", sa.String(24), nullable=False),
        sa.Column("evidence_ref_id", sa.String(36), nullable=False),
        sa.Column("evidence_sha256", sa.String(64), nullable=False),
        sa.Column("verdict", sa.String(16), nullable=False),
        sa.Column("check_identity", sa.String(160), nullable=True),
        sa.Column("source_revision", sa.String(64), nullable=True),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_key",
                            name="uq_criterion_evidence_request"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "contract_revision"],
                                ["mission_contract_revisions.workspace_id",
                                 "mission_contract_revisions.mission_id",
                                 "mission_contract_revisions.revision"],
                                name="fk_criterion_evidence_contract"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                                ["mission_tasks.workspace_id", "mission_tasks.mission_id",
                                 "mission_tasks.id"],
                                name="fk_criterion_evidence_task"),
        sa.CheckConstraint("evidence_type IN ('task_report','artifact','static_qa','functional_qa','model_run','document_review')",
                           name="ck_criterion_evidence_type"),
        sa.CheckConstraint("verdict IN ('reported','available','pass','fail','skipped','not_run','partial','unknown')",
                           name="ck_criterion_evidence_verdict"),
    )
    op.create_index("ix_criterion_evidence_lookup", "mission_criterion_evidence",
                    ["workspace_id", "mission_id", "contract_revision", "criterion_id", "created_at"])

    op.create_table(
        "mission_document_outputs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=True),
        sa.Column("task_plan_sha256", sa.String(64), nullable=True),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("artifact_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("filename", sa.String(120), nullable=False),
        sa.Column("media_type", sa.String(64), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("source_refs_json", sa.Text(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_document_output_scope_id"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_document_output_request"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id"],
                                ["missions.workspace_id", "missions.id"],
                                name="fk_document_output_mission"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                                ["mission_tasks.workspace_id", "mission_tasks.mission_id",
                                 "mission_tasks.id"],
                                name="fk_document_output_task"),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id"],
                                ["conversations.workspace_id", "conversations.id"],
                                name="fk_document_output_conversation"),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"],
                                ["conversation_turns.workspace_id", "conversation_turns.id"],
                                name="fk_document_output_turn"),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"],
                                ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_document_output_run"),
        sa.ForeignKeyConstraint(["workspace_id", "artifact_id"],
                                ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                                name="fk_document_output_artifact"),
        sa.CheckConstraint("revision >= 1 AND review_version >= 0 AND size_bytes > 0",
                           name="ck_document_output_counters"),
        sa.CheckConstraint("media_type IN ('text/markdown','text/plain')",
                           name="ck_document_output_media_type"),
    )
    op.create_index("ix_document_output_history", "mission_document_outputs",
                    ["workspace_id", "mission_id", "task_id", "revision"])

    op.create_table(
        "mission_document_reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("output_id", sa.String(36), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("expected_revision", sa.Integer(), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("reviewer", sa.String(64), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("feedback", sa.String(1800), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "output_id", "review_version",
                            name="uq_document_review_version"),
        sa.UniqueConstraint("workspace_id", "request_key",
                            name="uq_document_review_request"),
        sa.ForeignKeyConstraint(["workspace_id", "output_id"],
                                ["mission_document_outputs.workspace_id",
                                 "mission_document_outputs.id"],
                                name="fk_document_review_output"),
        sa.CheckConstraint("review_version >= 1 AND expected_revision >= 1",
                           name="ck_document_review_counters"),
        sa.CheckConstraint("decision IN ('accepted','request_changes','rejected')",
                           name="ck_document_review_decision"),
    )
    op.create_index("ix_document_review_history", "mission_document_reviews",
                    ["workspace_id", "output_id", "review_version"])


def downgrade() -> None:
    for table in ("mission_document_reviews", "mission_document_outputs",
                  "mission_criterion_evidence", "mission_contract_revisions"):
        row = sa.table(table, sa.column("id", sa.String(36)))
        if op.get_bind().scalar(sa.select(sa.func.count()).select_from(row)):
            raise RuntimeError(f"Cannot discard recorded {table}")
    views = _drop_sqlite_views()
    op.drop_table("mission_document_reviews")
    op.drop_table("mission_document_outputs")
    op.drop_table("mission_criterion_evidence")
    _remove_contract_pins("mission_task_dispatches", "task_dispatch")
    _remove_contract_pins("mission_tasks", "task")
    op.drop_table("mission_contract_revisions")
    _restore_sqlite_views(views)
