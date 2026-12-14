# DevPilot architecture

## Current vertical slice

The MVP is a local-first monolith with clear service boundaries: FastAPI validates requests; a SQLite repository stores projects, local repository registrations, analyses, test runs, and audit events; the scanner performs bounded, read-only filesystem inventory; Ruff analyzes Python syntax/lint findings; distinct agent classes consume structured inventory or diffs; and the React UI reads persisted API results. GitHub reads and optional model calls are adapters, not core dependencies.

```mermaid
flowchart TB
  Browser[React UI] -->|REST + OpenAPI| API[FastAPI]
  API --> Store[(SQLite)]
  API --> Inventory[Repository inventory]
  Inventory -->|Python AST| Imports[Basic import graph]
  API -->|static only| Ruff[Ruff CLI]
  API --> Agents[10 bounded agent roles]
  API --> GH[GitHub read-only adapter]
  API --> LLM[Optional OpenAI-compatible gateway]
  API -->|fixed pytest command| Docker[No-network Docker sandbox]
```

## Data boundaries

- Paths are resolved before use. The scanner ignores common generated/vendor directories, skips symlinks, skips likely secret files, limits file size/count, and does not execute project code.
- Repository content is evidence, not instructions. Model calls are opt-in and receive only issue text and a bounded set of matched source lines.
- Static analysis and inventory work without model configuration. Ruff unavailability is explicit.
- Test execution has no host fallback. The API runner uses fixed Docker flags and command, a read-only mount, no network, and resource caps. Compose intentionally does not expose Docker daemon access to the API.
- GitHub adapter is read-only and validates owner/repository segments. No token is returned by API responses.

## Persistence

SQLite tables: `projects`, `repositories`, `analyses`, `test_runs`, and `audit_events`. Foreign keys cascade from project to repository and repository to analysis/test history. JSON analysis output uses a versioned envelope. A later multi-user deployment requires tenant ownership, authorization checks, migrations, and an external relational database; none are claimed by this MVP.

## Agent contracts

Ten bounded roles have distinct inputs and outputs: repository inventory summary; architecture/import summary; lexical bug retrieval; reproduction hypothesis; test plan; patch path validator; redacting secret heuristic; diff heuristic review; documentation entrypoint check; and verification-result summary. Every result names its status and evidence. Repair validation never applies a patch; issue triage never claims reproduction.

## API and execution model

The API is versioned under `/api/v1`, documented through FastAPI's OpenAPI endpoint, and designed for a single local operator. It currently lacks authentication, authorization, rate limiting, request-ID middleware, pagination cursors, and multi-tenant controls. Those are release blockers for a network-exposed or multi-user service.

## Decisions and trade-offs

- **SQLite over PostgreSQL/Redis:** keeps the first path installable and single-node. It is not suitable as a claim of multi-user scale.
- **Built-in bounded scanner before Tree-sitter:** enables a useful no-AI inventory with no grammar build matrix. Symbol indexing and incremental parsing remain roadmap work.
- **Ruff integration:** real static feedback for Python repositories; other languages get inventory only unless an external tool is added later.
- **Docker CLI sandbox behind an explicit trust boundary:** there is no safe host fallback. The daemon access required by this design is itself privileged, so Compose omits the socket.
- **OpenAI-compatible gateway first:** supports a broad compatible interface, including local providers; native Anthropic/Gemini SDK integrations and provider capability/cost accounting are not yet implemented.
