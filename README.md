# DevPilot

**Open-source, model-agnostic software engineering tools grounded in repository evidence.**

DevPilot is a local-first MVP for inspecting a codebase, running deterministic static checks, investigating issues with traceable source matches, and keeping analysis results. The core inventory works without an AI provider. It aims to help developers understand, debug, test, and improve software without pretending a guess is a verified fix.

> **Status:** early MVP (`0.1.0`). The repository intelligence and analysis path is implemented; autonomous patch application, full multi-user authorization, broad language parsers, PR review publishing, and production deployment controls are not implemented. The web app is one dashboard, not the full set of feature-specific pages in the specification. See the [roadmap](docs/ROADMAP.md) and [limitations](docs/SECURITY.md).

## What works today

- Create local projects and register repository directories through a versioned REST API.
- Inventory bounded file trees, identify common languages/framework markers, read dependency manifests, and extract basic Python import relationships. Root and nested `.gitignore` files are honored, including negated patterns; built-in generated-directory and secret-file exclusions remain in force.
- Run Ruff on Python files using an isolated, explicit `E4/E7/E9/F4–F8` ruleset and store results with tool status and execution evidence. A missing Ruff installation is reported as `unavailable`, never as a clean scan.
- Distinguish the total scan count from the bounded 2,000-path file manifest; Ruff reports when its Python input scope may be partial.
- Produce bounded code-quality insights from up to 1,000 inventoried source files and 20 MiB: line metrics, Python function/class counts, estimated high-complexity hotspots, TODO/FIXME/HACK/XXX markers, and dependency constraint summaries. Coverage is explicitly marked `partial` when limits, unreadable files, oversized files, or Python parse errors prevent a complete pass.
- Detect selected credential-like patterns without returning matched values. Findings include only rule, location, severity, and a redaction notice; these are heuristic signals, not proof that a secret is active.
- Filter saved findings by category or severity, and compare the latest two saved scans for file, language, dependency, lint, quality-finding, and code-metric changes.
- Inspect a bug report using lexical source retrieval and produce reproduction/test plans explicitly labeled as hypotheses or plans.
- Expose ten separately implemented agent roles with distinct, testable responsibilities.
- Fetch public GitHub repository metadata, open issues, and open pull requests through read-only REST calls. `GITHUB_TOKEN` is optional for private repositories or higher API limits.
- Optionally call one OpenAI-compatible chat endpoint (including a compatible local provider) when the operator explicitly enables model analysis.
- Offer a strictly allowlisted pytest runner that uses Docker with no network, read-only repository mounts, resource limits, dropped capabilities, and no host fallback.
- Use a responsive React dashboard to create projects, connect a directory, run analyses, inspect quality/security/backlog signals, compare recent scans, and revisit saved results.

The current implementation uses SQLite for a single local workspace. It has no user accounts or multi-tenant authorization.

## Architecture

```mermaid
flowchart LR
  UI[React + TypeScript UI] --> API[FastAPI /api/v1]
  API --> DB[(SQLite: projects, repositories, analyses, test runs, audit events)]
  API --> Scanner[Bounded read-only scanner]
  Scanner --> Ruff[Ruff static analysis]
  API --> Agents[Distinct typed agent roles]
  API --> GH[Read-only GitHub REST adapter]
  API --> Model[Optional OpenAI-compatible gateway]
  API --> Sandbox[Docker-only pytest runner]
```

The current implementation deliberately avoids loading whole repositories into a model context. Lexical issue retrieval operates on bounded tracked text files. Tree-sitter-based symbol indexing, richer language graphing, and durable multi-agent orchestration are roadmap items. Design choices and source-backed comparisons are in [Architecture](docs/ARCHITECTURE.md), [Research](docs/RESEARCH.md), and [Competitive analysis](docs/COMPETITIVE_ANALYSIS.md).

## Requirements

- Python 3.12 (supported range 3.12–3.13), `uv`, Node.js 24 and npm for the web app.
- Docker Engine is required only for isolated pytest execution. The API never runs repository tests directly on the host.

## Quick start (local development)

```bash
mkdir -p repositories
uv sync --extra dev
uv run uvicorn devpilot.api.main:app --reload --app-dir packages/core
```

In a second terminal:

```bash
cd apps/web
npm ci
npm run dev
```

Open <http://localhost:5173>. The API is at <http://localhost:8000>; interactive OpenAPI docs are at <http://localhost:8000/docs>. Create a project, register an absolute path inside `./repositories` (the default allowed root), then select **Analyze**. Set `DEVPILOT_ALLOWED_REPOSITORY_ROOTS` to a comma-separated list to use other directories. The dashboard proxies API requests through its own origin in both development and Docker Compose.

## Docker Compose

Place repositories inside `./repositories/` or point `DEVPILOT_REPOSITORIES_PATH` to a host directory. In that directory the API sees paths under `/repos`.

```bash
mkdir -p repositories
# copy or clone a project into repositories/ using your normal trusted workflow
docker compose up --build
```

Open <http://localhost:5173>. Both HTTP ports are bound to loopback. The Compose API deliberately does **not** mount the host Docker socket, so its test-runner endpoint reports unavailable; it will not run code on the host. To use the isolated runner, run the API directly in a trusted local environment that can access Docker, build the runner image below, and register a repository path visible to that API process. Docker daemon access is powerful and should only be granted to a trusted operator.

Build the fixed test image:

```bash
docker build -t devpilot/test-runner:py312-v0.1.0 -f docker/sandbox.Dockerfile .
```

The built-in runner accepts only `python -m pytest`, `python -m pytest -q`, `pytest`, or `pytest -q`; the container always runs the fixed `python -m pytest -q` invocation. It uses no network, a read-only repository mount, a non-root image user, a read-only root filesystem, dropped Linux capabilities, and CPU/memory/process/time limits. Test dependencies must already exist in the image; the minimal image includes pytest only. This design cannot guarantee safety against every container/kernel vulnerability.

## Configuration

Copy `.env.example` to `.env` for local configuration; `.env` is ignored by Git.

| Variable | Purpose |
| --- | --- |
| `DEVPILOT_DB_PATH` | SQLite database location |
| `DEVPILOT_MAX_FILES` | Maximum files visited (bounded to 100,000) |
| `DEVPILOT_MAX_FILE_BYTES` | Per-file size limit (bounded to 5 MiB) |
| `DEVPILOT_ANALYSIS_TIMEOUT_SECONDS` | Ruff time limit |
| `DEVPILOT_SANDBOX_IMAGE` | Prebuilt isolated pytest image name |
| `DEVPILOT_ALLOWED_ORIGINS` | Comma-separated browser origins allowed by the API |
| `DEVPILOT_ALLOWED_REPOSITORY_ROOTS` | Comma-separated directories the API may register, scan, or test (defaults to `./repositories`) |
| `OPENAI_COMPAT_BASE_URL` | Base URL ending in `/v1` for an OpenAI-compatible provider |
| `OPENAI_COMPAT_API_KEY` | Optional provider token; never returned by API endpoints |
| `OPENAI_COMPAT_MODEL` | Provider model identifier |
| `GITHUB_TOKEN` | Optional token for read-only GitHub REST requests |

Model analysis is opt-in per issue request. For remote providers, DevPilot requires HTTPS; HTTP is allowed only for exact loopback hosts (`localhost`, loopback IP addresses). URLs containing credentials, query strings, or fragments are rejected. When enabled, issue text and matched source excerpts are sent to that provider. Provider retention and privacy controls are outside DevPilot.

## API examples

```bash
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/api/v1/projects \\
  -H 'Content-Type: application/json' \\
  -d '{"name":"my-service","description":"Local service"}'
```

The project and repository endpoints return numeric IDs. Use the API docs for request schemas. Current routes include:

- `GET /health`
- `GET, POST /api/v1/projects`
- `GET, POST /api/v1/repositories`
- `GET, POST /api/v1/analyses` and `GET /api/v1/analyses/{id}`
- `GET /api/v1/analyses/{id}/insights`
- `GET /api/v1/analyses/{id}/findings?category=security&severity=high&limit=50` (all filters optional; limit is 1–500)
- `GET /api/v1/repositories/{id}/compare` (requires at least two saved analyses for the repository)
- `GET /api/v1/tests` and `POST /api/v1/tests/run`
- `POST /api/v1/issues/investigate`
- `GET /api/v1/agents`, `GET /api/v1/models`
- `GET /api/v1/github/repos/{owner}/{repo}`, `/issues`, and `/pulls`

GitHub and test execution are read-only/allowlisted adapters in this release. There are no endpoints that commit, push, merge, comment on, or create pull requests.

## Tests and verification

```bash
uv run ruff check packages/core tests
uv run ruff format --check packages/core tests
uv run pytest --cov=devpilot --cov-report=term-missing
(cd apps/web && npm ci && npm run build)
```

Backend tests cover repository scanning, secret redaction, bounded quality metrics and credential signals, scan comparisons, API filters and persistence, issue retrieval, patch path validation, model configuration, GitHub request shaping, and Docker-unavailable behavior. The frontend is production-build checked; a dedicated browser/e2e suite is not yet included. Security/dependency checks are configured in GitHub Actions with `pip-audit`. Results in the README are not pre-filled: run the commands to obtain them in your environment.

## Security

Read [SECURITY.md](SECURITY.md) and [the deployment/security model](docs/SECURITY.md). This is a local development tool, not a hardened hosted multi-user service; it has no authentication. Keep the API on localhost, configure only repository roots you trust, protect its SQLite file, and review Docker permissions before enabling sandbox execution. No credentials are bundled.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md), and [issue templates](.github/ISSUE_TEMPLATE/).

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md). Next priorities are authenticated project isolation, a proper sandbox broker, reproducible test environments, richer language indexes, and test/UI automation coverage.

## License

DevPilot project files are released under the [MIT License](LICENSE). The [direct dependency license snapshot](THIRD_PARTY_NOTICES.md) records the licenses checked for this release; transitive dependencies, tools, rulesets, model providers, and GitHub Actions have their own terms. Research notes include project-specific licensing caveats.

## Acknowledgments

DevPilot is independently designed. It draws on public documentation and ideas from the developer-tool ecosystem; it does not incorporate copied source code or branding from the projects discussed in the research documents.
