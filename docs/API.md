# API reference

Interactive OpenAPI schema is served by the running API at `/docs`; raw schema is at `/openapi.json`.

## Current routes

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Process health/version |
| GET, POST | `/api/v1/projects` | List/create local projects |
| GET, POST | `/api/v1/repositories` | List/register local directories |
| GET, POST | `/api/v1/analyses` | List/run and persist repository analysis |
| GET | `/api/v1/analyses/{analysis_id}` | Read a saved analysis |
| GET, POST | `/api/v1/tests` | List test runs |
| POST | `/api/v1/tests/run` | Run the fixed Docker pytest sandbox |
| POST | `/api/v1/issues/investigate` | Lexical evidence retrieval and optional model analysis |
| GET | `/api/v1/agents` | List role names, limits, responsibilities |
| GET | `/api/v1/models` | Report provider configuration without secrets |
| GET | `/api/v1/github/repos/{owner}/{repo}` | Read public/private repository metadata |
| GET | `/api/v1/github/repos/{owner}/{repo}/issues` | Read open issues |
| GET | `/api/v1/github/repos/{owner}/{repo}/pulls` | Read open pull requests |

Project and repository writes are local SQLite operations. GitHub routes are read-only. There are no commit, push, merge, review-comment, status-check, or PR-creation routes. Authentication, authorization, rate limiting, request IDs, pagination cursors, and stable cross-endpoint error codes are not yet implemented.
