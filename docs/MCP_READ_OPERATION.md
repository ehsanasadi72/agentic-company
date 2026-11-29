# A scoped MCP read operation

This design proposes one read operation for a future implementation. The Alpha catalog stores a discovery snapshot. The first connector should be demonstrated in a workspace with a reproducible need, using a synthetic service before enabling a real endpoint.

## Request and authorization

The Agent submits an internal tool proposal containing a catalog registration, tool name and typed input. The host supplies the authenticated workspace, Run and Agent identities and the Run's project scope. A grant binds those IDs to an approved HTTPS endpoint, pinned catalog hash, tool name, schema version, effect and optional resource scope. For a reference issue reader, that scope is one repository and the typed input is a positive issue number bounded by the connector's schema.

Only a reviewed read capability can be granted. A server's description or annotations are untrusted input. The host validates arguments and enforces the grant before scheduling. The Worker rechecks registration state, destination, active grant, version and remaining budget before sending. Deadline, call count and response size are bounded per Run. Private connection credentials, when supported, reside in a separate secret store that the Agent cannot read.

## Dispatch and evidence

Use the existing Run and tool receipt mechanisms for scheduling and audit. Pin the tool call to the selected grant and catalog revision. Recheck egress and DNS policy before connection. Parse the bounded result on the host against an approved response schema and retain only permitted fields. Record the Run, tool, grant revision, catalog hash, status, timing and sanitized evidence in the workspace. Unavailable and malformed responses need a visible reason. A revoked grant or catalog change blocks a new call and prevents a late result from entering the model context.

The first acceptance run should prove that input is restricted by the Agent's grant, a second project cannot reuse the grant, a revoked grant blocks dispatch, a changed catalog invalidates a queued proposal, and timeouts and malformed responses leave evidence without an automatic retry. The demonstration takes place with a disposable workspace and a read-only mock resource. The live endpoint and any credentials are configured separately. [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
