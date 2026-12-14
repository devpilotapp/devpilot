# Changelog

## 0.1.0 — Initial MVP

- Added local project and repository registration, bounded repository inventory, dependency/language/framework detection, and Python import relationships.
- Added Ruff static analysis with explicit unavailable/error states and persisted analysis evidence.
- Added ten distinct, bounded agent roles for inventory, retrieval, hypothesis planning, patch safety, security triage, review, docs, and verification.
- Added read-only GitHub repository/issues/pull request retrieval and an optional OpenAI-compatible model gateway.
- Added Docker-only, network-disabled pytest execution with no host fallback; availability depends on a working Docker engine and prebuilt runner image.
- Added React dashboard, SQLite persistence, docs, issue templates, and GitHub Actions CI.
