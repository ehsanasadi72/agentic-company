"""Measure concrete contract and Skill predicates independently of application startup."""
import os
from uuid import uuid4

import pytest
from fastapi import HTTPException

from agentic_company.contract_consistency import require_consistent_output_cardinality
from agentic_company.db import ActiveSkillRow, Base, SkillRevisionRow, WorkspaceRow, make_session_factory
from agentic_company.mission_contracts import MissionContract
from agentic_company.skills_api import SkillManifest, fingerprint
from agentic_company.template_skill_setup import unavailable_skill_warnings


@pytest.mark.parametrize(("statement", "mandatory", "conflict"), [
    ("The final delivery must contain at most two attachments.", True, True),
    ("The same final output must include exactly 2 attachments.", True, True),
    ("The final delivery must contain at most three attachments.", True, False),
    ("The final delivery must contain at least four attachments.", True, False),
    ("The final delivery must contain at most one document.", True, False),
    ("The final delivery must contain at most one attachment.", False, False),
    ("The final delivery must not contain exactly three attachments.", True, False),
    ("If optional, the final delivery must contain exactly zero attachments.", True, False),
], ids=["disjoint-ranges", "exact-vs-min", "touching-ranges", "compatible-minima",
        "different-nouns", "optional", "negated-outside-grammar", "conditional-outside-grammar"])
def test_explicit_delivery_bounds(statement, mandatory, conflict):
    first = "The single final delivery must have at least three attachments."
    contract = MissionContract.model_validate({
        "original_request": "Prepare the final delivery.", "objective": "Prepare the final delivery.",
        "requirements": [{"id": "REQ-A", "statement": first},
                         {"id": "REQ-B", "statement": statement, "mandatory": mandatory}],
        "criteria": [{"id": "CRIT-A", "requirement_id": "REQ-A", "check_id": "CHECK-A",
                      "description": "Count the published files.", "evidence_class": "artifact"}],
    })
    if conflict:
        with pytest.raises(HTTPException) as rejection:
            require_consistent_output_cardinality(contract)
        assert rejection.value.status_code == 409
        assert all(identity in rejection.value.detail for identity in ["REQ-A", "REQ-B"])
    else:
        require_consistent_output_cardinality(contract)


def test_destination_skill_revision_must_be_active_and_intact(tmp_path):
    url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    engine, factory = make_session_factory(url or f"sqlite:///{tmp_path / 'skill.db'}",
                                           expected_role="agentic_company_api" if url else None)
    if not url:
        Base.metadata.create_all(engine)
    wid, foreign = str(uuid4()), str(uuid4())
    slug = "inventory-check"
    manifest = SkillManifest(slug=slug, title="Inventory check",
                             description="Review the supplied inventory figures.",
                             instructions="Review actual inventory figures and report the evidence.")
    try:
        with factory.begin() as s:
            for scope in (wid, foreign):
                s.add(WorkspaceRow(id=scope, name="Test inventory", blueprint_id="blank"))
            s.flush()
            ids = {}
            for scope in (wid, foreign):
                row = SkillRevisionRow(workspace_id=scope, slug=slug, version=1,
                                       manifest_json=manifest.model_dump_json(), content_sha256=fingerprint(manifest),
                                       evaluation_state="schema_valid")
                s.add(row)
                s.flush()
                ids[scope] = row.id
            s.add(ActiveSkillRow(workspace_id=foreign, slug=slug, revision_id=ids[foreign], generation=1))
        with factory.begin() as s:
            missing = unavailable_skill_warnings(s, wid, [slug, slug])
            assert len(missing) == 1 and slug in missing[0]
            assert unavailable_skill_warnings(s, foreign, [slug]) == []
            s.add(ActiveSkillRow(workspace_id=wid, slug=slug, revision_id=ids[wid], generation=1))
        with factory.begin() as s:
            assert unavailable_skill_warnings(s, wid, [slug]) == []
            s.get(SkillRevisionRow, ids[wid]).content_sha256 = "0" * 64
        with factory() as s:
            corrupt = unavailable_skill_warnings(s, wid, [slug])
            assert len(corrupt) == 1 and slug in corrupt[0] and ids[foreign] not in corrupt[0]
            assert unavailable_skill_warnings(s, foreign, [slug]) == []
    finally:
        engine.dispose()
