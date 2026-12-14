"""Environment-backed configuration. Values containing secrets are never serialized."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path
    max_files: int = 10_000
    max_file_bytes: int = 524_288
    analysis_timeout_seconds: int = 20
    sandbox_image: str = "devpilot/test-runner:py312-v0.1.0"
    allowed_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    allowed_repository_roots: tuple[Path, ...] = (Path("./repositories"),)

    @classmethod
    def from_env(cls) -> Settings:
        raw_origins = os.getenv(
            "DEVPILOT_ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
        raw_roots = os.getenv("DEVPILOT_ALLOWED_REPOSITORY_ROOTS", "./repositories")
        return cls(
            db_path=Path(os.getenv("DEVPILOT_DB_PATH", "./data/devpilot.sqlite3")),
            max_files=max(1, min(int(os.getenv("DEVPILOT_MAX_FILES", "10000")), 100_000)),
            max_file_bytes=max(
                1024, min(int(os.getenv("DEVPILOT_MAX_FILE_BYTES", "524288")), 5_242_880)
            ),
            analysis_timeout_seconds=max(
                1, min(int(os.getenv("DEVPILOT_ANALYSIS_TIMEOUT_SECONDS", "20")), 120)
            ),
            sandbox_image=os.getenv("DEVPILOT_SANDBOX_IMAGE", "devpilot/test-runner:py312-v0.1.0"),
            allowed_origins=tuple(x.strip() for x in raw_origins.split(",") if x.strip()),
            allowed_repository_roots=tuple(
                Path(x.strip()) for x in raw_roots.split(",") if x.strip()
            ),
        )
