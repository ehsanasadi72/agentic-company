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

Write public interface copy, examples, documentation, comments, pull requests and commit messages in English. Keep media captions in English. The repository language check detects Arabic-script text in tracked source and commit messages.

Use fictional workspaces and reserved example domains in examples and fixtures. Read installation-specific URLs, identifiers and credentials from operator configuration. Review every commit in a pull request for private records, backups, screenshots and credentials. Follow [SECURITY.md](SECURITY.md) for vulnerabilities. Contributions are offered under the project license.
