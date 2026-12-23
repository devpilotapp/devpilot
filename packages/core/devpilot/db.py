"""Small SQLite persistence layer for local-first single-user deployments."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError(
                    f"Database schema version {version} is newer than this DevPilot build"
                )
            if version == 0:
                migration = Path(__file__).parent / "migrations" / "0001_initial.sql"
                connection.executescript(migration.read_text(encoding="utf-8"))
                connection.execute("PRAGMA user_version = 1")

    def _audit(self, connection: sqlite3.Connection, action: str, kind: str, target: Any) -> None:
        connection.execute(
            "INSERT INTO audit_events(action,target_type,target_id,created_at,metadata_json) VALUES(?,?,?,?,?)",
            (action, kind, str(target), now_iso(), "{}"),
        )

    def create_project(self, name: str, description: str) -> dict[str, Any]:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO projects(name,description,created_at) VALUES(?,?,?)",
                (name.strip(), description.strip(), now_iso()),
            )
            project_id = cursor.lastrowid
            self._audit(connection, "project.created", "project", project_id)
            row = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            return dict(row)

    def list_projects(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def get_project(self, project_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            return dict(row) if row else None

    def create_repository(self, project_id: int, name: str, path: str) -> dict[str, Any]:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO repositories(project_id,name,path,created_at) VALUES(?,?,?,?)",
                (project_id, name, path, now_iso()),
            )
            repository_id = cursor.lastrowid
            self._audit(connection, "repository.registered", "repository", repository_id)
            row = connection.execute(
                "SELECT * FROM repositories WHERE id=?", (repository_id,)
            ).fetchone()
            return dict(row)

    def list_repositories(self, project_id: int | None = None) -> list[dict[str, Any]]:
        with self.connect() as connection:
            if project_id is None:
                rows = connection.execute(
                    "SELECT r.*,p.name AS project_name FROM repositories r "
                    "JOIN projects p ON p.id=r.project_id ORDER BY r.id DESC"
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT r.*,p.name AS project_name FROM repositories r "
                    "JOIN projects p ON p.id=r.project_id WHERE project_id=? ORDER BY r.id DESC",
                    (project_id,),
                ).fetchall()
            return [dict(row) for row in rows]

    def get_repository(self, repository_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT r.*,p.name AS project_name FROM repositories r "
                "JOIN projects p ON p.id=r.project_id WHERE r.id=?",
                (repository_id,),
            ).fetchone()
            return dict(row) if row else None

    def create_analysis(self, repository_id: int, result: dict[str, Any]) -> dict[str, Any]:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO analyses(repository_id,status,result_json,created_at) VALUES(?,?,?,?)",
                (repository_id, "completed", json.dumps(result), now_iso()),
            )
            analysis_id = cursor.lastrowid
            self._audit(connection, "analysis.completed", "analysis", analysis_id)
            row = connection.execute("SELECT * FROM analyses WHERE id=?", (analysis_id,)).fetchone()
            return self._analysis_row(row)

    @staticmethod
    def _analysis_row(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["result"] = json.loads(item.pop("result_json"))
        return item

    def get_analysis(self, analysis_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM analyses WHERE id=?", (analysis_id,)).fetchone()
            return self._analysis_row(row) if row else None

    def list_analyses(
        self, limit: int = 50, repository_id: int | None = None
    ) -> list[dict[str, Any]]:
        with self.connect() as connection:
            if repository_id is None:
                rows = connection.execute(
                    "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM analyses WHERE repository_id=? ORDER BY id DESC LIMIT ?",
                    (repository_id, limit),
                ).fetchall()
            return [self._analysis_row(row) for row in rows]

    def create_test_run(
        self, repository_id: int, command: str, result: dict[str, Any]
    ) -> dict[str, Any]:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO test_runs(repository_id,command,status,exit_code,output_tail,created_at) "
                "VALUES(?,?,?,?,?,?)",
                (
                    repository_id,
                    command,
                    result["status"],
                    result.get("exit_code"),
                    result.get("output", "")[-8000:],
                    now_iso(),
                ),
            )
            run_id = cursor.lastrowid
            self._audit(connection, "test_run.finished", "test_run", run_id)
            row = connection.execute("SELECT * FROM test_runs WHERE id=?", (run_id,)).fetchone()
            return dict(row)

    def list_test_runs(
        self, repository_id: int | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        with self.connect() as connection:
            if repository_id is None:
                rows = connection.execute(
                    "SELECT * FROM test_runs ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM test_runs WHERE repository_id=? ORDER BY id DESC LIMIT ?",
                    (repository_id, limit),
                ).fetchall()
            return [dict(row) for row in rows]
