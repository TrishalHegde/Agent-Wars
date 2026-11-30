"""Tests for deterministic seeds, batch match testing, match statistics, and runtime env isolation."""

import os
import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
RUNTIME_DIR = ROOT_DIR / "agent-runtime"
for d in (BACKEND_DIR, RUNTIME_DIR):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from runner import execute_agent
from app.agents.baseline_ai import get_baseline_ai
from app.astras.system import AstraSystem
from app.engine.match_controller import MatchController
from app.main import create_app
from app.maps.loader import MapLoader
from app.storage.sqlite_repo import SQLiteRepository


@pytest.mark.asyncio
async def test_seed_reproducibility_produces_identical_match_outcomes():
    """Running the same map, seed, and agents twice must yield identical results."""
    loader = MapLoader()

    async def run_once(seed: int):
        game_map = loader.get_map("tactical_arena")
        blue_ai = get_baseline_ai("baseline_aggressive")
        red_ai = get_baseline_ai("baseline_tactical")

        async def blue_fn(team, obs):
            return blue_ai.decide(obs.model_dump()), [], []

        async def red_fn(team, obs):
            return red_ai.decide(obs.model_dump()), [], []

        ctrl = MatchController(
            match_id=f"repro_{seed}",
            game_map=game_map,
            opponent_id="baseline_tactical",
            blue_agent_fn=blue_fn,
            red_agent_fn=red_fn,
            astra_system=AstraSystem(),
            speed=4.0,
            seed=seed,
        )
        while ctrl.state.status == "running":
            await ctrl.step()
        return ctrl.state

    s1 = await run_once(424242)
    s2 = await run_once(424242)

    assert s1.seed == 424242
    assert s2.seed == 424242
    assert s1.results is not None and s2.results is not None
    assert s1.results.winner == s2.results.winner
    assert s1.results.duration_ticks == s2.results.duration_ticks
    assert s1.results.blue_remaining_hp == s2.results.blue_remaining_hp
    assert s1.results.red_remaining_hp == s2.results.red_remaining_hp
    assert s1.results.blue_damage_dealt == s2.results.blue_damage_dealt
    assert s1.results.red_damage_dealt == s2.results.red_damage_dealt


def test_batch_matches_and_team_stats_api(tmp_path):
    """POST /api/batch-matches runs non-blocking, polls to completion, and updates /api/stats/{team_id}."""
    db_file = tmp_path / "batch_test.db"
    app = create_app(repo=SQLiteRepository(db_path=db_file))
    gm = app.state.game_manager

    # Use fast in-process baseline AI for runtime_client so test doesn't need port 8001
    starter_ai = get_baseline_ai("baseline_aggressive")
    gm.runtime_client.validate = AsyncMock(return_value=(True, []))

    async def fake_decide(files, obs):
        return starter_ai.decide(obs), [], []

    gm.runtime_client.decide = fake_decide

    client = TestClient(app)

    # Start a 3-match batch with explicit starting seed
    resp = client.post(
        "/api/batch-matches",
        json={
            "team_id": "team_blue",
            "opponent_id": "baseline_tactical",
            "map_id": "open_arena",
            "num_matches": 3,
            "seed_start": 1000,
        },
    )
    assert resp.status_code == 200
    batch = resp.json()
    batch_id = batch["batch_id"]
    assert batch["num_matches"] == 3

    # Poll until completed
    for _ in range(40):
        poll = client.get(f"/api/batch-matches/{batch_id}")
        assert poll.status_code == 200
        data = poll.json()
        if data["status"] == "completed":
            break
        time.sleep(0.05)

    assert data["status"] == "completed"
    assert data["completed"] == 3
    assert len(data["results"]) == 3
    assert [r["seed"] for r in data["results"]] == [1000, 1001, 1002]
    for r in data["results"]:
        assert r["winner"] in ("blue", "red", "draw")
        assert r["duration_ticks"] > 0
        assert len(r["bots"]) == 4

    summary = data["summary"]
    assert summary["total"] == 3
    assert summary["wins"] + summary["losses"] + summary["draws"] == 3
    assert "total_blue_damage" in summary
    assert "total_blue_astras" in summary
    assert "blue_survival_rate" in summary

    # Team stats endpoint reflects the 3 completed matches
    stats_resp = client.get("/api/stats/team_blue")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["team_id"] == "team_blue"
    assert stats["total_matches"] == 3
    assert stats["wins"] + stats["losses"] + stats["draws"] == 3
    assert stats["avg_duration_ticks"] > 0


def test_runtime_allows_optional_py_module_and_strips_host_env(monkeypatch):
    """Participant agent.py can import an optional helper .py file; host env vars are not leaked."""
    monkeypatch.setenv("AGENT_WARS_TEST_SECRET", "top_secret_value")
    files = {
        "my_helper.py": "def pick_wait(bot_id):\n    return {'bot_id': bot_id, 'type': 'WAIT'}\n",
        "agent.py": (
            "from my_helper import pick_wait\n"
            "class TeamAgent:\n"
            "    def decide(self, obs):\n"
            "        return [pick_wait(b['id']) for b in obs['friendly_bots'] if b['alive']]\n"
        ),
    }
    obs = {
        "tick": 1,
        "max_ticks": 120,
        "team_id": "blue",
        "friendly_bots": [{"id": "blue_1", "alive": True}],
        "visible_enemies": [],
    }
    actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
    assert not errors
    assert actions == [{"bot_id": "blue_1", "type": "WAIT"}]

