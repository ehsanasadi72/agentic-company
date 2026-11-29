"""Validate fixture provenance, repeatability and meaningful state differences."""

import json
from pathlib import Path
import sys
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ux1_fixture_catalog import CLOCK, STATES, VERSION, scenario
from ux1_responsive_fixtures import MISSION, TASK, SOURCE


WORKSPACE = '00000000-0000-4000-8000-000000009999'


def test_all_sixteen_states_are_repeatable_and_independent():
    assert len(STATES) == len(set(STATES)) == 16
    assert VERSION == 2 and CLOCK.isoformat() == '2026-11-17T12:00:00+00:00'
    for name in STATES:
        case, other = scenario(WORKSPACE, name), scenario(WORKSPACE, name)
        assert case.fingerprint() == other.fingerprint()
        case.records['capabilities']['role'] = 'changed-in-one-test'
        assert case.fingerprint() != other.fingerprint()
        assert scenario(WORKSPACE, name).fingerprint() == other.fingerprint()


def test_scope_membership_and_large_datasets_are_explicit():
    for name, agents, teams in [('company-11-2', 11, 2), ('peer-team', 3, 1), ('graph-80', 79, 1), ('roster-500', 500, 0)]:
        case = scenario(WORKSPACE, name)
        profiles, groups = case.records['organization/agents'], case.records['organization/teams']
        assert len(profiles) == agents and len(groups) == teams
        ids = {item['id'] for item in profiles}
        assert len(ids) == agents
        for item in profiles + groups:
            UUID(item['id'])
            assert item['workspace_id'] == WORKSPACE
        assert all(set(team['member_ids']) <= ids for team in groups)
    company = scenario(WORKSPACE, 'company-11-2').records
    assert sum(not item['enabled'] for item in company['organization/agents']) == 3
    peer = scenario(WORKSPACE, 'peer-team')
    assert peer.operating_model == 'team'
    assert {item['kind'] for item in peer.records['organization/relations']} == {'peers'}


def test_two_roots_and_child_are_dependencies_not_agent_hierarchy():
    tasks = scenario(WORKSPACE, 'mission-two-roots-child').records[f'missions/{MISSION}/tasks']
    roots = [task for task in tasks if not task['prerequisite_ids']]
    children = [task for task in tasks if task['prerequisite_ids']]
    assert len(roots) == 2 and len(children) == 1
    assert set(children[0]['prerequisite_ids']) == {root['id'] for root in roots}
    assert children[0]['state'] == 'pending'
    assert children[0]['waiting_for_ids'] == children[0]['prerequisite_ids']


def test_errors_and_permissions_cannot_become_successful_empty_data():
    assert scenario(WORKSPACE, 'partial-api').http_errors == {'organization/agents': 403, 'reviews': 503}
    assert scenario(WORKSPACE, 'session-expired').http_errors == {'capabilities': 401}
    assert scenario(WORKSPACE, 'source-revoked').http_errors == {f'knowledge/sources/{SOURCE}': 404}
    viewer = scenario(WORKSPACE, 'viewer').records['capabilities']
    assert not viewer['edit'] and not viewer['manage'] and not viewer['review']
    unknown = scenario(WORKSPACE, 'external-unknown').records[f'missions/{MISSION}/tasks/{TASK}/develop']
    assert unknown['execution_state'] == 'interrupted'
    assert unknown['error_code'] == 'EXECUTION_OUTCOME_UNKNOWN'
    assert not unknown['release_ready'] and unknown['functional_tests'] == 'not_run'
    blank = scenario(WORKSPACE, 'blank').records
    assert not blank['organization/agents'] and not blank['missions']
    assert not any(key.startswith(('projects/', 'missions/', 'conversations/')) for key in blank)


def test_versioned_manifest_matches_the_authored_catalog():
    manifest = json.loads((Path(__file__).resolve().parents[2] / 'docs/fixtures/ux1-catalog-v2.json').read_text())
    assert manifest['catalog_version'] == VERSION and manifest['synthetic_only'] is True
    assert manifest['clock'] == CLOCK.isoformat() and manifest['workspace_id'] == WORKSPACE
    assert [item['state'] for item in manifest['scenarios']] == list(STATES)
    for item in manifest['scenarios']:
        case = scenario(WORKSPACE, item['state'])
        assert item['fingerprint'] == case.fingerprint()
        assert item['route'] == case.route and item['http_errors'] == case.http_errors
