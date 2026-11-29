import assert from 'node:assert/strict';
import test from 'node:test';

import { inboxAttentionPath, parseRoute, workspacePath } from '../src/routes.ts';
import { workspaceAreas, workspaceSections } from '../src/workspaceNavigation.ts';

const workspace = '00000000-0000-4000-8000-000000000001';

test('Workspace navigation groups related work while preserving direct links', () => {
    assert.deepEqual(workspaceSections.filter(section => section.area === 'tasks')
        .map(section => section.tab), ['tasks', 'projects', 'missions', 'goals']);
    assert.deepEqual(workspaceAreas.map(section => section.label),
        ['Home', 'Assistant', 'Work', 'Inbox', 'Team', 'Knowledge', 'Settings']);
    for (const section of workspaceSections) {
        const route = parseRoute(workspacePath(workspace, section.tab));
        assert.equal(route.workspaceId, workspace);
        assert.equal(route.tab, section.tab);
    }
});

test('Inbox links preserve the attention view and the existing decisions route', () => {
    assert.equal(parseRoute(workspacePath(workspace, 'reviews')).inboxView, undefined);
    assert.deepEqual(parseRoute(inboxAttentionPath(workspace)), {
        screen: 'workspace', workspaceId: workspace, tab: 'reviews', inboxView: 'attention',
    });
});
