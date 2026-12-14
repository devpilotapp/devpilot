import pytest
from devpilot.api.main import create_app
from devpilot.config import Settings
from devpilot.db import Database
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    settings = Settings(db_path=tmp_path / "devpilot.sqlite3", allowed_repository_roots=(tmp_path,))
    app = create_app(Database(settings.db_path), settings)
    with TestClient(app) as test_client:
        yield test_client
