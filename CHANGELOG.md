# Changelog

## Unreleased

- Restrict cleartext model-provider requests to exact loopback hosts and reject credential-bearing or malformed provider URLs.
- Report when large-repository file manifests are capped and expose partial Ruff coverage in the dashboard.
- Discover Ruff from the active Python environment when its executable is not on `PATH`, and align test-route documentation with OpenAPI.
- Preserve non-lint Ruff process failures as error states instead of reporting an apparently completed analysis.

## 0.1.0 — Initial MVP

- Added local project and repository registration, bounded repository inventory, dependency/language/framework detection, and Python import relationships.
- Added Ruff static analysis with explicit unavailable/error states and persisted analysis evidence.
- Added ten distinct, bounded agent roles for inventory, retrieval, hypothesis planning, patch safety, security triage, review, docs, and verification.
- Added read-only GitHub repository/issues/pull request retrieval and an optional OpenAI-compatible model gateway.
- Added Docker-only, network-disabled pytest execution with no host fallback; availability depends on a working Docker engine and prebuilt runner image.
- Added React dashboard, SQLite persistence, docs, issue templates, and GitHub Actions CI.
