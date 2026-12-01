# Contributing

Open an issue with the use case, expected behavior, and reproduction details. Use synthetic data if the issue involves a workspace or model. For changes to a permission boundary, data migration, or external action, include the design and its failure cases in the issue.

## Development

Python 3.12 and Node.js 24 are the recommended development versions.

```bash
make setup
make test
make check
```

Some PostgreSQL, OIDC, and Docker acceptance tests require dedicated fixtures and skip without them. Keep each change focused. Add a regression test for changed behavior and mention the exact checks that ran in your pull request. Apply database schema changes through Alembic.

## Branch and pull request workflow

Use develop as the integration branch. Create a focused branch from the current develop head, describe the exact behavior and acceptance checks, and open a PR targeting develop. Do not branch from an old feature/recovery/design ref or merge develop wholesale into main. Keep main for reviewed releases. Preserve history, avoid force-pushes, and report exact test execution and skip counts.

## UI and UX changes

Start with [DESIGN.md](DESIGN.md) and the relevant workflow in [AGENTS.md](AGENTS.md). For coding tools with manual context, attach the design guide and the matching `SKILL.md` to your request. Include the affected route, what the operator is trying to do, and the behavior that would show the change works.

Check the actual journey in a Local or fixture-backed preview. The [sample workspace guide](docs/WORKSPACE.md) has two synthetic projects for testing work and review. Use `/?ux1-sheet` in the local app to inspect shared components and their states.

## Public content

Write public interface copy, examples, documentation, comments, pull requests and commit messages in English. Keep media captions in English. The repository language check detects Arabic-script text in tracked source and commit messages.

Use fictional workspaces and reserved example domains in examples and fixtures. Read installation-specific URLs, identifiers and credentials from operator configuration. Review every commit in a pull request for private records, backups, screenshots and credentials. Follow [SECURITY.md](SECURITY.md) for vulnerabilities. Contributions are offered under the project license.
