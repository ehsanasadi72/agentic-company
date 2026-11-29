# Blueprint extensions

A Blueprint extension shares a team template between workspaces. A workspace administrator previews the roles and relationships, confirms the import, and can apply the saved version to create a team. The import uses the organization template API.

## Manifest

The example at `apps/api/examples/review-team.blueprint.json` contains the request body. The `portable.format` field selects the template schema, and `portable.definition` describes the team name, roles and relationships. The running API's OpenAPI document describes the request and response. Use its `info.version` to check compatibility.

- `id` is a namespaced identifier for the package. `version` is its three-part release number. The template's definition name identifies the revision series inside the workspace.
- `core` pins the exact API version supported by the package during Alpha.
- `capability` is `organization-template`. `scope` is `workspace` and the destination is the workspace in the authorized API path.
- `effect` is `save-template`. `required_role` is `workspace-admin` and the server enforces its own membership policy. `execution` is `declarative`. The manifest schema rejects fields for endpoints, executable commands and grants.

## Preview and save

Use the API with your current workspace administrator session. In network mode, mutations require the current session and CSRF token as described in the [deployment guide](DEPLOYMENT.md). The commands below use the default Local loopback listener. Run them from the repository root after setting `WORKSPACE_ID` to your workspace's ID.

```sh
endpoint="http://127.0.0.1:5173/api/workspaces/${WORKSPACE_ID:?Set WORKSPACE_ID}/organization/templates"
preview=$(curl --fail-with-body --silent --show-error \
  -H 'Content-Type: application/json' \
  --data-binary @apps/api/examples/review-team.blueprint.json "$endpoint")
printf '%s\n' "$preview" | jq .
```

For a new template or revision, review the manifest, definition and changes before confirming. Use the hash from that preview with the same workspace and request body.

```sh
plan_sha256=$(printf '%s\n' "$preview" | jq -er '.plan_sha256')
jq --arg sha "$plan_sha256" '. + {expected_plan_sha256: $sha}' \
  apps/api/examples/review-team.blueprint.json |
  curl --fail-with-body --silent --show-error \
    -H 'Content-Type: application/json' --data-binary @- "$endpoint"
```

A stale confirmation returns HTTP 409. Preview again and review the current changes. An identical definition returns its existing template ID. At this point you can select the saved template in Team or apply it through the corresponding API endpoint. The new team starts with unbound Agent profiles. Configure model access and tools using the workspace's own settings.

## Upgrades and retirement

Keep the definition name stable when submitting an updated package. A changed definition receives a new workspace template revision. Existing teams keep their settings until an administrator separately previews and applies a team update. Saved template revisions remain available for audit and use by administrators. Retire a package by discontinuing its use and removing any affected Agent access through the workspace's existing controls. The service records the native template revision and has no separate installation registry in Alpha.

## Tool extensions

The organization template schema does not take tool definitions. MCP registration and discovery use Tools & MCP in Workspace Settings. An execution extension requires a separate, versioned contract for input, output, destination, effect, grant, deadline and result size. See the [roadmap](ROADMAP.md) for execution support.
