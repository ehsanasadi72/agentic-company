# Native registries, gateways and protocol interoperability

Status: proposed scope expansion, 2026-12-01. Source checkpoint: e3c2dc2d32a0296949447c9f9799a9fc46f77ad9. See [workspace version control](WORKSPACE_VERSION_CONTROL.md) and [extension roadmap](ECOSYSTEM_EXTENSION.md). Protocols expose native capabilities; no other agent platform is needed to run the company.

## Current source and target

The current native tool registry, scoped grants/receipts, Skill revisions, Agent profiles, model profiles, Blueprint templates and MCP catalog discovery are starting points. MCP is currently stateless approved HTTPS discovery; TOOL-04 plans one bounded read invocation. Do not imply a native MCP server, general gateway, A2A, ACP or registry federation exists. Reuse the native action and delivery services, not duplicate state.

Separate discovery metadata, immutable package bytes/definitions, installation/binding, authorization, execution and live health. A catalog entry is not a trusted binary or a grant. A runtime adapter must not become the authority for task state, permissions, context or cost.

## Registry layer

| Kind | First-party product |
| --- | --- |
| Agent | Stable native identity, published release/Agent Card projection, capabilities, ownership, access, availability and configuration compatibility |
| Skill | Existing revision/activation history, Agent Skills import/export, assets, license/provenance, dependency lock, evaluated releases |
| Prompt / workflow / blueprint | Typed editable definitions, reusable versions, import, upgrade preview and impact graph |
| Tool | Typed native capability, schema/digest, effect, limits, trust policy, allowed grants and execution receipts |
| MCP | Private registry and curated upstream metadata, installed server configuration, exact catalog snapshots, schema drift and enabled state |
| Model | Existing provider/model profiles, versions and capability/budget checks; no embedded credential |
| Evaluation | Versioned suites, fixtures, rubrics, results and compatibility |
| Connector / package | Native integration manifest; isolated installation, version/digest, dependency/provenance and local policy |

Use common listing/version/reference/visibility conventions but typed owners. Private package publishing is explicit and scoped; importing a published package creates a local candidate, not an enabled tool. Registry browse never executes installation commands. [Agent Skills specification](https://agentskills.io/specification) uses SKILL.md and optional files; its allowed-tools metadata is not authority in our system. Bound manifest/asset extraction and load only selected approved instructions. Review executable scripts separately, run only in a defined isolated execution profile. [Official MCP Registry](https://modelcontextprotocol.io/registry/about) provides public discovery metadata and points to packages/endpoints; compatible private registries are possible. Use its reviewed API for optional metadata import, not as package trust or a hard dependency.

## Protocol roles and user-visible features

| Protocol | Our role and concrete feature | First milestone |
| --- | --- | --- |
| MCP | Client for authorized external tools; server exports selected native tools/resources/prompts; private gateway/vMCP per workspace or project | Native read first, outbound client then inbound server, then virtual aggregation |
| A2A | Server publishes an opted-in native Agent or team via an Agent Card; accepts bounded work and returns task status and artifacts; optional client integrates another installation or approved external peer | Server with deterministic two-installation test before optional client |
| ACP (Agent Client Protocol) | Native coding agent can be selected in a compatible IDE; scoped session, prompt, progress, approved file/terminal boundary | One client, one constrained coding scenario; no imported arbitrary IDE authority |
| AG-UI | Event adapter for live conversation/run/approval/output interaction; reuse native event cursors and controls | Authorized streaming/reconnect then one interoperability client |
| A2UI | Optional declarative generated forms/cards in conversation or review; rendering uses allowlisted components and server validated actions | Read-only preview before explicit actionable forms |
| OASF / AGNTCY | Optional discovery/metadata interoperability for exported agent capability descriptions; evaluate against Agent Card and actual needs | Metadata adapter only if compatibility demonstrated |
| Agent Skills | Portable skills with exact version and validated assets | Native package lifecycle before executable import |
| OpenAPI | Import an explicitly selected operation into native tool registry and export supported API descriptions | Read-only schema/operation preview and explicit grant |
| CloudEvents | Normalized inbound/outbound event envelope for routine triggers, not replacement for native durable occurrence state | Signed deduplicated event intake; native outbox |
| OpenTelemetry | Correlation of task/run/tool/model latency, usage and errors; first-party AgentOps view, optional external sinks | OPS-05 native trace correlation; sensitive payload disabled |
| OAuth 2.0 / OIDC | Identity, audience-bound access, user authorization, service credentials | Keycloak integration and native policy enforcement |
| SPIFFE/SPIRE | Optional stronger workload identity for larger private clusters | Only if deployment evidence warrants it |
| UCP / AP2 | Optional commerce discovery/checkout and payment authorization evidence for future sales/procurement workflows | Deferred until explicit commerce use case, merchant/authority/legal/security review |

The ambiguous phrase "UCV" is not resolved to a protocol. UCP here is a conditional interpretation (Universal Commerce Protocol), not a claim that the user meant it. Keep IBM/BeeAI Agent Communication Protocol distinct from Agent Client Protocol; investigate A2A lineage and compatibility rather than implementing a duplicate legacy communication stack by default.

Reference specifications: [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization), [A2A](https://a2a-protocol.org/latest/specification/agent-card/), [ACP](https://agentclientprotocol.com/get-started/introduction), [AG-UI](https://docs.ag-ui.com/introduction), [UCP](https://ucp.dev/specification/overview/), [AP2](https://ap2-protocol.org/ap2/specification/). These are research references, not conformance claims. Pin the exact stable protocol revision and supported feature/transport matrix at implementation; do not target preview by default.

## Native MCP gateway

Start with existing discovery and TOOL-04. Add protocol negotiation, bounded validated request/response, pinned server/catalog/schema/grant versions, transport lifecycle and explicit credential scope. Support remote Streamable HTTP first; any local stdio process or legacy transport requires separate sandbox, lifecycle, package provenance, resource limits and review. Use the current native receipt, budget and effect contracts. Read-only classification comes from local reviewed policy, not a server annotation.

Inbound native MCP server exposes selected read capabilities (authorized work status, published skill descriptions, approved knowledge or output references). Later expose a tightly scoped staging operation, e.g. propose a task/change request, not automatic activation or approval. Keep tool/resource/prompt discovery filtered by caller; never expose an arbitrary SQL/terminal/admin API. Use protected-resource metadata, protocol-compliant authorization discovery and target audience verification. Outbound calls use a distinct approved credential or explicit configured exchange for the downstream resource; never forward a bearer token intended for our API to arbitrary servers. Bind sessions to principal/workspace/audience/version; reauthorize each operation and invalidate on revocation.

Virtual MCP servers aggregate selected native/remote tools by namespace and exact release, with conflict detection, method and schema allowlist, tenant-scoped rate limits, egress/SSRF/redirect protection, response size/timeouts, audit redaction and safe result handling. Publish endpoint and supported capability matrix; optional registry federation publishes only approved metadata. Health checks are bounded and non-executing; discovery/readiness does not prove execution. Writes require target-specific permission/approval, durable intent and unknown-outcome reconciliation. No blind retry or generic wildcard access. No mandatory ContextForge or OBOT installation.

## Native A2A gateway

Map authenticated caller and published native Agent release to an existing scoped work/run; use native admission, budget, permission and output lifecycle. Agent Card is a projection of actual supported capabilities and versions, not a grant. Public metadata is opt-in and sanitized; private details require authorization. Use stable scoped mappings for external task/context IDs; duplicate requests cannot create duplicate work. Translate protocol messages/status/artifact refs without claiming completion from a remote status alone; ensure artifact authorization, cancellation and reconnection behavior. Never allow peer metadata or message text to override local policy or impersonate a human. For optional A2A client use reviewed peer/trust/endpoint registration, credential audience, egress and explicit external work delegation limits; internal agents still use native orchestration. A peer artifact is untrusted until inspected. Demonstrate two independent native installations before advertising federation; exact protocol conformance and negative cases are required.

## Native ACP and UI interoperability

Build an ACP adapter on the native software-agent family. Scope the working tree, project, release, session, tool permission and approval to the authorized caller; no inherited access to all client files or shell. Surface the native proposal/diff and actual QA receipts in IDE, not a second coding runtime. Support cancellation and permission requests only where implemented. Prefer a single stable supported client/version and a loopback fixture first.

AG-UI adapter maps existing native event projection to versioned typed messages, streaming and user requests. Reconnect deduplicates cursors; auth changes retire streams; no hidden chain-of-thought or raw credential exposure. A2UI/other generated UI must use bounded declarative allowlisted components, safe rendering, exact action IDs and normal server auth; no arbitrary HTML/JS or model-generated authorization. Use native Inbox and version-bound approval.

## Security and operations

All protocol adapters use current identity, native authorization, release pins, per-action readiness and exact admission. Compatibility tests include handshake, version negotiation, schema drift, tenant cross-read, wrong issuer/audience, revoked membership/grant, stale session, duplicate request, cancellation, timeout, malformed payload, egress, late result and unknown effect. Evidence is split by deterministic mock, real protocol peer, real IdP and live provider. No conformance label without an explicit passing matrix. Export/share is separate from discovery, and all newly advertised endpoints require the normal route-policy registry and audit.
