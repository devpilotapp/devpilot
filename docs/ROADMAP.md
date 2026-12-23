# Roadmap

## Shipped in the 0.1 MVP

- Local projects/repository registration, bounded file inventory with root/nested `.gitignore` support, language/framework/dependency detection, basic Python import relationships, Ruff analysis, SQLite persistence, responsive dashboard, and OpenAPI docs.
- Ten distinct bounded agent roles, deterministic lexical issue retrieval, hypothesis/test planning, and patch-path safety validation.
- Read-only GitHub metadata/issues/PRs; opt-in OpenAI-compatible model gateway; Docker-only pytest adapter with no host fallback.
- Bounded quality insights for code metrics, Python complexity, backlog markers, dependency constraints, and heuristic credential patterns with redacted values; partial coverage is explicit.
- Filterable persisted findings and deterministic comparison of the latest two saved analyses, surfaced in the responsive dashboard.
- CI workflow, docs, templates, license, and starter tests.

## Next priorities

1. Add authentication, authorization, project ownership, request IDs, rate limiting, migration tooling, and explicit API access policy before any remote deployment.
2. Introduce a sandbox broker with ephemeral workspaces and defensible Docker/VM isolation; add controlled dependency preparation and test result parsing. Preserve network-off defaults and make daemon access an explicit operator decision.
3. Add frontend component, accessibility, and browser end-to-end tests; exercise error/loading/progress flows with a real local API.
4. Add language-specific semantic indexes (Tree-sitter where useful), incremental invalidation, configurable ignore-rule overrides, and robust large-repository streaming.
5. Add reproducible issue reproduction with real test execution, retained logs, confidence states, and regression-test proposal review.
6. Add non-applying patch generation, diff validation, rollback/worktree support, and evidence-based repair verification; require approval before file mutation.
7. Add native/provider-specific model adapters (Anthropic, Gemini, Ollama discovery), token/cost tracking where available, retries/timeouts, and model privacy controls.
8. Expand security checks with version-pinned Semgrep/Gitleaks/Trivy integrations, license-aware rule packaging, and redacted SARIF reports.
9. Add GitHub App or fine-grained token authentication, changed-file analysis, status-check publication, and optional PR review/creation gated by explicit approvals.
10. Introduce schema migrations and evaluate PostgreSQL/queue separation only after measured concurrency needs justify it.

## Release gates

- Threat model and authenticated authorization design reviewed.
- Reproducible clean install and Compose setup verified on supported OSes.
- Backend/API/frontend/e2e tests run with results recorded.
- Sandbox security tests and abuse cases exercised on supported Docker versions.
- Dependency/SBOM/license review and vulnerability scan completed.
- No feature called verified without real execution evidence.
