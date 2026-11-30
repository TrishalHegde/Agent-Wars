"""Tests for Dual Custom-Agent Testing Mode (Blue Custom Agent vs Red Custom Agent)."""

import sys
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
RUNTIME_DIR = ROOT_DIR / "agent-runtime"
for d in (BACKEND_DIR, RUNTIME_DIR):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from runner import execute_agent, validate_agent
from app.engine.match_controller import MatchController
from app.main import create_app
from app.maps.loader import MapLoader
from app.schemas.game import TeamId
from app.storage.sqlite_repo import SQLiteRepository


def test_independent_blue_and_red_workspaces_and_legacy_migration(tmp_path):
    repo = SQLiteRepository(db_path=tmp_path / "dual.db")

    # Simulate legacy team_alpha workspace existing before dual mode
    legacy_files = repo.get_workspace("team_alpha")
    legacy_files["agent.py"] = legacy_files["agent.py"].replace("ENGAGE_RANGE        = 3", "ENGAGE_RANGE        = 7")
    repo.save_workspace("team_alpha", legacy_files)

    # Blue inherits legacy team_alpha; Red gets fresh starter
    blue_ws = repo.get_workspace("team_blue")
    red_ws = repo.get_workspace("team_red")
    assert "ENGAGE_RANGE        = 7" in blue_ws["agent.py"]
    assert "ENGAGE_RANGE        = 3" in red_ws["agent.py"]

    # Editing Blue does not affect Red, and editing Red does not affect Blue
    blue_ws["agent.py"] = "ENGAGE_RANGE        = 11\n"
    repo.save_workspace("team_blue", blue_ws)
    assert "ENGAGE_RANGE        = 3" in repo.get_workspace("team_red")["agent.py"]

    red_ws["agent.py"] = "ENGAGE_RANGE        = 99\n"
    repo.save_workspace("team_red", red_ws)
    assert "ENGAGE_RANGE        = 11" in repo.get_workspace("team_blue")["agent.py"]


@pytest.mark.asyncio
async def test_custom_vs_custom_executes_both_agents_with_filtered_observations():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    blue_files = {
        "agent.py": (
            "class TeamAgent:\n"
            "    def decide(self, obs):\n"
            "        assert obs['team_id'] == 'blue'\n"
            "        assert all(b['id'].startswith('blue_') for b in obs['friendly_bots'])\n"
            "        print('BLUE_TICK_' + str(obs['tick']))\n"
            "        b1 = obs['friendly_bots'][0]\n"
            "        return [{'bot_id': b1['id'], 'type': 'MOVE', 'target': [b1['position'][0] + 1, b1['position'][1]]}]\n"
        )
    }
    red_files = {
        "agent.py": (
            "class TeamAgent:\n"
            "    def decide(self, obs):\n"
            "        assert obs['team_id'] == 'red'\n"
            "        assert all(b['id'].startswith('red_') for b in obs['friendly_bots'])\n"
            "        print('RED_TICK_' + str(obs['tick']))\n"
            "        r1 = obs['friendly_bots'][0]\n"
            "        return [{'bot_id': r1['id'], 'type': 'MOVE', 'target': [r1['position'][0] - 1, r1['position'][1]]}]\n"
        )
    }

    async def blue_fn(team: TeamId, obs):
        return execute_agent(blue_files, obs.model_dump())

    async def red_fn(team: TeamId, obs):
        return execute_agent(red_files, obs.model_dump())

    ctrl = MatchController(
        match_id="custom_match_1",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_fn,
        red_agent_fn=red_fn,
        max_ticks=5,
        seed=42,
    )
    init_blue_x = next(b for b in ctrl.state.bots if b.id == "blue_1").x
    init_red_x = next(b for b in ctrl.state.bots if b.id == "red_1").x

    while ctrl.state.status == "running":
        await ctrl.step()

    assert ctrl.state.status == "completed"
    assert ctrl.state.results is not None
    assert any("BLUE_TICK_1" in line for line in ctrl.state.logs)
    assert any("RED_TICK_1" in line for line in ctrl.state.logs)
    # Verify both teams actually moved from their spawns
    blue_1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    red_1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    assert blue_1.x > init_blue_x
    assert red_1.x < init_red_x


@pytest.mark.asyncio
async def test_custom_vs_custom_isolates_runtime_failures_per_team():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    crashing_blue = {
        "agent.py": (
            "def decide(obs):\n"
            "    raise RuntimeError('Blue exploded')\n"
        )
    }
    healthy_red = {
        "agent.py": (
            "def decide(obs):\n"
            "    r1 = obs['friendly_bots'][0]\n"
            "    return [{'bot_id': r1['id'], 'type': 'DEFEND'}]\n"
        )
    }

    async def blue_fn(team: TeamId, obs):
        return execute_agent(crashing_blue, obs.model_dump())

    async def red_fn(team: TeamId, obs):
        return execute_agent(healthy_red, obs.model_dump())

    ctrl = MatchController(
        match_id="custom_fail_1",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_fn,
        red_agent_fn=red_fn,
        max_ticks=2,
    )

    state = await ctrl.step()
    assert state.status == "running"
    assert any("Blue exploded" in e for e in state.errors)
    red_1 = next(b for b in state.bots if b.id == "red_1")
    assert red_1.defending is True


def test_api_custom_vs_custom_rejects_invalid_red_without_baseline_fallback(tmp_path):
    app = create_app(repo=SQLiteRepository(db_path=tmp_path / "api_dual.db"))

    async def fake_validate(files):
        return validate_agent(files)

    async def fake_decide(files, obs, timeout_seconds=0.75):
        return execute_agent(files, obs, timeout_seconds=timeout_seconds)

    app.state.game_manager.runtime_client.validate = fake_validate
    app.state.game_manager.runtime_client.decide = fake_decide

    client = TestClient(app)

    # Confirm custom_red is listed in opponents
    opponents = client.get("/api/opponents").json()
    assert any(o["id"] == "custom_red" for o in opponents)

    # Invalid Red agent must return 400 and NOT start a match or fall back to baseline AI
    bad_red = {"agent.py": "def decide(obs)\n  return []"}
    resp = client.post(
        "/api/matches",
        json={
            "team_id": "team_blue",
            "red_team_id": "team_red",
            "map_id": "open_arena",
            "opponent_id": "custom_red",
            "red_files": bad_red,
        },
    )
    assert resp.status_code == 400
    assert "Red Team Agent validation failed" in resp.text

    # Valid Blue + Valid Red starts custom_red match cleanly
    with patch("app.engine.game_manager.asyncio.create_task"):
        good_resp = client.post(
            "/api/matches",
            json={
                "team_id": "team_blue",
                "red_team_id": "team_red",
                "map_id": "open_arena",
                "opponent_id": "custom_red",
            },
        )
    assert good_resp.status_code == 200
    assert good_resp.json()["opponent_id"] == "custom_red"

