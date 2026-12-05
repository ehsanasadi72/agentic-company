# M6 optional protocol decisions

Decision date: 2026-12-05. Status: development assessment recorded, conditional proof and acceptance remain open. No optional runtime is enabled by this document.

## E-OPT-01 — discovery and workload identity

Decision: defer external directory federation and SPIFFE/SPIRE deployment. Retain the native Workspace registry, immutable releases, scoped service principals and explicit reviewed grants as the source of truth. No concrete cross-installation discovery consumer or workload attestation requirement has been established in the current project scope. Do not treat metadata discovery as authority.

| Candidate | Potential benefit | Boundary and cost | Decision |
| --- | --- | --- | --- |
| OASF | Common skill/domain metadata and schema mapping for agents | A taxonomy describes capabilities, not authorization. Mapping must pin an exact approved release and omit private descriptions and internal identifiers. | Evaluate an export-only mapping once an approved peer is identified. |
| AGNTCY directory | Distributed discovery of published agent, MCP and Skill records | Additional directory lifecycle, publication consent, provenance, discovery trust and revocation latency. | No directory deployment or publication now. |
| SPIFFE/SPIRE | Attested workload identity and short-lived SVIDs across installations | Trust-domain design, workload registration, node/workload attestation, rotation, recovery and policy; an SVID authenticates a workload but cannot replace the native operation grant. | Retain separate OIDC service audience and scoped grants; evaluate only with an explicit workload-identity requirement. |

Conditional bounded proof: choose two isolated installations and a named read-only discovery scenario; pin the precise OASF/directory schema and client versions; generate one approved release mapping with stable metadata digest and no secrets; deny unsigned/stale/unreviewed records and cross-Workspace publication; demonstrate discovery followed by independently authorized exact native read. If workload attestation is required, use a separate sandbox trust domain with one explicitly registered workload; demonstrate short-lived credentials, wrong trust domain/workload/audience rejection, rotation/revocation and no new native grant. No remote endpoint or trust material has been provisioned. Codex owns live proof; implementation commitment requires the owner's concrete need and approved architecture.

References: https://docs.agntcy.org/dir/overview/ ; https://schema.oasf.outshift.com/ ; https://spiffe.io/docs/latest/spiffe-specs/spiffe_workload_api/ ; https://spiffe.io/docs/latest/spire-about/spire-concepts/ .

## E-OPT-02 — commerce and delegated payment

Decision: defer UCP/AP2. There is no explicitly authorized purchase, checkout, payment delegation or procurement scenario in this phase. The existing scoped staged draft-label/summary operation is not authority to buy, sell, charge, transfer funds or handle payment credentials.

UCP can describe merchant/platform capabilities and negotiated checkout interactions; AP2 binds user-approved mandates to constrained actions or specific checkout/payment transactions. These are complementary but neither protocol's discovery nor a tool response supplies user payment consent. A future design must name the merchant/business of record, shopping agent/platform, credential provider, payment processor/network and actual accountable human. Identify contract and legal jurisdiction, financial limits/currency, goods/quantity, tax/shipping/returns, data retention and applicable payment/privacy obligations with qualified review. Do not store raw card credentials; keep payment credentials with approved providers and independently validate mandate integrity, audience, transaction binding, expiry, revocation and receipts.

Conditional sandbox proof: a fictitious merchant and non-monetary test instrument only, with an approved exact cart, amount/currency, expiry and action scope; validate signed mandate/receipt binding, wrong merchant, changed amount/currency, duplicate request, expired/revoked mandate, declined payment, ambiguous outcome and explicit reconciliation; confirm no live payment or automatic retry and no bypass of native policy/human review. A user-approved use case and security/legal scope are prerequisites to selecting a pinned protocol version or writing an effect adapter. No sandbox credentials or payment authority have been supplied; no transaction has been performed. Codex owns evidence, not the development assessment.

References: https://ucp.dev/specification/overview/ ; https://ap2-protocol.org/ap2/agent_authorization/ ; https://ap2-protocol.org/ap2/payment_mandate/ .

## Acceptance boundary

The written assessments and explicit deferral decisions are source documentation. E-OPT-01 and E-OPT-02 are not accepted until their applicable prerequisite/evidence decisions are reviewed under the original program plan. Do not infer proof, general compatibility, or authorization from these assessments. Core workflows must not require either optional integration.
