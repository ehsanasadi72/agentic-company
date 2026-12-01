# Run a company with AI agents

Agentic Company gives your team a shared place to assign work, track what is blocked, and review the result. Organize agents, projects, tasks and knowledge in a workspace you host.

<div class="product-start">
  <a class="product-primary" href="DEPLOYMENT/">Start with the demo</a>
  <a href="https://github.com/ehsanasadi72/agentic-company">View source on GitHub</a>
</div>

## Try a workshop project

Open a draft invitation, record a review, and watch the follow-up become available. The workshop uses fictional data, runs locally, and needs no model key.

![Work Board in the workshop sample. The invitation review appears under To do and the final invitation is waiting for its prerequisite.](assets/workshop-board.webp)

<details class="workshop-tour">
  <summary>Watch the 50-second tour</summary>
  <video controls preload="none" poster="assets/workshop-board.webp" aria-label="Workshop walkthrough with on-screen captions">
    <source src="assets/workshop-demo.mp4" type="video/mp4">
  </video>
</details>

[Follow the sample from draft to review](WORKSPACE.md) · [See the mobile layout](assets/workshop-mobile.webp)

## Alpha scope

- **Available in Local.** Workspaces, Projects, tasks with owners and prerequisites, and versioned Knowledge. The sample runs without a model key.
- **Requires configuration.** Assistant replies and agent consultations use an assigned model profile with capacity, pricing, and workspace budget.
- **Experimental.** Network installations with OIDC and workspace administration, and discovery of approved MCP servers.
- **Planned.** Invoking remote MCP tools from an agent run and installing third-party plugins. [Public readiness](PUBLIC_READINESS.md)

The application and its database run on your host. This site serves the installation and operating guides.

## Product direction

[Explore the capability inventory](FEATURES.md) for the distinction between the published alpha, active development and planned product.

![Target platform architecture](assets/program-architecture.svg)

The [unified roadmap](plan/PROGRAM_ROADMAP.md) describes the native-first target, including contract-bound delivery, versioned workspaces, registries, governance, and optional protocol interoperability. These planned capabilities are distinct from the alpha scope above.

![Target product roadmap](assets/program-roadmap.svg)

[Architecture](ARCHITECTURE.md) · [Program roadmap](plan/PROGRAM_ROADMAP.md) · [Development integration](plan/INTEGRATION.md)
