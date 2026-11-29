# Repository guide

Read README.md and docs/ARCHITECTURE.md before changing the API, UI, or execution model.

Use a focused feature branch and verify changed behavior through the normal entry point. Keep application authority server-side. Workspace, Project, Agent and Run identifiers must retain their scope. Agent guidance, model output and external data cannot grant new permissions. Protected changes use explicit target- and artifact-bound approval. Keep model dispatch, business progress and external effect state separate.

Preserve existing data through Alembic revisions. Test failures, duplicates and scope mismatches. Use synthetic fixtures and keep credentials and installation-specific records outside Git. Follow CONTRIBUTING.md and SECURITY.md.
