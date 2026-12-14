# Security policy

## Scope and support

DevPilot is an early-stage local-first project. No security certification or production security guarantee is claimed. The current API is intended for a trusted local operator; it has no user authentication or multi-tenant authorization.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting feature for this repository when available. If it is not enabled, contact a maintainer through the repository's private GitHub contact channel. Do not publish live credentials or private source excerpts in a public issue. Please include affected version, impact, and a minimal reproduction that contains no real secrets.

## Current security boundaries

- Repository inspection is read-only, bounded by file count and file size, skips common generated directories and likely secret files, and does not follow symlinks.
- Ruff performs static parsing; the scanner never executes repository code.
- Test execution is restricted to fixed pytest invocations inside a Docker container with no network, a read-only repository mount, resource caps, dropped capabilities, and a non-root runner image. It is unavailable when Docker or the configured image is absent; DevPilot never falls back to running repository tests on the host.
- The Docker Compose stack does not expose a Docker socket, so its API cannot start the test sandbox. For local test execution, run the API directly in a trusted environment with access to Docker, after reviewing the security implications of Docker daemon access.
- The web/API bindings default to localhost. Do not expose the API to a network without adding authentication, authorization, TLS, rate limiting, and an operator-reviewed deployment policy.
- GitHub integration is read-only; write operations and PR publication are not implemented.
- Model requests are opt-in. Repository content and issue text are sent to the configured provider only when model analysis is requested; provider retention policies are outside DevPilot's control.
- Secret scanning is a small heuristic that redacts matched values; it is not a comprehensive secret detector.

Report and configuration data are stored in a local SQLite file. Protect that file and backups as repository metadata may be sensitive.
