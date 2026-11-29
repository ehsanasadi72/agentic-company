-- A linked set of records that the published ux_evidence schema could create.
BEGIN;

DO $$
BEGIN
    IF current_database() <> 'agentic_company_upgrade_test' THEN
        RAISE EXCEPTION 'The upgrade fixture requires its disposable test database';
    END IF;
END $$;

\if :seed
DO $$
BEGIN
    IF (SELECT version_num FROM alembic_version) IS DISTINCT FROM 'ux_evidence' THEN
        RAISE EXCEPTION 'Expected the published baseline schema';
    END IF;
END $$;

INSERT INTO workspaces (id, name, description, blueprint_id, created_at)
VALUES ('upgrade-workspace', 'Published workspace', '', 'autonomous-company', CURRENT_TIMESTAMP);
INSERT INTO repository_sources (id, workspace_id, name, url, connection_state, created_at)
VALUES ('upgrade-source', 'upgrade-workspace', 'Fixture repo', 'https://example.invalid/demo.git', 'unverified', CURRENT_TIMESTAMP);
INSERT INTO organization_agents (id, workspace_id, name, role, capabilities_json, skill_ids_json, enabled, version, created_at)
VALUES ('upgrade-agent', 'upgrade-workspace', 'Fixture agent', 'Catalog QA', '[]', '[]', true, 1, CURRENT_TIMESTAMP);
INSERT INTO missions (id, workspace_id, objective, state, attempts, created_at, updated_at)
VALUES ('upgrade-mission', 'upgrade-workspace', 'Retain task ownership', 'draft', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO mission_tasks (id, workspace_id, mission_id, plan_sha256, task_key, title, expected_result, owner_agent_id,
                           state, attempts, version, created_at, updated_at)
VALUES ('upgrade-first', 'upgrade-workspace', 'upgrade-mission', repeat('a', 64), 'first',
        'Existing first task', 'First fixture result', 'upgrade-agent', 'pending', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
       ('upgrade-second', 'upgrade-workspace', 'upgrade-mission', repeat('a', 64), 'second',
        'Existing dependent task', 'Second fixture result', 'upgrade-agent', 'pending', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO mission_task_dependencies (id, workspace_id, mission_id, task_id, prerequisite_id)
VALUES ('upgrade-dependency', 'upgrade-workspace', 'upgrade-mission', 'upgrade-second', 'upgrade-first');
\endif

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM workspaces w
        JOIN repository_sources source ON source.workspace_id = w.id
        JOIN organization_agents agent ON agent.workspace_id = w.id
        JOIN missions mission ON mission.workspace_id = w.id
        JOIN mission_tasks first ON first.workspace_id = w.id AND first.mission_id = mission.id AND first.owner_agent_id = agent.id
        JOIN mission_tasks second ON second.workspace_id = w.id AND second.mission_id = mission.id AND second.owner_agent_id = agent.id
        JOIN mission_task_dependencies dependency ON dependency.workspace_id = w.id AND dependency.mission_id = mission.id
            AND dependency.prerequisite_id = first.id AND dependency.task_id = second.id
        WHERE w.id = 'upgrade-workspace' AND w.name = 'Published workspace'
          AND source.id = 'upgrade-source' AND source.url = 'https://example.invalid/demo.git'
          AND agent.id = 'upgrade-agent' AND agent.enabled
          AND mission.id = 'upgrade-mission' AND mission.objective = 'Retain task ownership'
          AND first.id = 'upgrade-first' AND first.title = 'Existing first task' AND first.state = 'pending'
          AND second.id = 'upgrade-second' AND second.title = 'Existing dependent task' AND second.state = 'pending'
          AND dependency.id = 'upgrade-dependency'
    ) THEN
        RAISE EXCEPTION 'Published-baseline records or relationships are missing';
    END IF;
END $$;

COMMIT;
