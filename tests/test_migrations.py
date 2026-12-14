from devpilot.db import Database


def test_initial_migration_creates_schema_and_records_version(tmp_path):
    database = Database(tmp_path / "test.sqlite3")
    database.initialize()
    with database.connect() as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    assert version == 1
    assert {"projects", "repositories", "analyses", "test_runs", "audit_events"} <= tables


def test_migration_is_idempotent(tmp_path):
    database = Database(tmp_path / "test.sqlite3")
    database.initialize()
    database.initialize()
    with database.connect() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
