"""Dispatch, delivery and active Skill scopes protect exact references."""
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import (
    ActiveSkillRow, GitWorktreeRow, MissionTaskConsultationRow,
    RepositoryCheckoutRow, RepositorySourceRow, SkillRevisionRow, TaskDeliveryRow,
)
from migration_test_helpers import (LegacyMissionExecutionRow, LegacyMissionPatchDraftRow, LegacyTaskDispatchRow,
                                    schema_signature, verify_team_template_boundary_schema)
from test_collaboration_scope_fk import seed as seed_collaboration, snapshot as collaboration_snapshot
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = "collaboration_scope_fk"
HEAD = "dispatch_delivery_scope_fk"
CONSTRAINTS = {
    "fk_skill_revision_workspace", "fk_active_skill_workspace", "fk_active_skill_revision_scope",
    "fk_dispatch_task_scope", "fk_dispatch_consultation_scope", "fk_delivery_task_scope",
    "fk_delivery_worktree_scope", "fk_delivery_patch_scope", "fk_delivery_execution_scope",
}
MODELS = (ActiveSkillRow, SkillRevisionRow, LegacyTaskDispatchRow, TaskDeliveryRow)
CASES = ("dispatch_task", "dispatch_consultation", "delivery_task", "delivery_worktree", "delivery_patch",
         "delivery_execution", "skill_slug", "skill_workspace", "skill_revision_workspace", "inactive_workspace")


@pytest.fixture
def delivery_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    ids = seed_collaboration(engine)
    with Session(engine, expire_on_commit=False) as session:
        wid, mid = ids["workspace_a"], ids["mission_a"]
        source = RepositorySourceRow(workspace_id=wid, name="Synthetic repo", url="https://example.invalid/repo.git")
        other_source = RepositorySourceRow(workspace_id=ids["workspace_b"], name="Synthetic repo",
                                           url="https://example.invalid/other.git")
        session.add_all([source, other_source])
        session.flush()
        checkout = RepositoryCheckoutRow(workspace_id=wid, source_id=source.id)
        other_checkout = RepositoryCheckoutRow(workspace_id=ids["workspace_b"], source_id=other_source.id)
        session.add_all([checkout, other_checkout])
        session.flush()
        tree = GitWorktreeRow(workspace_id=wid, checkout_id=checkout.id, task_label="valid-tree", branch="fixture/valid")
        other_tree = GitWorktreeRow(workspace_id=ids["workspace_b"], checkout_id=other_checkout.id,
                                   task_label="foreign-tree", branch="fixture/foreign")
        session.add_all([tree, other_tree])
        session.flush()
        sha = "a" * 64
        patch = LegacyMissionPatchDraftRow(workspace_id=wid, mission_id=mid, worktree_id=tree.id,
                                    plan_sha256=sha, file_path="README.md", instruction="Synthetic private marker")
        other_patch = LegacyMissionPatchDraftRow(workspace_id=wid, mission_id=ids["other_mission"], worktree_id=tree.id,
                                          plan_sha256=sha, file_path="README.md", instruction="Other synthetic patch")
        execution = LegacyMissionExecutionRow(workspace_id=wid, mission_id=mid, worktree_id=tree.id,
                                        plan_sha256=sha, file_path="README.md", expected_sha256=sha,
                                        replacement="Synthetic replacement", replacement_sha256="b" * 64)
        other_execution = LegacyMissionExecutionRow(workspace_id=wid, mission_id=ids["other_mission"], worktree_id=tree.id,
                                              plan_sha256=sha, file_path="README.md", expected_sha256=sha,
                                              replacement="Other synthetic replacement", replacement_sha256="b" * 64)
        skill = SkillRevisionRow(workspace_id=wid, slug="valid", version=1, manifest_json="{}", content_sha256=sha)
        wrong_slug = SkillRevisionRow(workspace_id=wid, slug="other", version=1, manifest_json="{}", content_sha256=sha)
        foreign = SkillRevisionRow(workspace_id=ids["workspace_b"], slug="valid", version=1,
                                   manifest_json="{}", content_sha256=sha)
        session.add_all([patch, other_patch, execution, other_execution, skill, wrong_slug, foreign])
        session.flush()
        session.add_all([
            ActiveSkillRow(workspace_id=wid, slug="valid", revision_id=skill.id),
            ActiveSkillRow(workspace_id=wid, slug="inactive", revision_id=None),
            LegacyTaskDispatchRow(workspace_id=wid, mission_id=mid, task_id=ids["bound"], expected_version=1,
                            owner_capabilities_json="[]", specialist_capabilities_json="[]",
                            consultation_id=ids["consultation"]),
            LegacyTaskDispatchRow(workspace_id=wid, mission_id=mid, task_id=ids["alt"], expected_version=1,
                            owner_capabilities_json="[]", specialist_capabilities_json="[]"),
            TaskDeliveryRow(workspace_id=wid, mission_id=mid, task_id=ids["bound"], plan_sha256=sha,
                            worktree_id=tree.id, file_path="README.md", patch_id=patch.id, execution_id=execution.id,
                            owner_agent_id=ids["agent_a"], owner_profile_version=1),
        ])
        session.commit()
        return {**ids, "tree": tree.id, "other_tree": other_tree.id,
                "other_patch": other_patch.id, "other_execution": other_execution.id,
                "skill": skill.id, "wrong_slug": wrong_slug.id, "foreign_skill": foreign.id}


def mutation(case, ids):
    targets = {
        "dispatch_task": ("mission_task_dispatches", "task_id", ids["alt"], "task_id", ids["standalone"]),
        "dispatch_consultation": ("mission_task_dispatches", "task_id", ids["alt"], "consultation_id", ids["consultation"]),
        "delivery_task": ("mission_task_deliveries", "task_id", ids["bound"], "task_id", ids["standalone"]),
        "delivery_worktree": ("mission_task_deliveries", "task_id", ids["bound"], "worktree_id", ids["other_tree"]),
        "delivery_patch": ("mission_task_deliveries", "task_id", ids["bound"], "patch_id", ids["other_patch"]),
        "delivery_execution": ("mission_task_deliveries", "task_id", ids["bound"], "execution_id", ids["other_execution"]),
        "skill_slug": ("active_skills", "revision_id", ids["skill"], "revision_id", ids["wrong_slug"]),
        "skill_workspace": ("active_skills", "revision_id", ids["skill"], "revision_id", ids["foreign_skill"]),
        "skill_revision_workspace": ("skill_revisions", "id", ids["skill"], "workspace_id", str(uuid4())),
        "inactive_workspace": ("active_skills", "slug", "inactive", "workspace_id", str(uuid4())),
    }
    table, key, row, column, value = targets[case]
    return text(f"UPDATE {table} SET {column}=:value WHERE {key}=:row"), {"value": value, "row": row}


def snapshot(engine):
    result = collaboration_snapshot(engine)
    with engine.connect() as connection:
        for model in MODELS:
            result[model.__tablename__] = connection.execute(select(model.__table__)
                .order_by(*model.__table__.primary_key.columns)).all()
    return result


@pytest.mark.parametrize('case', CASES)
def test_dispatch_delivery_preflight_refuses_invalid_rows_before_any_ddl(delivery_database, case):
    db = delivery_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Dispatch, delivery and Skill scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'private marker' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_dispatch_delivery_constraints_preserve_evidence_and_refuse_mismatched_targets(delivery_database):
    db = delivery_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    with db.engine.connect() as connection:
        if connection.dialect.name == 'sqlite':
            connection.exec_driver_sql('PRAGMA foreign_keys=ON'); connection.commit()
        with connection.begin():
            for case in CASES:
                with pytest.raises(IntegrityError) as error:
                    with connection.begin_nested():
                        connection.execute(*mutation(case, ids))
                if connection.dialect.name == 'postgresql':
                    assert error.value.orig.sqlstate == '23503'
            with pytest.raises(IntegrityError):
                with connection.begin_nested():
                    connection.execute(text("DELETE FROM skill_revisions WHERE id=:id"), {"id": ids["skill"]})
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 9 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_dispatch_delivery_empty_roundtrip_and_populated_downgrade_guard(delivery_database):
    db = delivery_database
    schema = schema_signature(db.engine)
    command.upgrade(db.config, HEAD)
    command.downgrade(db.config, PARENT)
    assert schema_signature(db.engine) == schema
    command.upgrade(db.config, HEAD)
    seed(db.engine)
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='application data exists'):
        command.downgrade(db.config, 'base')
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == HEAD
