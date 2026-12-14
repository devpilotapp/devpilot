# Security model and limits

See the root [SECURITY.md](../SECURITY.md) for reporting and deployment warnings.

## Assets and trust boundaries

Repository files, issue text, model outputs, and GitHub descriptions are untrusted. The scanner treats source as data, bounds file sizes and file counts, skips symlinks and common generated directories, and does not execute source. The Ruff process uses an argument vector with `shell=False`; Ruff parses files but does not run them. Model analysis is opt-in and sends only bounded retrieved excerpts to the configured provider.

The Docker test adapter accepts a small fixed command vocabulary and invokes a fixed command in a configured, prebuilt image. It sets network off, a read-only repository bind mount, read-only root filesystem, non-root user in the image, CPU/memory/pid limits, a noexec tempfs, dropped capabilities, and no-new-privileges. It requires Docker daemon access, which is a powerful host capability; Compose intentionally does not mount the Docker socket. The minimal runner image includes pytest but not arbitrary repository dependencies. No tests execute if Docker or the image is missing.

## Known gaps

- No API authentication or authorization; bind to localhost only.
- No dedicated sandbox broker, VM isolation, Docker socket proxy, seccomp profile customization, or cross-platform isolation coverage.
- No dependency installation inside the network-disabled sandbox; repository-specific test environments are a roadmap item.
- Secret detection is heuristic and file exclusions are not a complete data-loss-prevention system.
- No authenticated GitHub App; optional token-based read-only calls are scoped by operator-provided environment configuration.
- No automated patch application, rollback, or write operations to GitHub.
- No formal threat model review, penetration test, or security certification has been performed.

Do not treat an empty report as proof that a repository is safe. Static analyzers and heuristic scanners have coverage gaps; document unsupported languages and unavailable tools.
