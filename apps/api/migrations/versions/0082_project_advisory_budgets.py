"""Pin Project consultation authority and reserve against both budgets."""
from alembic import op
import sqlalchemy as sa

revision = "project_advisory_budgets"
down_revision = "goal_mission_links"
branch_labels = None
depends_on = None

CLAIM = "public.agentic_company_claim_advisory_model(text,text,text,text,text,integer,integer)"
CHANGES = (
    ("    uses_credits boolean;", """    uses_credits boolean;
    project_ids text[];
    project_scope record;
    has_project boolean;
    project_limit bigint;
    project_remaining numeric;
    auth_mode text;"""),
    ("    SELECT GREATEST(1, CEIL(input_bound", """    -- The link/unlink endpoints lock the corresponding work row before changing scope.
    PERFORM 1 FROM public.missions m JOIN public.collaboration_requests q
        ON q.workspace_id = m.workspace_id AND q.mission_id = m.id
      WHERE q.workspace_id = bridge.workspace_id AND q.id = bridge.collaboration_id FOR SHARE OF m;
    PERFORM 1 FROM public.mission_tasks t JOIN public.mission_task_consultations c
        ON c.workspace_id = t.workspace_id AND c.mission_id = t.mission_id AND c.task_id = t.id
      WHERE c.workspace_id = bridge.workspace_id AND c.collaboration_id = bridge.collaboration_id FOR SHARE OF t;
    SELECT ARRAY(
        SELECT link.project_id FROM public.project_mission_links link
        JOIN public.collaboration_requests q ON q.workspace_id = link.workspace_id AND q.mission_id = link.mission_id
        WHERE q.workspace_id = bridge.workspace_id AND q.id = bridge.collaboration_id
        UNION
        SELECT link.project_id FROM public.project_task_links link
        JOIN public.mission_task_consultations t ON t.workspace_id = link.workspace_id AND t.task_id = link.task_id
        WHERE t.workspace_id = bridge.workspace_id AND t.collaboration_id = bridge.collaboration_id
        LIMIT 2
    ) INTO project_ids;
    SELECT * INTO project_scope FROM public.advisory_project_scopes
      WHERE workspace_id = bridge.workspace_id AND collaboration_id = bridge.collaboration_id;
    has_project := FOUND;
    IF (has_project AND project_ids <> ARRAY[project_scope.project_id::text])
       OR (NOT has_project AND cardinality(project_ids) <> 0) THEN
        RETURN 'ADVISORY_PROJECT_SCOPE_CHANGED';
    END IF;
    IF has_project THEN
        auth_mode := COALESCE(current_setting('agentic_company.advisory_security_mode', true), '');
        IF NOT ((auth_mode = 'local' AND project_scope.principal_id = 'local-operator') OR
                (auth_mode = 'oidc' AND EXISTS (
                    SELECT 1 FROM public.security_workspace_members m
                      WHERE m.workspace_id = bridge.workspace_id AND m.principal_id = project_scope.principal_id
                        AND m.role IN ('admin', 'editor') FOR SHARE
                ))) THEN RETURN 'ADVISORY_PROJECT_ACCESS_CHANGED'; END IF;
        PERFORM 1 FROM public.projects p
          JOIN public.project_executors e ON e.workspace_id = p.workspace_id AND e.project_id = p.id
          WHERE p.workspace_id = bridge.workspace_id AND p.id = project_scope.project_id AND p.status = 'active'
            AND e.principal_id = project_scope.principal_id AND e.enabled AND e.version = project_scope.executor_version
          FOR SHARE OF p, e;
        IF NOT FOUND THEN RETURN 'ADVISORY_PROJECT_ACCESS_CHANGED'; END IF;
    END IF;
    SELECT GREATEST(1, CEIL(input_bound"""),
    ("    UPDATE public.model_budgets SET", """    IF has_project THEN
        -- Match Model Worker settlement order. Neither balance changes if either admission check fails.
        PERFORM 1 FROM public.model_budgets WHERE workspace_id = bridge.workspace_id FOR UPDATE;
        IF NOT FOUND THEN RETURN 'ADVISORY_BUDGET_UNAVAILABLE'; END IF;
        SELECT CASE WHEN uses_credits THEN limit_microcredits ELSE limit_microusd END,
               CASE WHEN uses_credits THEN limit_microcredits::numeric - spent_microcredits - reserved_microcredits
                    ELSE limit_microusd::numeric - spent_microusd - reserved_microusd END
          INTO project_limit, project_remaining FROM public.project_model_budgets
          WHERE workspace_id = bridge.workspace_id AND project_id = project_scope.project_id
          FOR UPDATE;
        IF NOT FOUND OR project_limit IS NULL OR project_limit NOT BETWEEN 0 AND 1000000000000 THEN
            RETURN 'PROJECT_BUDGET_NOT_CONFIGURED';
        END IF;
        IF project_remaining < cost THEN RETURN 'PROJECT_BUDGET_EXCEEDED'; END IF;
    END IF;
    UPDATE public.model_budgets SET"""),
    ("    INSERT INTO public.model_budget_reservations", """    IF has_project THEN
        UPDATE public.project_model_budgets SET
          reserved_microusd = reserved_microusd + CASE WHEN uses_credits THEN 0 ELSE cost END,
          reserved_microcredits = reserved_microcredits + CASE WHEN uses_credits THEN cost ELSE 0 END,
          version = version + 1
          WHERE workspace_id = bridge.workspace_id AND project_id = project_scope.project_id;
        INSERT INTO public.project_model_runs(run_id, workspace_id, advisory_project_id, executor_version)
          VALUES(new_run_id, bridge.workspace_id, project_scope.project_id, project_scope.executor_version);
    END IF;
    INSERT INTO public.model_budget_reservations"""),
)


def update_claim(*, scoped):
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    # CREATE OR REPLACE preserves the existing owner and narrow EXECUTE grant.
    sql = bind.exec_driver_sql(f"SELECT pg_get_functiondef('{CLAIM}'::regprocedure)").scalar_one()
    for legacy, project in CHANGES:
        before, after = (legacy, project) if scoped else (project, legacy)
        if sql.count(before) != 1:
            raise RuntimeError("Unexpected advisory claim function definition")
        sql = sql.replace(before, after, 1)
    bind.exec_driver_sql(sql)


def upgrade():
    op.create_table(
        "advisory_project_scopes",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("collaboration_id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("principal_id", sa.String(64), nullable=False),
        sa.Column("executor_version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "collaboration_id"],
                                ["collaboration_requests.workspace_id", "collaboration_requests.id"],
                                name="fk_advisory_project_collaboration_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                                name="fk_advisory_project_project_scope"),
    )
    with op.batch_alter_table("project_model_runs") as batch:
        batch.alter_column("conversation_id", existing_type=sa.String(36), nullable=True)
        batch.add_column(sa.Column("advisory_project_id", sa.String(36)))
        batch.create_foreign_key("fk_project_run_advisory_scope", "projects",
                                 ["workspace_id", "advisory_project_id"], ["workspace_id", "id"])
        batch.create_check_constraint("ck_project_run_origin", "(conversation_id IS NULL) <> (advisory_project_id IS NULL)")
    update_claim(scoped=True)


def downgrade():
    bind = op.get_bind()
    if (bind.scalar(sa.text("SELECT 1 FROM advisory_project_scopes LIMIT 1")) or
            bind.scalar(sa.text("SELECT 1 FROM project_model_runs WHERE advisory_project_id IS NOT NULL LIMIT 1"))):
        raise RuntimeError("Project consultation records exist. Restore the matching backup before downgrading.")
    update_claim(scoped=False)
    with op.batch_alter_table("project_model_runs") as batch:
        batch.drop_constraint("ck_project_run_origin", type_="check")
        batch.drop_constraint("fk_project_run_advisory_scope", type_="foreignkey")
        batch.drop_column("advisory_project_id")
        batch.alter_column("conversation_id", existing_type=sa.String(36), nullable=False)
    op.drop_table("advisory_project_scopes")
