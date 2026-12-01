"""Comprehensive integration tests for Admin, Isolation, Submissions, Tournaments, and Concurrency (WS-02..WS-13)."""

import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app
from app.storage.sqlite_repo import SQLiteRepository


def _make_app(tmp_path: Path):
    db_file = tmp_path / "event_test.db"
    app = create_app(repo=SQLiteRepository(db_path=db_file))
    # Mock sandbox HTTP calls so unit tests run fast and deterministically without port 8001
    app.state.game_manager.runtime_client.validate = AsyncMock(return_value=(True, []))
    app.state.game_manager.runtime_client.decide = AsyncMock(return_value=([], [], []))
    return app


def _register_player(client: TestClient, username: str, team_name: str):
    resp = client.post(
        "/api/auth/register",
        json={"username": username, "password": "password123", "team_name": team_name},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return data["token"], data["user"]


def test_admin_permissions_and_workspace_isolation(tmp_path):
    app = _make_app(tmp_path)
    client = TestClient(app)

    tok_a, user_a = _register_player(client, "player_alpha", "Alpha Clan")
    tok_b, user_b = _register_player(client, "player_beta", "Beta Clan")

    # 1. Unauthenticated / non-admin blocked from admin endpoints
    assert client.get("/api/admin/overview").status_code == 401
    assert (
        client.get("/api/admin/overview", headers={"Authorization": f"Bearer {tok_a}"}).status_code
        == 403
    )

    # 2. Multi-user workspace isolation (WS-11)
    assert client.get(f"/api/workspace/{user_a['user_id']}").status_code == 401
    assert (
        client.get(
            f"/api/workspace/{user_a['user_id']}",
            headers={"Authorization": f"Bearer {tok_b}"},
        ).status_code
        == 403
    )
    ok_ws = client.get(
        f"/api/workspace/{user_a['user_id']}",
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert ok_ws.status_code == 200
    assert "agent.py" in ok_ws.json()["files"]

    # 3. Oversized file rejected (WS-02)
    oversized = client.put(
        "/api/workspace",
        json={"team_id": user_a["user_id"], "files": {"agent.py": "x" * 120_000}},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert oversized.status_code == 413


def test_submission_lifecycle_lock_and_admin_arrange_fight(tmp_path):
    app = _make_app(tmp_path)
    client = TestClient(app)

    tok_a, user_a = _register_player(client, "fighter_one", "Solar Squad")
    tok_b, user_b = _register_player(client, "fighter_two", "Lunar Squad")

    # Player A submits valid bot
    sub_resp = client.post(
        "/api/submissions",
        json={"team_id": user_a["user_id"]},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert sub_resp.status_code == 200
    assert sub_resp.json()["lifecycle_status"] == "APPROVED"

    # Admin logs in using seeded account
    admin_login = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert admin_login.status_code == 200
    admin_tok = admin_login.json()["token"]
    assert admin_login.json()["user"]["role"] == "admin"
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    # Admin locks all submissions at deadline
    lock_res = client.post("/api/admin/submissions/lock-all", headers=admin_hdr)
    assert lock_res.status_code == 200
    assert lock_res.json()["submissions_locked"] is True

    # Locked player cannot submit new code
    blocked_sub = client.post(
        "/api/submissions",
        json={"team_id": user_a["user_id"]},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert blocked_sub.status_code == 403

    # Admin arranges official fight between Player A and Player B
    arrange = client.post(
        "/api/admin/matches/arrange",
        json={
            "blue_user_id": user_a["user_id"],
            "red_user_id": user_b["user_id"],
            "map_id": "open_arena",
            "reason": "Main Stage Exhibition",
        },
        headers=admin_hdr,
    )
    assert arrange.status_code == 200, arrange.text
    match_id = arrange.json()["match_id"]
    assert arrange.json()["blue_username"] == "fighter_one"
    assert arrange.json()["red_username"] == "fighter_two"

    # Admin resolves match manually & verify idempotent stats + audit trail
    resolve = client.post(
        f"/api/admin/matches/{match_id}/action",
        json={"action": "resolve", "winner": "blue", "reason": "Blue KO"},
        headers=admin_hdr,
    )
    assert resolve.status_code == 200
    assert resolve.json()["winner"] == "blue"

    # Check player stats updated once (no duplicate advancement/stats)
    lb = client.get("/api/leaderboard").json()
    p1 = next(u for u in lb if u["user_id"] == user_a["user_id"])
    assert p1["stats"]["wins"] == 1
    assert p1["stats"]["rating"] == 1225

    audits = client.get("/api/admin/audit-logs", headers=admin_hdr).json()
    actions = {a["action"] for a in audits}
    assert {"LOCK_ALL_SUBMISSIONS", "ARRANGE_MATCH", "MATCH_RESOLVE"}.issubset(actions)


def test_tournament_knockout_bye_and_idempotent_advancement(tmp_path):
    app = _make_app(tmp_path)
    client = TestClient(app)

    _, u1 = _register_player(client, "seed_one", "Clan One")
    _, u2 = _register_player(client, "seed_two", "Clan Two")
    _, u3 = _register_player(client, "seed_three", "Clan Three")

    admin_tok = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    # Create 3-player knockout bracket -> 4-slot tree with 1 automatic bye
    trn_resp = client.post(
        "/api/admin/tournaments/create",
        json={"name": "V1 Finals", "map_id": "ruins"},
        headers=admin_hdr,
    )
    assert trn_resp.status_code == 200
    trn = trn_resp.json()
    assert len(trn["fixtures"]) == 3  # 2 R1 + 1 Final

    r1_fixtures = [f for f in trn["fixtures"] if f["round_number"] == 1]
    assert any(f["status"] == "bye" for f in r1_fixtures)
    ready_r1 = next(f for f in r1_fixtures if f["status"] == "ready")

    # Launch ready R1 match
    started = client.post(
        f"/api/admin/tournaments/{trn['tournament_id']}/fixtures/{ready_r1['fixture_id']}/start",
        headers=admin_hdr,
    )
    assert started.status_code == 200

    # Resolve R1 winner -> advances to Final
    winner_uid = ready_r1["blue_user_id"]
    resolved_r1 = client.post(
        f"/api/admin/tournaments/{trn['tournament_id']}/fixtures/{ready_r1['fixture_id']}/resolve",
        json={"winner_user_id": winner_uid, "reason": "R1 Victory"},
        headers=admin_hdr,
    )
    assert resolved_r1.status_code == 200

    # Attempt duplicate advancement on same R1 fixture -> idempotent, must not corrupt Final
    dup_r1 = client.post(
        f"/api/admin/tournaments/{trn['tournament_id']}/fixtures/{ready_r1['fixture_id']}/resolve",
        json={"winner_user_id": ready_r1["red_user_id"], "reason": "Duplicate test"},
        headers=admin_hdr,
    )
    assert dup_r1.status_code == 200
    final_fx = next(f for f in dup_r1.json()["fixtures"] if f["round_number"] == 2)
    assert final_fx["status"] == "ready"
    slot_key = "blue_user_id" if ready_r1["match_index"] % 2 == 0 else "red_user_id"
    assert final_fx[slot_key] == winner_uid  # Did not get overwritten!

    # Resolve Final -> Crown Champion
    final_res = client.post(
        f"/api/admin/tournaments/{trn['tournament_id']}/fixtures/{final_fx['fixture_id']}/resolve",
        json={"winner_user_id": final_fx["blue_user_id"], "reason": "Grand Final Champion"},
        headers=admin_hdr,
    )
    assert final_res.status_code == 200
    assert final_res.json()["status"] == "completed"
    assert final_res.json()["champion_user_id"] == final_fx["blue_user_id"]


def test_ten_concurrent_users_and_public_endpoints(tmp_path):
    app = _make_app(tmp_path)
    client = TestClient(app)

    def run_user_flow(idx: int):
        tok, usr = _register_player(client, f"concurrent_u{idx}", f"Squad {idx}")
        hdr = {"Authorization": f"Bearer {tok}"}
        allot = client.post(
            "/api/player/allot-astra",
            json={"method": "random", "selected_astra": "varunastra"},
            headers=hdr,
        )
        assert allot.status_code == 200
        save = client.put(
            "/api/workspace",
            json={
                "team_id": usr["user_id"],
                "files": {"agent.py": f"# squad {idx}\nclass TeamAgent:\n    def decide(self, obs):\n        return []\n"},
            },
            headers=hdr,
        )
        assert save.status_code == 200
        dash = client.get("/api/participant/dashboard", headers=hdr)
        assert dash.status_code == 200
        assert dash.json()["profile"]["username"] == f"concurrent_u{idx}"
        return usr["user_id"]

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(run_user_flow, range(10)))
    assert len(set(results)) == 10

    # Verify health, spectator, and event docs endpoints
    assert client.get("/api/health/full").status_code == 200
    assert client.get("/api/spectator/matches").status_code == 200
    guide = client.get("/api/docs/event-guide")
    assert guide.status_code == 200
    assert len(guide.json()["organizer_runbook"]) >= 5
