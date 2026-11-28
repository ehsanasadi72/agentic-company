"""Template ownership and exact Skill revision history across database upgrades."""
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import OrganizationTemplateRow, SkillActivationEventRow, SkillRevisionRow
from migration_test_helpers import LegacyWorkspaceRow, schema_signature
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = "qa_receipt_scope_fk"
HEAD = "registry_workspace_scope_fk"
MUTATIONS = {
    "template_orphan": "UPDATE organization_templates SET workspace_id=:missing WHERE id=:template",
    "event_orphan": "UPDATE skill_activation_events SET workspace_id=:missing WHERE id=:no_claim",
    "foreign_workspace": "UPDATE skill_activation_events SET previous_revision_id=:foreign WHERE id=:active",
    "other_skill": "UPDATE skill_activation_events SET new_revision_id=:other WHERE id=:active",
    "unknown_revision": "UPDATE skill_activation_events SET new_revision_id=:missing WHERE id=:active",
}


@pytest.fixture
def registry_database(database):
    command.upgrade(database.config, PARENT)
    with Session(database.engine, expire_on_commit=False) as session:
        home = LegacyWorkspaceRow(name="Template home", blueprint_id="blank")
        elsewhere = LegacyWorkspaceRow(name="Other workspace", blueprint_id="blank")
        session.add_all([home, elsewhere])
        session.flush()
        revisions = [SkillRevisionRow(workspace_id=workspace.id, slug=slug, version=version,
                                      manifest_json="{}", content_sha256="0" * 64)
                     for workspace, slug, version in [(home, "guide", 1), (home, "guide", 2),
                                                      (home, "different", 1), (elsewhere, "guide", 1)]]
        template = OrganizationTemplateRow(workspace_id=home.id, name="Edition",
                                           definition_json="{}")
        session.add_all([*revisions, template])
        session.flush()
        first, second, other, foreign = revisions
        events = [
            SkillActivationEventRow(workspace_id=home.id, slug="guide", previous_revision_id=None,
                                    new_revision_id=first.id, previous_generation=0, new_generation=1,
                                    event_kind="activate"),
            SkillActivationEventRow(workspace_id=home.id, slug="guide", previous_revision_id=first.id,
                                    new_revision_id=second.id, previous_generation=1, new_generation=2,
                                    event_kind="activate"),
            SkillActivationEventRow(workspace_id=home.id, slug="guide", previous_revision_id=second.id,
                                    new_revision_id=None, previous_generation=2, new_generation=3,
                                    event_kind="deactivate"),
        ]
        session.add_all(events)
        session.commit()
        ids = {"template": template.id, "active": events[1].id, "no_claim": events[0].id,
               "other": other.id, "foreign": foreign.id, "missing": str(uuid4())}
    return database, ids


def snapshot(engine):
    with engine.connect() as connection:
        return {row.__tablename__: connection.execute(select(row.__table__).order_by(row.id)).all()
                for row in (OrganizationTemplateRow, SkillActivationEventRow, SkillRevisionRow)}


@pytest.mark.parametrize("mutation", MUTATIONS.values(), ids=MUTATIONS.keys())
def test_registry_workspace_scope_preflight_refuses_drift_before_ddl(registry_database, mutation):
    database, ids = registry_database
    with database.engine.begin() as connection:
        if mutation == MUTATIONS["event_orphan"]:
            connection.execute(text("UPDATE skill_activation_events SET new_revision_id=NULL WHERE id=:no_claim"), ids)
        connection.execute(text(mutation), ids)
    stored = snapshot(database.engine)
    before = schema_signature(database.engine)
    with pytest.raises(RuntimeError, match="Registry workspace scope audit failed"):
        command.upgrade(database.config, HEAD)
    assert snapshot(database.engine) == stored
    assert schema_signature(database.engine) == before
    with database.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == PARENT


def test_registry_workspace_scope_enforced_and_existing_history_preserved(registry_database):
    database, ids = registry_database
    stored = snapshot(database.engine)
    command.upgrade(database.config, HEAD)
    assert snapshot(database.engine) == stored
    with database.engine.connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
        for name, statement in MUTATIONS.items():
            with pytest.raises(IntegrityError), connection.begin():
                if name == "event_orphan":
                    connection.execute(text("UPDATE skill_activation_events SET new_revision_id=NULL WHERE id=:no_claim"), ids)
                connection.execute(text(statement), ids)
        if connection.dialect.name == "postgresql":
            validated = set(connection.exec_driver_sql(
                "SELECT conname FROM pg_constraint WHERE contype='f' AND convalidated"
            ).scalars())
            assert {"fk_org_template_workspace", "fk_skill_event_workspace",
                    "fk_skill_event_previous_revision_scope", "fk_skill_event_new_revision_scope"} <= validated

    assert len(inspect(database.engine).get_foreign_keys("skill_activation_events")) == 3
    before = schema_signature(database.engine)
    with pytest.raises(RuntimeError, match="application data exists"):
        command.downgrade(database.config, PARENT)
    assert snapshot(database.engine) == stored and schema_signature(database.engine) == before
