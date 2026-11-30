"""Tests for FastAPI endpoints and immutable submission snapshots."""

import sys
from pathlib import Path
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app
from app.storage.sqlite_repo import SQLiteRepository


def test_api_maps_workspace_and_immutable_submissions(tmp_path):
    db_file = tmp_path / "test_agent_wars.db"
    app = create_app(repo=SQLiteRepository(db_path=db_file))
    # Mock runtime validation so API test doesn't require live port 8001
    app.state.game_manager.runtime_client.validate = AsyncMock(return_value=(True, []))

    client = TestClient(app)

    # Maps
    resp = client.get("/api/maps")
    assert resp.status_code == 200
    assert len(resp.json()) == 4

    # Workspace
    ws = client.get("/api/workspace/team_test").json()
    assert "agent.py" in ws["files"]

    # Submit v1
    v1_files = dict(ws["files"])
    v1_files["agent.py"] = v1_files["agent.py"].replace("ENGAGE_RANGE        = 3", "ENGAGE_RANGE        = 1")
    sub1 = client.post(
        "/api/submissions",
        json={"team_id": "team_test", "files": v1_files},
    )
    assert sub1.status_code == 200
    assert sub1.json()["version"] == 1

    # Edit workspace after submission
    v2_files = dict(v1_files)
    v2_files["agent.py"] = v2_files["agent.py"].replace("ENGAGE_RANGE        = 1", "ENGAGE_RANGE        = 2")
    client.put("/api/workspace", json={"team_id": "team_test", "files": v2_files})

    # Verify v1 snapshot remained immutable
    history = client.get("/api/submissions/team_test").json()
    assert len(history) == 1
    assert "ENGAGE_RANGE        = 1" in history[0]["code_snapshot"]["agent.py"]

