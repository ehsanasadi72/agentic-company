# Ecosystem references and design decisions

Reviewed: 2026-11-30. Status: research, with the subsequent native-first product decision applied.

This record incorporates the user's requested reference products into the [redesign specification](REDESIGN.md). It records documented patterns and their implications for Agentic Company. It does not announce implemented integrations, select a replacement framework, or certify another product's reliability. The current [implementation record](IMPLEMENTATION.md) still distinguishes the static reference from production behavior.

## Accepted native-first decision

The user explicitly requires a complete platform with its own agents and execution lifecycle. Agentic Company owns agent identity, runtime, orchestration, permissions, context, delivery and review. The references below inform patterns; external agent runtimes are not implementation milestones or required dependencies. Optional model APIs and tool protocols can support the native platform. The [native implementation plan](../plan/README.md) supersedes the earlier adapter-first priority.

The original design-side research is preserved at [a91815f](https://github.com/ehsanasadi72/agentic-company/blob/a91815fffd0259341eccabc9c007e3706dfc2cb8/docs/design/ECOSYSTEM.md). Its earlier optional-runtime-adapter priority is superseded, not an additional implementation requirement. Where a future reviewed protocol adapter is justified, declare supported operations, session and artifact references, normalized events, usage and errors; distinguish start, resume, cancel, streaming and tool approval. Unsupported operations must be explicit, and switching runtimes must not imply session migration. Evaluate existing queue recovery before choosing any new execution dependency.

## Evidence and identity

The review used the primary repositories and documentation linked below. No referenced application was installed or exercised in this pass. Product descriptions, documented implementation and roadmap items are not interchangeable. Recheck version, deployment mode and supported capabilities before an implementation decision. Website appearance alone does not establish usability.

Several names are ambiguous. A verified repository establishes that a candidate exists; it does not establish that it is the exact product the user intended.

| User reference | Identified project or candidates | Treatment |
| --- | --- | --- |
| Hive mind / Buzz | [Block Buzz](https://github.com/block/buzz), with [buzz-app](https://github.com/block/buzz-app) for the desktop experience | Buzz describes itself as a hive-mind communication platform. Treat the phrase as possibly one reference; a separate HiveMind needs an exact link. |
| Captain Claw | [kstevica/captain-claw](https://github.com/kstevica/captain-claw), currently branded [Captain](https://captain-claw.com/) | Identified reference. |
| Hermes Agent | [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) | Identified reference. |
| OpenClaw | [openclaw/openclaw](https://github.com/openclaw/openclaw) | Identified reference. |
| NeoClaw | [jigarvarma2k20/neoclaw](https://github.com/jigarvarma2k20/neoclaw) and the distinct [NVIDIA NemoClaw](https://github.com/NVIDIA/NemoClaw) | Preserve both candidates until clarified; do not silently correct one name into the other. |
| Hatchet | [hatchet-dev/hatchet](https://github.com/hatchet-dev/hatchet) | Identified execution reference. |
| Agent Zero | [agent0ai/agent-zero](https://github.com/agent0ai/agent-zero) | Identified reference. |
| Agent OS | [Agno AgentOS](https://docs.agno.com/agent-os/control-plane) and [Builder Methods Agent OS](https://github.com/buildermethods/agent-os) | Distinct products: runtime/control plane versus coding standards/specification workflow. |
| Mission Control | [builderz-labs/mission-control](https://github.com/builderz-labs/mission-control) and [crshdn/mission-control](https://github.com/crshdn/mission-control) | Compare as separate candidates. The latter currently uses Autensa branding. |
| AgentSpace | [HKUDS/AgentSpace](https://github.com/HKUDS/AgentSpace) | Strong contextual candidate for this list; exact user intent remains open. |
| Ruflo | [ruvnet/ruflo](https://github.com/ruvnet/ruflo) | Identified reference. |
| Plan AI / Plane agent | [PlanAI](https://docs.getplanai.com/) and [Plane Agents](https://plane.so/agents) | Distinct candidates: graph workflow framework versus agents in project work. |

## Patterns worth evaluating

The middle column summarizes the cited primary material. The final column is our proposed adaptation, not a claim that the capability already exists here.

| Reference and source | Documented pattern | Proposed consequence for Agentic Company |
| --- | --- | --- |
| [Buzz overview](https://github.com/block/buzz/blob/main/README.md) and [app guide](https://github.com/block/buzz-app/blob/main/docs/buzz-help.md) | Humans and agents participate in shared conversations; work, sources and activity can remain in context. Agent identity and harness are separate concepts. | Add contextual collaboration to an existing work item. Mentions select a scoped participant; related outputs and decisions remain reachable from that work item. |
| [Captain taskboard](https://captain-claw.com/features/taskboard/) | Groups work by who owes the next action, explains classification, and distinguishes a completion claim from supporting records. | Home and Inbox lead with actionable work. Explain why an item needs the user and show its next action, actual result and evidence together. |
| [Captain flows](https://captain-claw.com/features/flows/) | Combines explicit workflow structure with agent judgement at selected steps. | Treat recurring work as a visible plan with triggers, bounded steps and recorded outcomes. Avoid creating a new user-facing language before the basic journey works. |
| [Hermes Bot Mode](https://hermes-agent.nousresearch.com/docs/user-guide/bot-mode) | Presents named specialists with stable conversation entry, routines and recorded activity. A connected gateway alone does not establish that a bot is working. | Team cards show role, owner, readiness and relevant work. Preserve a predictable conversation entry while keeping individual mission sessions scoped. |
| [Hermes skills](https://hermes-agent.nousresearch.com/docs/user-guide/features/skills) and [memory](https://hermes-agent.nousresearch.com/docs/user-guide/features/memory) | Makes reusable capabilities and agent context inspectable, with separate profiles. | Show skill source/version, assigned context and update effects. Team-level learning remains a versioned proposal with evaluation and an authorized decision. |
| [OpenClaw multi-agent routing](https://docs.openclaw.ai/concepts/multi-agent) | Separates agent workspaces, configuration and sessions, and routes channels to agents. A workspace directory alone is not a sandbox. | Apply scoped routing and session separation to the native agents. Keep identity, execution, workspace permissions and accepted outputs inside Agentic Company. |
| [NVIDIA NemoClaw overview](https://docs.nvidia.com/nemoclaw/user-guide/openclaw/about/overview) | Separates agent integration from sandbox policy, lifecycle and managed inference. Its documented scope is an early-preview stack for a trusted operator on one host. | If this is the intended reference, use it for runtime readiness and recovery design. A deployment experiment must not imply enterprise tenant isolation or universal adapter support. |
| [NeoClaw repository](https://github.com/jigarvarma2k20/neoclaw) | Describes a Go core with SQLite memory, model providers and CLI/Telegram interfaces. | Consider lightweight deployment as a design constraint. This review found insufficient material to use it as a strong dashboard benchmark. |
| [Hatchet durable execution](https://docs.hatchet.run/v1/durable-execution), [DAGs](https://docs.hatchet.run/v1/directed-acyclic-graphs) and [retries](https://docs.hatchet.run/v1/retry-policies) | Records execution checkpoints, models dependencies and provides retry controls. External effects require careful retry/idempotency handling. | Make recovery an explicit journey. Show the last successful step, waiting reason and safe continuation; preserve completed work. Keep a dependency graph optional. |
| [Agent Zero](https://github.com/agent0ai/agent-zero) | Places documents, browser and desktop in a Canvas beside chat; scopes project context and can resume the first request after provider setup. | Give actual deliverables the main work area and retain the original request through missing-prerequisite setup. A desktop environment is optional, not a prerequisite for every task. |
| [Agno AgentOS control plane](https://docs.agno.com/agent-os/control-plane) | Connects sessions, traces, knowledge, memory, approvals and schedules in one operational surface. | Provide a readable work timeline first and technical diagnostics on demand, with links to the same run and output. |
| [Builder Methods Agent OS](https://github.com/buildermethods/agent-os) | Supplies standards and specifications to coding agents. | Attach relevant standards and a small acceptance checklist to a mission. Avoid making a software specification mandatory for every type of work. |
| [Builderz Labs Mission Control](https://github.com/builderz-labs/mission-control) | Combines dispatch, runs, spending and review in a control plane; the project labels itself alpha and notes varying integration depth. | Connect ownership, execution, result and review. Keep technical operations secondary to the daily work surface. |
| [crshdn Mission Control](https://github.com/crshdn/mission-control) | Documents dependency-aware work, per-task conversations and recovery in its product automation workflow. | Keep task sessions scoped and make dependencies/recovery visible. Product-wide autonomous feature generation is a separate later experiment. |
| [HKUDS AgentSpace](https://github.com/HKUDS/AgentSpace) | Maintains digital employee identity across runtime bindings and normalizes sessions, results and diagnostics. Its roadmap retains stronger sessions, isolation and adapter work. | Keep stable native agent roles and scoped work sessions. Define explicit native capability contracts and inspectable results; do not require another agent runtime. |
| [Ruflo](https://github.com/ruvnet/ruflo) | Provides run inspection, activity, cost information and scoped console control. | Human controls and Assistant actions should use the same typed domain operations and produce inspectable records. A submitted action must not look completed before confirmation. |
| [PlanAI](https://docs.getplanai.com/) | Uses typed graph workflows with task lineage and monitoring. | Make upstream sources and downstream dependencies inspectable. A developer graph editor should be an optional diagnostic view. |
| [Plane Agents](https://plane.so/agents) and [agent lifecycle](https://developers.plane.so/dev-tools/agents/overview) | Defines responsibilities, playbooks, triggers and context; agents can participate in work-item conversations. | Delegate from the task or mission itself. Explain setup through responsibility, method, trigger and allowed access. |

[Paperclip](https://github.com/paperclipai/paperclip), already in the comparison set, remains useful for organization, goal alignment, budgets and heterogeneous agent runtimes. These references serve different jobs; their feature counts should not be combined into a product requirement.

## Product decisions informed by this review

### 1. Connect discussion, work and deliverables

Evolve Mission detail into a shared working surface. Keep the brief, assigned people/agents, plan, discussion, output versions, evidence and decisions connected to the same durable work identity. When a draft is ready, the draft leads; during execution, the current step and next dependency lead. Conversation remains available without hiding the result inside a long transcript.

Preserve the existing navigation for the first migration. This is a richer Mission/detail composition, not another top-level destination. Any future standalone channel system needs its own demand, scoping and retention justification.

### 2. Organize daily attention by the next useful action

Home should answer: What needs me? What is progressing? What is blocked? What can I inspect now? Derive these views from authorized records and explain the reason an item appears. Preserve existing task, run, review and QA states underneath. Do not relabel reported completion as verified delivery.

Show a specific action beside the relevant object: review this revision, answer this question, supply this source, or inspect this failure. A count is useful only when its scope and freshness are known.

### 3. Make specialists understandable before exposing runtime details

An agent's default presentation should state its role, accountable owner, relevant capabilities, allowed context and action-specific readiness. Offer a consistent way to speak with the specialist, inspect its work and adjust its configuration. Technical settings expose runtime, model, tools, sessions and spending limits as needed.

Stable identity does not mean sharing one conversation or memory across every project. Work sessions and retrieval remain scoped; unrelated private material must not leak through a convenient global chat.

### 4. Own the native execution lifecycle

The platform runs its own agents. Extend the existing durable workers, bounded native tool loop, policy, budget reservation and scoped context. Make supported start, stop, recovery, event and output behavior explicit. Model-provider configuration remains separate from agent business identity.

Use the reference products to evaluate recovery, diagnostics and interaction patterns. A tool protocol or optional external service must not become the mandatory owner of work, memory, permissions, outputs or reviews. A cancel request remains distinct from confirmed cancellation. Existing runtime and storage libraries may be retained without surrendering product ownership.

### 5. Make failure and recovery part of the main design

Show a meaningful waiting reason, the last successful step, the affected output and the next available action. Distinguish missing setup, unavailable worker, rejected access, retryable read failure and an external effect with unknown outcome.

Resume or retry only when the backend can safely support it. Reconcile ambiguous external outcomes before repeating an effect. Reviewing a recorded run is separate from re-executing it. Preserve the user's goal, attachments, selected sources and draft across setup and recovery.

### 6. Keep the everyday interface small and progressive

The default view serves starting work, following it and reviewing its result. Dependency graphs, detailed traces, raw tool receipts, runtime configuration and spending breakdowns open in context. A laptop layout should retain a useful central work area when a secondary panel collapses.

Visual confidence should come from readable hierarchy, useful density, high-quality typography, consistent actions and real work on screen. Avoid decorative activity, fake percentage progress or an animated organization chart that implies execution. Validate populated and failure states as carefully as empty screens.

### 7. Turn repeated successful work into inspectable routines

After the initial execution/review loop is reliable, let users save a reviewed process as a routine with an explicit owner, trigger, input scope, budget and stop condition. Show every run as ordinary work with outputs and decisions. Skill improvements should link a proposed change to the original evidence and a comparison evaluation; they must not expand permissions through generated instructions.

## Priority and proof

| Priority | Deliverable | Evidence required before expanding scope |
| --- | --- | --- |
| First | Production Home, Team and Mission improvements that connect next actions, specialists and real outputs | Users can find the starting action, explain current state, inspect the right output and return to their work without lost context. |
| First | One real request-to-review vertical journey using the current supported runtime | Goal, sources, plan, owner, execution records, artifact revision and scoped decision remain connected. Include a missing prerequisite and a failed step. |
| Next | Complete the native run-to-delivery loop and bounded native tools | Scoped native execution, durable recovery, real output revisions, usage records and exact-evidence review. |
| Next | Execution recovery and recurring work | Worker interruption does not silently lose accepted work; retry does not duplicate an external effect; stop/pause semantics match actual support. |
| Later | Richer graphs, shared skill evaluation, broader integrations and organization views | Demonstrated user demand and measurable improvement to task completion, inspection or recovery. |

### Shared evaluation scenario

Use the synthetic preview-release scenario already in the reference. Ask for a release brief from two versioned sources. Let a researcher prepare evidence and a writer draft the output, with a human reviewing the specific revision. Preserve manual completion where model execution is unavailable.

Exercise these cases through the normal interface:

1. A first-time user enters the goal before a model is configured; the request survives the setup detour.
2. The user can identify the responsible specialist and the sources it may use.
3. Work progresses through actual recorded states; a dependency wait is understandable.
4. An output opens as a real artifact with its revision and source references.
5. A reviewer requests a change, then receives a new revision without overwriting the old decision.
6. A worker or provider fails; the user sees what completed and what continuation is supported.
7. A task with an ambiguous external result offers reconciliation before repeated execution.
8. Keyboard, browser Back, laptop width, narrow layout and mixed-direction content retain useful context.

Record task completion, wrong turns, help needed, time to locate the deliverable and recovery success. Separate provider waiting time from interface comprehension. Compare before and after with the same fixtures; do not invent usability scores from screenshots.

## How to extend the reference set

Add a new tool when it supplies a concrete pattern or evidence relevant to one of these journeys. Record its exact owner/repository, primary source, reviewed version or date, claimed versus observed behavior, applicable product decision and validation needed. Confirm ambiguous names before a tool-specific integration commitment.

For direct code, asset or dependency reuse, review license compatibility and maintenance requirements separately. Visual inspiration does not require adopting a runtime, transport, identity system or deployment topology.
