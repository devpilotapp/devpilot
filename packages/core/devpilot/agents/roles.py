"""Independent agent implementations. Reasoning agents report hypotheses, never false evidence."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from devpilot.agents.base import Agent, AgentResult

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
SECRET_RE = re.compile(
    r"(?i)(?:api[_-]?key|secret|token|password)\s*[:=]\s*(['\"]?)([A-Za-z0-9_./+=-]{16,})"
)


class RepositoryAnalyst(Agent):
    name = "repository_analyst"
    responsibility = "Summarize measured repository inventory and dependency evidence."

    def run(self, payload: dict[str, Any]) -> AgentResult:
        inventory = payload.get("inventory", {})
        return AgentResult(
            self.name,
            "completed",
            {
                "file_count": inventory.get("files_scanned", 0),
                "languages": inventory.get("language_counts", {}),
                "frameworks": inventory.get("frameworks", []),
                "dependency_count": len(inventory.get("dependencies", [])),
                "truncated": inventory.get("truncated", False),
            },
        )


class ArchitectureAnalyst(Agent):
    name = "architecture_analyst"
    responsibility = "Describe directory concentration and parsed Python import relationships."

    def run(self, payload: dict[str, Any]) -> AgentResult:
        inventory = payload.get("inventory", {})
        return AgentResult(
            self.name,
            "completed",
            {
                "top_directories": inventory.get("directories", [])[:10],
                "import_relationships": inventory.get("import_graph", [])[:200],
                "evidence_source": "filesystem inventory and Python AST imports",
            },
        )


class BugInvestigationAgent(Agent):
    name = "bug_investigation"
    responsibility = (
        "Retrieve likely relevant tracked source lines for an issue using lexical evidence."
    )

    def run(self, payload: dict[str, Any]) -> AgentResult:
        title = self.check_text(str(payload.get("title", "")))
        description = self.check_text(str(payload.get("description", "")))
        inventory = payload.get("inventory", {})
        root = Path(str(inventory.get("root_path", ""))).resolve()
        words = {word.lower() for word in TOKEN_RE.findall(f"{title} {description}")}
        candidates = []
        for item in inventory.get("files", []):
            rel = item.get("path", "")
            candidate = (root / rel).resolve()
            if root not in candidate.parents and candidate != root:
                continue
            if item.get("language") not in {
                "Python",
                "JavaScript",
                "TypeScript",
                "Java",
                "Go",
                "Rust",
                "Ruby",
                "PHP",
            }:
                continue
            try:
                lines = candidate.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            score = 0
            matching = []
            for index, line in enumerate(lines[:5000]):
                hits = words.intersection(word.lower() for word in TOKEN_RE.findall(line))
                if hits:
                    score += len(hits)
                    if len(matching) < 5:
                        matching.append({"line": index + 1, "excerpt": line[:240]})
            if score:
                candidates.append({"path": rel, "score": score, "matching_lines": matching})
        candidates.sort(key=lambda item: (-item["score"], item["path"]))
        return AgentResult(
            self.name,
            "completed",
            {
                "status": "hypothesis_only",
                "matches": candidates[:10],
                "confidence": "low"
                if not candidates
                else "lexical retrieval only; requires human or model review",
                "evidence": "Matched issue words to source lines; this does not confirm a defect.",
            },
        )


class ReproductionAgent(Agent):
    name = "reproduction"
    responsibility = (
        "Turn a bug report into explicit reproduction conditions without claiming execution."
    )

    def run(self, payload: dict[str, Any]) -> AgentResult:
        title = self.check_text(str(payload.get("title", "")))
        description = self.check_text(str(payload.get("description", "")))
        text = f"{title}\n{description}".strip()
        return AgentResult(
            self.name,
            "completed",
            {
                "status": "hypothesis_only",
                "hypothesis": "No reproduction has been executed. Convert the report into a minimal failing scenario, then run it in an isolated test environment.",
                "conditions_from_report": [
                    part.strip() for part in re.split(r"[\n.!?]+", text) if part.strip()
                ][:8],
                "confidence": "not assessed; execution evidence required",
            },
        )


class TestGenerationAgent(Agent):
    name = "test_generation"
    responsibility = (
        "Produce a reviewable regression-test plan from an issue and retrieved source evidence."
    )

    def run(self, payload: dict[str, Any]) -> AgentResult:
        issue = self.check_text(
            str(payload.get("title", "")) + " " + str(payload.get("description", ""))
        )
        matches = payload.get("matches", [])
        target = matches[0]["path"] if matches else None
        return AgentResult(
            self.name,
            "completed",
            {
                "status": "plan_only",
                "target_file": target,
                "test_plan": [
                    "Arrange the smallest state described in the issue.",
                    "Act through the affected public function or API boundary.",
                    "Assert the reported failure condition is absent and existing behavior remains stable.",
                ],
                "issue_terms": sorted({w.lower() for w in TOKEN_RE.findall(issue)})[:20],
                "generated_test_code": False,
            },
        )


class RepairAgent(Agent):
    name = "repair"
    responsibility = "Validate patch path safety and syntax without applying or committing changes."

    def run(self, payload: dict[str, Any]) -> AgentResult:
        patch = self.check_text(str(payload.get("patch", "")))
        if "\x00" in patch:
            raise ValueError("Patch contains a null byte")
        paths = []
        for line in patch.splitlines():
            if line.startswith(("+++ ", "--- ")):
                raw = line[4:].split("\t", 1)[0]
                if raw == "/dev/null":
                    continue
                raw = raw.removeprefix("a/").removeprefix("b/")
                candidate = Path(raw)
                if candidate.is_absolute() or ".." in candidate.parts:
                    return AgentResult(
                        self.name,
                        "rejected",
                        {"reason": "Patch contains an unsafe path", "applied": False},
                    )
                paths.append(raw)
        syntactically_patch = "\n@@" in patch or patch.startswith("@@") or "diff --git " in patch
        return AgentResult(
            self.name,
            "path_checked" if syntactically_patch and paths else "rejected",
            {
                "paths": sorted(set(paths)),
                "applied": False,
                "reason": "Patch shape and relative paths checked; no test or apply was performed."
                if syntactically_patch and paths
                else "No recognizable unified diff was provided.",
            },
        )


class SecurityAgent(Agent):
    name = "security"
    responsibility = "Find high-confidence secret-like assignments while redacting matched values."

    def run(self, payload: dict[str, Any]) -> AgentResult:
        inventory = payload.get("inventory", {})
        root = Path(str(inventory.get("root_path", ""))).resolve()
        findings = []
        for item in inventory.get("files", [])[:2000]:
            rel = item.get("path", "")
            if Path(rel).name.lower() in {
                ".env",
                ".env.local",
                ".env.production",
                "id_rsa",
                "id_ed25519",
            }:
                continue
            candidate = (root / rel).resolve()
            if root not in candidate.parents and candidate != root:
                continue
            if item.get("size_bytes", 0) > 200_000:
                continue
            try:
                lines = candidate.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for number, line in enumerate(lines[:5000], 1):
                match = SECRET_RE.search(line)
                if match:
                    findings.append(
                        {
                            "path": rel,
                            "line": number,
                            "severity": "review",
                            "excerpt": SECRET_RE.sub(r"\g<0>"[:0] + "[REDACTED]", line[:240]),
                        }
                    )
        return AgentResult(
            self.name,
            "completed",
            {
                "findings": findings[:100],
                "note": "Pattern matches are triage signals, not verified credentials; matched values are redacted.",
            },
        )


class CodeReviewAgent(Agent):
    name = "code_review"
    responsibility = (
        "Flag a short proposed diff for selected risky constructs without executing it."
    )

    def run(self, payload: dict[str, Any]) -> AgentResult:
        diff = self.check_text(str(payload.get("diff", "")))
        patterns = [
            (re.compile(r"^\+.*\beval\s*\("), "Dynamic evaluation added"),
            (re.compile(r"^\+.*\bexec\s*\("), "Dynamic execution added"),
            (re.compile(r"^\+.*shell\s*=\s*True"), "Shell-enabled subprocess added"),
            (re.compile(r"^\+.*except\s*:\s*$"), "Bare exception handler added"),
        ]
        findings = []
        for number, line in enumerate(diff.splitlines(), 1):
            if not line.startswith("+") or line.startswith("+++"):
                continue
            for pattern, message in patterns:
                if pattern.search(line):
                    findings.append({"diff_line": number, "message": message, "severity": "review"})
        return AgentResult(self.name, "completed", {"findings": findings, "executed_code": False})


class DocumentationAgent(Agent):
    name = "documentation"
    responsibility = "Check for common project documentation entry points and summarize gaps."

    def run(self, payload: dict[str, Any]) -> AgentResult:
        inventory = payload.get("inventory", {})
        paths = {item.get("path", "").lower() for item in inventory.get("files", [])}
        expected = {
            "readme.md": "project overview",
            "license": "license terms",
            "contributing.md": "contributor guidance",
            "security.md": "vulnerability reporting",
        }
        missing = [
            label
            for label in expected
            if label not in paths and not any(p.startswith(label + ".") for p in paths)
        ]
        return AgentResult(
            self.name, "completed", {"missing_entry_points": missing, "checked": sorted(expected)}
        )


class VerificationAgent(Agent):
    name = "verification"
    responsibility = "Summarize only tool results explicitly provided as execution evidence."

    def run(self, payload: dict[str, Any]) -> AgentResult:
        static = payload.get("static_analysis", {})
        tests = payload.get("test_run", {})
        static_status = static.get("status", "not_run")
        test_status = tests.get("status", "not_run")
        return AgentResult(
            self.name,
            "completed",
            {
                "static_analysis_status": static_status,
                "static_findings": len(static.get("findings", [])),
                "test_execution_status": test_status,
                "test_exit_code": tests.get("exit_code"),
                "claims": "No check is labeled passed unless its supplied result says completed/zero exit code.",
            },
        )


AGENT_CLASSES = [
    RepositoryAnalyst,
    ArchitectureAnalyst,
    BugInvestigationAgent,
    ReproductionAgent,
    TestGenerationAgent,
    RepairAgent,
    SecurityAgent,
    CodeReviewAgent,
    DocumentationAgent,
    VerificationAgent,
]


def list_agents() -> list[dict[str, Any]]:
    return [
        {
            "name": cls.name,
            "responsibility": cls.responsibility,
            "max_input_chars": cls.max_input_chars,
        }
        for cls in AGENT_CLASSES
    ]
