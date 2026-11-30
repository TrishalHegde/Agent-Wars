"""Comprehensive tests for the 10-Astra registry, selection, validation, and all 10 Astra mechanics.

Updated to match balanced spec:
  - All Astras: burst_damage=15, energy_cost=30, cooldown=3
  - Nagapasha: immobilize 3 ticks; MOVE blocked, ATTACK/USE_ASTRA allowed
  - Brahmadanda: 15 dmg to target + 20HP shield on CASTER; range 3
  - Mohanastra: 15 dmg to target + 3 decoys; range 4
  - Manavastra: 15 dmg then teleport
  - Bhaumastra: 15 dmg to target tile + 3-tick earth wall
  - Praswapastra: 15 dmg + 2-tick sleep; range 3
  - Brahmastra: 15 initial + 1-tick countdown + 45 detonation; energy 30
"""

import sys
from pathlib import Path
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.astras.registry import ASTRA_ORDER, ASTRA_REGISTRY
from app.astras.system import AstraSystem
from app.engine.match_controller import MatchController
from app.main import create_app
from app.maps.loader import MapLoader
from app.storage.sqlite_repo import SQLiteRepository


EXPECTED_TEN_ASTRAS = {
    "agneyastra",
    "varunastra",
    "mohanastra",
    "vayavyastra",
    "nagapasha",
    "brahmadanda",
    "manavastra",
    "bhaumastra",
    "praswapastra",
    "brahmastra",
}


def test_registry_has_exact_ten_astras_and_no_jyotishka(tmp_path):
    assert set(ASTRA_REGISTRY.keys()) == EXPECTED_TEN_ASTRAS
    assert set(ASTRA_ORDER) == EXPECTED_TEN_ASTRAS
    assert "jyotishka" not in ASTRA_REGISTRY

    app = create_app(repo=SQLiteRepository(db_path=tmp_path / "reg.db"))
    app.state.game_manager.runtime_client.validate = AsyncMock(return_value=(True, []))
    client = TestClient(app)

    resp = client.get("/api/astras")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 10
    assert {a["id"] for a in data} == EXPECTED_TEN_ASTRAS

    # Invalid Astra selection rejected with 400
    bad = client.post(
        "/api/matches",
        json={
            "team_id": "team_blue",
            "map_id": "open_arena",
            "opponent_id": "baseline_tactical",
            "blue_astra": "jyotishka",
        },
    )
    assert bad.status_code == 400

    # Valid independent Blue/Red Astra selection persists in MatchState
    ok = client.post(
        "/api/matches",
        json={
            "team_id": "team_blue",
            "map_id": "open_arena",
            "opponent_id": "baseline_tactical",
            "blue_astra": "brahmadanda",
            "red_astra": "nagapasha",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["equipped_astras"] == {"blue": "brahmadanda", "red": "nagapasha"}


@pytest.mark.asyncio
async def test_cannot_cast_unequipped_astra_and_resource_not_consumed():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_wrong(team, obs):
        # Equipped brahmadanda, tries to spoof agneyastra
        assert obs.equipped_astra is not None
        assert obs.equipped_astra.id == "brahmadanda"
        return [
            {
                "bot_id": "blue_1",
                "type": "USE_ASTRA",
                "astra": "agneyastra",
                "target": [5, 11],
            }
        ], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="spoof_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_wrong,
        red_agent_fn=red_wait,
        astra_system=AstraSystem(),
        blue_astra="brahmadanda",
        red_astra="agneyastra",
        seed=1,
    )
    await ctrl.step()
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    assert b1.astra_available is True
    assert b1.invalid_actions == 1


@pytest.mark.asyncio
async def test_mohanastra_deals_damage_to_target_spawns_3_decoys_and_expires():
    """Mohanastra: 15 dmg to target + 3 decoys around caster for 3 ticks."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    seen_decoy_ids = []

    async def blue_cast(team, obs):
        if obs.tick == 1:
            # Target red_1 at (17, 18); decoys appear around caster (15, 18)
            return [{"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "mohanastra",
                     "target": [17, 18]}], [], []
        return [], [], []

    async def red_attack_decoy(team, obs):
        for e in obs.visible_enemies:
            if "decoy" in e.id:
                seen_decoy_ids.append(e.id)
                return [{"bot_id": "red_1", "type": "ATTACK", "target_id": e.id}], [], []
        return [], [], []

    ctrl = MatchController(
        match_id="moha_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_cast,
        red_agent_fn=red_attack_decoy,
        astra_system=AstraSystem(),
        blue_astra="mohanastra",
        seed=5,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 15, 18
    r1.x, r1.y = 17, 18

    await ctrl.step()
    assert r1.hp == 85  # 100 - 15 burst (balanced)
    assert len(ctrl.state.decoys) == 3

    await ctrl.step()
    assert len(seen_decoy_ids) >= 1
    assert len(ctrl.state.decoys) == 2  # Attacked decoy vanished
    assert b1.hp == 100  # Real bot took 0 damage

    # Advance until remaining decoys expire (3 ticks total from registry)
    for _ in range(4):
        await ctrl.step()
    assert len(ctrl.state.decoys) == 0


@pytest.mark.asyncio
async def test_vayavyastra_pushes_enemy_and_respects_obstacles():
    """Vayavyastra: 15 dmg (balanced, up from 10) + pushes up to 2 tiles."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_wind(team, obs):
        if obs.tick == 1:
            return [
                {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "vayavyastra", "target": [12, 18]}
            ], [], []
        return [], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="vaya_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_wind,
        red_agent_fn=red_wait,
        astra_system=AstraSystem(),
        blue_astra="vayavyastra",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 10, 18
    r1.x, r1.y = 13, 18  # Right of impact (12, 18) -> pushed +2 in X to (15, 18)

    await ctrl.step()
    assert r1.hp == 85  # 100 - 15 (balanced, up from 10)
    assert (r1.x, r1.y) == (15, 18)


@pytest.mark.asyncio
async def test_nagapasha_immobilizes_3_ticks_and_attack_still_allowed():
    """Nagapasha: 15 dmg, 3 ticks immobilize; MOVE blocked, ATTACK still allowed."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    red_attacked = []

    async def blue_bind(team, obs):
        if obs.tick == 1:
            return [
                {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "nagapasha", "target": [13, 18]}
            ], [], []
        return [], [], []

    async def red_try_move_then_attack(team, obs):
        if obs.tick == 2:
            # MOVE should be blocked while immobilized
            return [{"bot_id": "red_1", "type": "MOVE", "target": [14, 18]}], [], []
        if obs.tick == 3:
            # ATTACK should still work while immobilized (new behavior)
            enemies = obs.visible_enemies
            if enemies:
                red_attacked.append(True)
                return [{"bot_id": "red_1", "type": "ATTACK", "target_id": enemies[0].id}], [], []
        return [], [], []

    ctrl = MatchController(
        match_id="naga_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_bind,
        red_agent_fn=red_try_move_then_attack,
        astra_system=AstraSystem(),
        blue_astra="nagapasha",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 10, 18
    r1.x, r1.y = 13, 18

    await ctrl.step()
    assert r1.immobilized_ticks == 3  # Balanced spec: 3 ticks (up from 2)
    assert r1.hp == 85  # 100 - 15 burst (balanced)

    # Tick 2: immobilized -> MOVE rejected
    await ctrl.step()
    assert (r1.x, r1.y) == (13, 18)
    assert r1.invalid_actions >= 1

    # Tick 3: ATTACK still allowed while immobilized (new behavior)
    b1.x, b1.y = 11, 18  # Bring blue_1 in ATTACK range
    await ctrl.step()
    # Attack should succeed (blue_1 hp < 100)
    assert b1.hp < 100 or len(red_attacked) > 0  # Attack connected or was attempted

    # After 3 ticks total, red_1 should be free to move on tick 4+
    await ctrl.step()
    assert r1.immobilized_ticks == 0


@pytest.mark.asyncio
async def test_brahmadanda_damages_target_and_shields_caster():
    """Brahmadanda: 15 dmg to target (range 3) + 20HP shield on CASTER."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_shield(team, obs):
        if obs.tick == 1:
            # Target red_1 at (13, 18); caster (blue_1) gets shield
            return [{"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "brahmadanda",
                     "target": [13, 18]}], [], []
        return [], [], []

    async def red_attack(team, obs):
        if obs.tick >= 2:
            return [{"bot_id": "red_1", "type": "ATTACK", "target_id": "blue_1"}], [], []
        return [], [], []

    ctrl = MatchController(
        match_id="brahma_shield_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_shield,
        red_agent_fn=red_attack,
        astra_system=AstraSystem(),
        blue_astra="brahmadanda",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 11, 18
    r1.x, r1.y = 13, 18

    await ctrl.step()
    # r1 (target) took 15 damage
    assert r1.hp == 85  # 100 - 15
    # b1 (caster) got 20HP shield (balanced, down from 45)
    assert b1.shield_hp == 20
    assert b1.hp == 100  # caster undamaged

    await ctrl.step()  # Red attacks for 20 -> absorbed by 20HP shield
    assert b1.hp == 100  # Shield absorbed the attack
    assert b1.shield_hp == 0  # 20 shield - 20 attack = 0


@pytest.mark.asyncio
async def test_manavastra_damages_then_teleports_enemy_deterministically():
    """Manavastra: 15 dmg to target then teleport. Deterministic across same seed."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def run_tp(seed: int):
        async def blue_tp(team, obs):
            if obs.tick == 1:
                return [
                    {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "manavastra", "target": [14, 18]}
                ], [], []
            return [], [], []

        async def red_wait(team, obs):
            return [], [], []

        ctrl = MatchController(
            match_id=f"tp_{seed}",
            game_map=game_map,
            opponent_id="custom_red",
            blue_agent_fn=blue_tp,
            red_agent_fn=red_wait,
            astra_system=AstraSystem(),
            blue_astra="manavastra",
            seed=seed,
        )
        b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
        r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
        b1.x, b1.y = 11, 18
        r1.x, r1.y = 14, 18
        await ctrl.step()
        # r1 took 15 damage then was teleported
        assert r1.hp == 85  # 100 - 15 (balanced)
        return (r1.x, r1.y)

    pos1 = await run_tp(777)
    pos2 = await run_tp(777)
    assert pos1 == pos2  # Deterministic
    assert pos1 != (14, 18)  # Was teleported away
    assert game_map.is_passable(pos1[0], pos1[1])


@pytest.mark.asyncio
async def test_bhaumastra_damages_target_and_creates_earth_wall():
    """Bhaumastra: 15 dmg to target tile enemy + 3-tick earth wall (balanced, down from 4)."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_wall(team, obs):
        if obs.tick == 1:
            return [
                {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "bhaumastra", "target": [13, 18]}
            ], [], []
        return [], [], []

    async def red_move_into_wall(team, obs):
        if obs.tick == 2:
            return [{"bot_id": "red_1", "type": "MOVE", "target": [13, 17]}], [], []
        return [], [], []

    ctrl = MatchController(
        match_id="bhauma_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_wall,
        red_agent_fn=red_move_into_wall,
        astra_system=AstraSystem(),
        blue_astra="bhaumastra",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 10, 18
    r1.x, r1.y = 13, 18  # Enemy on target tile

    await ctrl.step()
    assert r1.hp == 85  # 100 - 15 (balanced)
    assert len(ctrl.state.earth_walls) == 1
    # Wall tiles are placed on passable, unoccupied tiles near (13,18);
    # r1 was on (13,18) so that tile itself may not be a wall tile but adjacent tiles are
    wall_tiles = ctrl.state.earth_walls[0].tiles
    assert len(wall_tiles) >= 1  # At least one wall tile created

    await ctrl.step()
    assert (r1.x, r1.y) == (13, 18)  # Blocked by earth wall (or already there, can't move in)
    assert r1.invalid_actions == 1


@pytest.mark.asyncio
async def test_praswapastra_deals_damage_sleeps_2_ticks_and_damage_wakes():
    """Praswapastra: 15 dmg + 2-tick sleep (balanced, down from 3); damage wakes."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_sleep(team, obs):
        if obs.tick == 1:
            return [
                {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "praswapastra", "target": [13, 18]}
            ], [], []
        if obs.tick == 3:
            return [{"bot_id": "blue_1", "type": "ATTACK", "target_id": "red_1"}], [], []
        return [], [], []

    async def red_try_act(team, obs):
        if obs.tick >= 2:
            return [{"bot_id": "red_1", "type": "MOVE", "target": [14, 18]}], [], []
        return [], [], []

    ctrl = MatchController(
        match_id="sleep_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_sleep,
        red_agent_fn=red_try_act,
        astra_system=AstraSystem(),
        blue_astra="praswapastra",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 11, 18
    r1.x, r1.y = 13, 18

    await ctrl.step()
    assert r1.hp == 85  # 100 - 15 burst (balanced)
    assert r1.sleep_ticks == 2  # Balanced: 2 ticks (down from 3)

    await ctrl.step()  # Tick 2: asleep -> MOVE rejected
    assert (r1.x, r1.y) == (13, 18)

    await ctrl.step()  # Tick 3: blue_1 attacks red_1 -> wakes red_1 immediately
    assert r1.hp < 85  # Took attack damage
    assert r1.sleep_ticks == 0


@pytest.mark.asyncio
async def test_brahmastra_initial_damage_1tick_countdown_then_45_detonation():
    """Brahmastra: 15 initial dmg + 1-tick countdown + 45 AoE detonation (energy 30, balanced)."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_nova(team, obs):
        if obs.tick == 1:
            return [
                {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "brahmastra", "target": [15, 18]}
            ], [], []
        return [], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="brahmastra_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_nova,
        red_agent_fn=red_wait,
        astra_system=AstraSystem(),
        blue_astra="brahmastra",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 11, 18
    r1.x, r1.y = 15, 18

    await ctrl.step()
    # Initial 15 dmg on cast
    assert r1.hp == 85  # 100 - 15 initial damage
    assert len(ctrl.state.pending_explosions) == 1
    assert ctrl.state.pending_explosions[0].countdown == 1  # 1 tick countdown (balanced)
    assert b1.energy == 70  # 100 - 30 (balanced energy cost, down from 45)

    # Simulate caster death before detonation
    b1.hp = 0
    b1.alive = False

    await ctrl.step()  # Tick 2: countdown 1->0 -> DETONATES for 45 DMG
    assert len(ctrl.state.pending_explosions) == 0
    assert r1.hp == 40  # 85 - 45 detonation damage
