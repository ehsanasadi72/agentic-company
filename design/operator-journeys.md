# Operator journeys for the public alpha

This map defines the navigation and access behavior for the prototype. Route patterns refer to the current app. `{workspace}`, `{task}`, and other identifiers stand for scoped records.

## Starting points

- **Workspace directory** at `/`. A platform admin opens `/workspaces/new` to create a workspace. A Local operator can also install the fictional workshop from the quickstart. An OIDC member opens a workspace they can access.
- **Home** at `/workspaces/{workspace}/overview`. Lead with one relevant next action. A new operator can open their first task. In an active workspace, show the item that needs attention and recent work.
- **Assistant** at `/workspaces/{workspace}/assistant` and `/assistant/{conversation}` within the Workspace. Keep the current Project and related work visible. Preserve the separate Agent Chat routes under `/conversations` and the saved Task assistant route.
- **Work** at `/workspaces/{workspace}/tasks`. The standalone task, its Project, and any blocking prerequisite keep their own deep links. Keep existing `/projects/{project}`, `/missions/{mission}`, `/missions/{mission}/tasks/{task}`, and `/goals/{goal}` paths inside the Workspace. The Work list remembers its supported filters and return position.
- **Inbox and review** use the existing decision queue at `/workspaces/{workspace}/reviews`. Identify the decision and link to the exact version and evidence. Keep the return to Decisions when the user opens a Mission from review.
- **Team, Knowledge, and Settings** use the existing Workspace paths `/team`, `/knowledge`, and `/settings`. Preserve Agent configuration and version-specific Knowledge links. A settings link from blocked work leads to the exact missing setup when the user has access.

## Role behavior

The API route policy determines the action. Local mode assumes a trusted operator on loopback. In OIDC mode, checking membership and target scope remains part of each request.

- **Viewer.** Can read shared records and follow permitted links. Private conversations and Knowledge depend on their own access checks.
- **Editor.** Can create and edit work where permitted and confirm a model request. Human progress actions also require ownership of that Task.
- **Reviewer.** Can read work and record an authorized review. Use a view that leads with the evidence and decision. Editing and administrative setup have separate permissions.
- **Workspace admin.** Can manage Agent configuration, model connections, members, and approved tool endpoints. Review and execution actions still use their target-specific checks and evidence.
- **Platform admin.** Can create workspaces in the directory. The server assigns this principal the Workspace admin role.

## Prototype scenarios

1. **First session.** Open the directory at desktop and phone widths. Enter the fictional workshop without a model. From Home reach the assigned invitation review and find the saved draft.
2. **Blocked work.** Open the follow-up task. Read the prerequisite and find the owner. Follow the prerequisite and return to the same Work selection.
3. **Assistant request.** Attach a synthetic image to a request. Show the saved message, Project scope and next step. If model setup is missing, preserve the draft and show the relevant setup state.
4. **Independent review.** Enter Decisions as a reviewer. Open the required evidence for the correct version, record an outcome, and return to Decisions. Repeat as a viewer and verify that the record remains readable and no review action is offered.
5. **Settings return.** An administrator follows a missing model or Agent configuration link from work. After inspecting the settings, return to the originating record.
6. **Recovery.** Verify loading, errors, lack of access, and an empty list as separate states. Test reload, Back, keyboard focus, and a narrow viewport without losing the current workspace scope.

Exercise the first two scenarios before changing the common shell. Then test the remaining scenarios against the same route patterns and policies.

[Open the clickable operator preview](operator-preview.html) to inspect the fictional workshop, the waiting prerequisite, Assistant setup, and the editor, reviewer, viewer, and admin states.
