import pytest
from devpilot.api.main import create_app
from devpilot.db import Database
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    app = create_app(Database(tmp_path / "devpilot.sqlite3"))
    with TestClient(app) as test_client:
        yield test_client
