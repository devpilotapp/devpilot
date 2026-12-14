# Contributing to DevPilot

Thanks for helping improve DevPilot. The project is early-stage; small, reviewable changes are easiest to validate.

## Development setup

- Python 3.12 and Node.js 24 are supported for the current MVP.
- Install Python dependencies with `uv sync --extra dev`.
- Install web dependencies with `cd apps/web && npm ci`.
- Run backend checks with `uv run ruff check packages/core tests`, `uv run ruff format --check packages/core tests`, and `uv run pytest`.
- Verify the UI with `cd apps/web && npm run build`.

## Pull requests

Open an issue for a substantial design change first. Include the motivation, behavior change, tests actually run, and remaining limitations. Do not include credentials, customer code, or private repository contents in commits or logs. Add tests for changed behavior and update the relevant docs. Avoid broad formatting-only changes.

## Security reports
Do not open a public issue containing a live secret or an exploitable vulnerability. Follow [SECURITY.md](SECURITY.md).

## License
By contributing, you agree that your contribution is provided under the repository's MIT License. You retain copyright in your contribution.
