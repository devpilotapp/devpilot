# DevPilot Research Synthesis

**Scope.** This document synthesizes 12 independently researched projects supplied in the findings JSON. It separates **verified facts** (claims supported by the listed sources), **design decisions** (recommended DevPilot choices), and **hypotheses** (proposals that require validation). It does not treat any project as a perfect substitute for DevPilot. **Research failures: none reported (0).**

## Executive synthesis

The findings point to a composable autonomous-engineering platform rather than a single monolithic agent. DevPilot should separate control-plane orchestration, policy and scheduling, model/agent adapters, isolated execution, deterministic code intelligence, security scanning, verification, and CI dispatch. The differentiation opportunity is to make these boundaries explicit and auditable: one provider-neutral job contract; disposable least-privilege workspaces; observable context and tool decisions; deterministic validation gates; provenance-rich artifacts; and interchangeable local, remote, CI, and hosted workers.

The principal risks are not model choice alone. They are isolation, secret handling, incomplete analysis coverage, dependency and action supply chains, license scope, reproducibility, and the difference between “no finding” and “verified safe.”

## 1. OpenHands / Agent Canvas

### Verified facts

OpenHands is an open-source developer control center. Its Canvas frontend handles conversation, terminal, browser, files, settings, backend selection, and automation UI, while the Agent Server is the REST execution backend. Canvas can switch among local, Docker, VM, company-hosted, and cloud backends; an optional Automation Server handles scheduled or event-triggered runs. Agent-Client Protocol (ACP) provides an integration path for external agents such as Claude Code, Codex, Gemini CLI, Pi, and OpenCode. The self-hosting documentation places an ingress proxy in front of frontend, Agent Server, and Automation Server services. The architecture explicitly does **not** make Canvas a sandbox: the backend can read/write the host filesystem, execute shell commands, and reach the network unless deployment controls it.

Sources: [README](https://github.com/OpenHands/OpenHands/blob/main/README.md), [architecture](https://github.com/OpenHands/OpenHands/blob/main/docs/architecture.md), [self-hosting](https://github.com/OpenHands/OpenHands/blob/main/docs/SELF_HOSTING.md), [LICENSE](https://github.com/OpenHands/OpenHands/blob/main/LICENSE).

### DevPilot design decisions

- Define a stable provider-neutral execution contract for conversations, events, terminal/files, health, cancellation, provenance, and workspace policy.
- Keep orchestration, execution, and scheduling separate; scheduled and webhook jobs should dispatch through the same execution API as interactive jobs.
- Make isolation a product boundary: default to ephemeral least-privilege workspaces with explicit network and secret policies.
- Support external-agent adapters with capability discovery, typed event streaming, timeouts, cancellation, and per-adapter security policy.
- Make the UI backend-aware and auditable: runner, workspace, model, credentials, and network policy should be visible per conversation.

### Hypotheses and limitations

A multi-backend control plane could be DevPilot’s strongest differentiation, but its operational cost and reliability need measurement. OpenHands’ distributed repositories and services create versioning boundaries. Local source mode is unsuitable for untrusted workloads without additional isolation. Automation adds a service and deployment concern. The reviewed repository license is MIT, but dependency and external-agent licenses remain separate review items; maintain a bill of materials before redistribution.

## 2. SWE-agent

### Verified facts

SWE-agent’s CLI initializes SWEEnv, which manages a local or remote container through SWE-ReX. An Agent prompts a model, compresses history, parses actions, and executes them through a shell. Its Agent-Computer Interface (ACI) provides bounded file viewing/editing, concise repository search, edit-time syntax checking, and explicit empty-output feedback. The repository documents local Docker and remote deployments such as Modal or AWS. It also states that mini-SWE-agent has superseded SWE-agent and recommends the newer project.

Sources: [repository](https://github.com/SWE-agent/SWE-agent), [architecture](https://github.com/SWE-agent/SWE-agent/blob/main/docs/background/architecture.md), [ACI](https://github.com/SWE-agent/SWE-agent/blob/main/docs/background/aci.md), [LICENSE](https://github.com/SWE-agent/SWE-agent/blob/main/LICENSE).

### DevPilot design decisions

Use an explicit agent-computer interface rather than an undifferentiated shell: repository browsing, search, edit, test, and submit should be narrow typed tools. Run code-changing tasks in disposable policy-controlled workers. Add syntax/lint checks, bounded views, empty-output feedback, patch validation, test gates, trajectory capture, and explicit retry/model/configuration records.

### Hypotheses and limitations

SWE-agent’s tool design may improve model reliability, but the benefit should be evaluated against DevPilot tasks rather than assumed from benchmark claims. The architecture has meaningful orchestration complexity and is model/parser dependent. Isolation varies by deployment. Version-specific integrations such as EnIGMA create compatibility risk. The project is MIT-licensed; third-party dependencies and any reused implementation require separate review.

## 3. Aider

### Verified facts

Aider is a terminal chat client for cloud or local LLMs. It builds a repository map of important files and symbols, ranks context using dependency relationships and a token budget, translates model output into edits, shows diffs, and integrates with Git commits and undo. Documentation also describes optional lint/test execution and many model providers. The reviewed sources describe an interactive pair-programming client, not a durable multi-agent service or autonomous workflow control plane.

Sources: [repository](https://github.com/Aider-AI/aider), [repository map](https://aider.chat/docs/repomap.html), [FAQ](https://aider.chat/docs/faq.html), [LICENSE](https://github.com/Aider-AI/aider/blob/main/LICENSE.txt).

### DevPilot design decisions

Adopt an observable, cacheable repository-index/context service. Make Git-backed branches or worktrees, structured diffs, commit attribution, checkpoints, and rollback platform primitives. Run lint/tests as policy-controlled gates and model repository boundaries explicitly for monorepos and multi-repository work. Record model, prompt/context snapshot, edit format, and verification evidence.

### Hypotheses and limitations

Aider’s repository-map approach is a promising context-efficiency hypothesis, not a guarantee of quality. The FAQ warns about large repositories, one-repository-at-a-time operation, token limits, and irrelevant context. User-in-the-loop ergonomics do not provide autonomous sandboxing, durable orchestration, or correctness guarantees. Aider is Apache-2.0; preserve notices and review dependencies.

## 4. Continue

### Verified facts

Continue combines IDE extensions and a CLI. Its configuration composes models, rules, tools, and MCP servers; models can have task roles such as chat, edit, apply, autocomplete, and embed. Plan mode exposes read-only tools, while Agent mode can expose file creation/editing and terminal execution. The model/tool loop sends schemas, requests permission or follows an automatic policy, executes tools, returns results, and repeats. The canonical repository README says the repository is no longer actively maintained, is read-only, and has a final 2.0.0 release.

Sources: [repository](https://github.com/continuedev/continue), [agent behavior](https://docs.continue.dev/ide-extensions/agent/how-it-works), [configuration reference](https://docs.continue.dev/reference), [LICENSE](https://raw.githubusercontent.com/continuedev/continue/main/LICENSE).

### DevPilot design decisions

Use explicit read-only planning versus write/execute operation, backed by a policy engine with workspace scope, command controls, timeouts, quotas, approvals, and sandboxing. Represent agent definitions declaratively and version them. Treat MCP-like tools as untrusted integrations with scoped credentials and observable calls. Add durable job state, CI/CD adapters, provenance, retry/resume, escalation, audit reporting, and evaluation gates.

### Hypotheses and limitations

Plan/Agent separation is a useful safety pattern, but Continue’s tool permissions are not evidence of enterprise-grade isolation. Tool-use support varies by provider. The project’s maintenance status makes it a poor foundation for a new platform, though Apache-2.0 code may be reviewed for selective reuse with notices, modified-file notices, dependencies, and trademark boundaries.

## 5. OpenRewrite

### Verified facts

OpenRewrite parses source into type-aware Lossless Semantic Trees (LSTs), applies visitors through composable Recipes, and emits minimally invasive reviewable changes. Recipes can be Java, YAML compositions, or Refaster templates. Maven/Gradle integrations activate recipes and styles; execution can use multiple cycles and produce diffs/results. The standard model is deterministic transformation, not autonomous intent planning. Licensing is tiered: core and many components are Apache-2.0, while some newer language modules and recipes use the Moderne Source Available or proprietary licenses.

Sources: [documentation](https://docs.openrewrite.org/), [recipes](https://docs.openrewrite.org/concepts-and-explanations/recipes), [environment](https://docs.openrewrite.org/concepts-and-explanations/environment), [licensing](https://docs.openrewrite.org/licensing/openrewrite-licensing).

### DevPilot design decisions

Wrap OpenRewrite as a typed deterministic operation: select a pinned recipe, validate parameters, run in an isolated checkout, and return diff plus recipe/version/configuration metadata. Use an agent loop of plan → dry run → diff → compile/tests/static checks → approval/commit. Maintain a language/build/recipe capability registry and component-level license metadata. Enforce change-size/time limits and convergence checks.

### Hypotheses and limitations

Deterministic transformations can reduce autonomous edit variance, especially for supported migrations, but do not prove semantic correctness. Standard plugin workflows are repository-scoped; fleet orchestration belongs in DevPilot. Language coverage and licensing vary materially, so broader language support should not be assumed. Managed-service redistribution requires component-level legal review.

## 6. Semgrep

### Verified facts

Semgrep has a Python CLI/orchestration layer and an OCaml semgrep-core engine. It parses source into a Generic AST, matches semantic rules, and reports findings. It supports local MCP/Guardian integration for scanning as an agent writes code and hosted AppSec Platform MCP for finding management and other capabilities; hosted features depend on account, plan, role, and token scope. Community Edition is LGPL-2.1; platform products are proprietary; Semgrep-maintained registry rules have a separate Semgrep Rules License and third-party rules retain their own licenses.

Sources: [repository](https://github.com/semgrep/semgrep), [AGENTS.md](https://raw.githubusercontent.com/semgrep/semgrep/develop/AGENTS.md), [licensing](https://docs.semgrep.dev/licensing.md), [MCP](https://docs.semgrep.dev/mcp/overview.md).

### DevPilot design decisions

Use version-pinned local Semgrep scans after edits, normalize machine-readable results into findings linked to file, line, rule, severity, and agent step, and distinguish unsupported/partial scans from clean scans. Use a two-tier local/platform policy. Feed selected findings into repair loops, rerun after changes, and require human approval for uncertain fixes or suppressions. Keep CE, proprietary services, maintained rules, and third-party rules in separate license inventories.

### Hypotheses and limitations

Local CE is likely valuable for fast privacy-sensitive feedback, but CE’s single-file/function boundaries can miss cross-file and reachability issues. Language coverage and rule quality vary. Hosted MCP is not a self-contained open-source capability. Findings are signals, not proof of security or remediation correctness. Use the supported `semgrep` interfaces rather than deprecated internals.

## 7. Tree-sitter

### Verified facts

Tree-sitter provides a C runtime and a Rust parser-generation CLI. Applications parse source into concrete syntax trees, apply edits, and incrementally reparse while reusing unchanged structure. Included ranges support mixed-language regions, but the application must mediate those languages. Trees are cheap to copy through atomic reference counting, while an individual tree is not thread-safe. The canonical runtime repository is MIT-licensed; grammars and bindings are separate projects with potentially different licenses.

Sources: [introduction](https://tree-sitter.github.io/tree-sitter/), [implementation](https://tree-sitter.github.io/tree-sitter/5-implementation.html), [advanced parsing](https://tree-sitter.github.io/tree-sitter/using-parsers/3-advanced-parsing.html), [LICENSE](https://raw.githubusercontent.com/tree-sitter/tree-sitter/master/LICENSE).

### DevPilot design decisions

Use Tree-sitter as a fast structural index for changed files, symbols, changed regions, and context selection. Keep versioned source text alongside trees, copy trees for concurrent consumers, and maintain host/child mappings for mixed-language documents. Pair syntax gates with compilers, type checkers, and tests. Ship a vetted parser/binding matrix with fixtures and per-grammar license metadata.

### Hypotheses and limitations

Incremental parsing should lower latency in edit loops, but syntax evidence is not semantic correctness. Mixed-language mediation, parser availability, binding freshness, and thread-safety are integration responsibilities. Grammar generation requires Node even though the runtime is embeddable. Audit each grammar and binding separately.

## 8. Gitleaks

### Verified facts

Gitleaks is a Go CLI with `git`, `dir`, and `stdin` modes. TOML rules use regexes, path expressions, keywords, capture groups, and optional entropy thresholds. The detector supports recursive decoding, allowlists, baselines, and JSON/CSV/JUnit/SARIF/templates. It can scan current content and Git history. The core repository is MIT-licensed, while the official GitHub Action has a separate license from v2.0.0 onward. The repository describes the project as feature-complete with future releases focused on security patches.

Sources: [README](https://raw.githubusercontent.com/gitleaks/gitleaks/master/README.md), [detector](https://raw.githubusercontent.com/gitleaks/gitleaks/master/detect/detect.go), [LICENSE](https://raw.githubusercontent.com/gitleaks/gitleaks/master/LICENSE), [Action README](https://raw.githubusercontent.com/gitleaks/gitleaks-action/master/README.md).

### DevPilot design decisions

Run changed-file/stdin scans before patch generation and history-aware scans at merge or release boundaries. Normalize SARIF/JSON, redact raw secrets, pin versions, and treat baselines as owned expiring suppressions. Make credential revocation/rotation an explicit follow-up workflow; detection must not imply remediation.

### Hypotheses and limitations

Rule tuning determines recall and precision, and the regex engine lacks lookaheads. Baselines can hide unresolved exposure if unmanaged. The mature/security-only maintenance posture may limit future detector expansion. Review the core CLI and Action licenses independently; organization GitHub Action use can have separate license-key requirements.

## 9. Trivy

### Verified facts

Trivy uses a target-plus-scanner CLI model for images, filesystems, repositories, VM images, and Kubernetes. Scanners cover vulnerabilities, misconfigurations, secrets, and licenses; SBOM is an output. Vulnerability detection uses downloaded databases and checks bundles. Integrations include GitHub Actions, a Kubernetes operator, and a VS Code extension. The repository is Apache-2.0.

Sources: [README](https://github.com/aquasecurity/trivy/blob/main/README.md), [vulnerability scanner](https://trivy.dev/latest/docs/scanner/vulnerability/), [terminology](https://trivy.dev/latest/docs/references/terminology/), [LICENSE](https://github.com/aquasecurity/trivy/blob/main/LICENSE).

### DevPilot design decisions

Integrate Trivy as a pinned isolated CLI/container step with explicit target and scanner selection. Normalize findings with target, package, advisory, severity source, and fixability; retain raw reports and database/checks versions. Distinguish precise and comprehensive modes, stale/offline data, unknown versions, and unfixed issues. Keep secret/license output under stricter retention controls and make remediation proposals bounded and rerunnable.

### Hypotheses and limitations

Trivy’s precision-first behavior can accept false negatives; comprehensive mode can add noise. Vendor advisory delay, unspecified package versions, and data-source coverage constrain completeness. Scan results are evidence, not a security guarantee. No autonomous remediation loop is established by the reviewed sources.

## 10. CodeQL

### Verified facts

CodeQL checks out a revision, creates a database with language-specific extractors, analyzes it with query suites, and can upload SARIF results. It supports GitHub setup, Actions, or external CI through the CLI. Compiled-language extraction may require autobuild or a specified build command; interpreted languages are invoked directly. The `github/codeql` libraries and queries repository is MIT-licensed, but the CLI/engine is separately governed by GitHub CodeQL Terms and Conditions, with restrictions that differ for paid GitHub Advanced Security customers.

Sources: [code scanning](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning), [CLI](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-cli), [query repository](https://github.com/github/codeql), [CLI terms/license](https://github.com/github/codeql-cli-binaries/blob/main/LICENSE.md).

### DevPilot design decisions

Implement CodeQL as an optional resource-aware worker with immutable checkout, dependency/build provisioning, database creation, pinned query packs, SARIF retention, and explicit coverage gates. Treat extraction failures and unsupported languages as distinct from no findings. Capture tool/query versions, build commands, commit SHA, and resource usage. Validate entitlement before private/closed-source hosted use.

### Hypotheses and limitations

CodeQL’s database/query model may provide deeper reusable analysis than local pattern scanning, but it can require substantial RAM, disk, builds, and time. Unsupported languages and nonstandard builds create partial-coverage risk. MIT applies to the query repository, not automatically to the CLI/engine or unrestricted hosted service. Alerts remain reviewable evidence rather than proof of completeness.

## 11. pytest

### Verified facts

pytest is a Python CLI runner organized around collection, configuration, execution, and reporting. It resolves fixtures, scopes, setup/teardown, and plugins through hooks, entry points, and `conftest.py`. Assertion rewriting improves plain-assert diagnostics. The official project supports Python 3.10+ or PyPy3 and is MIT-licensed.

Sources: [repository](https://github.com/pytest-dev/pytest), [writing plugins](https://docs.pytest.org/en/stable/how-to/writing_plugins.html), [fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html), [license](https://docs.pytest.org/en/stable/license.html).

### DevPilot design decisions

Provide a Python execution adapter that detects repository configuration, invokes the intended command, preserves exit codes, and records node IDs, durations, logs, and reports. Pin environments and control plugin autoload. Encourage small fixtures with guaranteed cleanup, but add outer sandbox cleanup. Classify deterministic failures, flaky failures, and infrastructure failures; cap retries. Use process/container isolation for parallel or stateful suites.

### Hypotheses and limitations

pytest’s low ceremony and fixture ecosystem make it a useful verification adapter, not a universal test layer. Fixture teardown is not a complete safety guarantee, and nondeterminism is not solved by reruns. Plugin discovery can complicate reproducibility. The core runner is sequential; parallelism comes from plugins and requires explicit isolation.

## 12. GitHub Actions

### Verified facts

A workflow is YAML under `.github/workflows`; events trigger runs containing jobs and ordered steps. Jobs can be dependent, parallel, or matrix-based, and execute on one runner or in a container. GitHub-hosted jobs use newly provisioned virtual machines; self-hosted runners use customer-managed infrastructure. The open-source `actions/runner` repository is MIT-licensed, distinct from the hosted service and third-party actions.

Sources: [concepts](https://docs.github.com/en/actions/about-github-actions/understanding-github-actions), [runner repository](https://github.com/actions/runner), [self-hosted runners](https://docs.github.com/en/actions/concepts/runners/self-hosted-runners), [runner LICENSE](https://github.com/actions/runner/blob/main/LICENSE).

### DevPilot design decisions

Treat Actions as an execution adapter, not the core planner: generate/maintain workflows, dispatch runs, observe status, and collect logs/artifacts. Use bounded jobs with explicit dependencies, matrices, cancellation, timeouts, retries, concurrency, and retention. Prefer isolated GitHub-hosted jobs for suitable untrusted work; for self-hosted capacity require ephemeral provisioning or strong cleanup, network policy, scoped secrets, and runner restrictions. Pin and review third-party actions.

### Hypotheses and limitations

GitHub Actions is useful for repository-native feedback, but it is GitHub-centric and subject to service availability, quotas, pricing, runner images, and policy. Self-hosted runners transfer maintenance and contamination risk to the operator. The runner repository’s limited contribution posture may constrain forking/customization. Hosted service and Marketplace-action licensing cannot be inferred from the MIT runner license.

## Cross-cutting DevPilot decisions

1. **One execution contract:** conversations, typed events, tool calls, cancellation, health, workspace, network, secret, artifact, and provenance fields must be backend-neutral.
2. **Policy before power:** plan/read-only, edit, execute, scan, and submit are distinct capabilities with explicit approvals and budgets.
3. **Isolation by default:** ephemeral workspaces, least privilege, egress controls, scoped credentials, and cleanup are mandatory for autonomous runs.
4. **Deterministic gates:** syntax parsing, formatting, tests, static analysis, secret scans, vulnerability/misconfiguration/license scans, and policy checks produce structured evidence; partial coverage is never “clean.”
5. **Reproducibility:** pin models where possible, tools, recipes, scanners, databases, query packs, actions, grammars, dependencies, and environment metadata.
6. **Provenance and recovery:** preserve prompt/context snapshots, tool calls, trajectories, diffs, test reports, SARIF, scan versions, commits, retries, and cancellation state; support rollback and resume.
7. **License-aware composition:** maintain a component-level bill of materials. MIT/Apache/LGPL findings do not automatically cover dependencies, grammars, rules, recipes, hosted services, actions, or proprietary engines. Legal review is required before redistribution or managed-service exposure.

## Differentiation opportunity

DevPilot can occupy the gap between interactive coding clients, autonomous coding agents, deterministic transformation/scanning tools, and CI runners. Its distinctive promise should be **auditable autonomous software delivery**: an agent-neutral control plane that composes specialized tools and execution backends while enforcing isolation, policy, validation, provenance, and human escalation. This is a design hypothesis to validate with workflow latency, task success, rollback safety, false-negative rates, operating cost, and operator trust—not a claim that the surveyed projects lack useful production capabilities.
