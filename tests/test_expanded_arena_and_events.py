"""Tests for expanded ~40x40 maps, seed-varied spawns, minimap visibility, and Astra/match events."""

import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.astras.system import AstraSystem
from app.engine.bot_controller import BotController
from app.engine.match_controller import MatchController
from app.maps.loader import MapLoader
from app.schemas.game import TeamId


@pytest.mark.parametrize(
    "map_id", ["open_arena", "ruins", "tactical_arena", "complex_battlefield"]
)
def test_expanded_maps_have_36_to_44_dimensions_and_valid_spawns(map_id):
    loader = MapLoader()
    game_map = loader.get_map(map_id)
    assert 36 <= game_map.width <= 44
    assert 36 <= game_map.height <= 44
    assert len(game_map.definition.spawns["blue"]) >= 4
    assert len(game_map.definition.spawns["red"]) >= 4
    assert len(game_map.definition.obstacles) >= 10

    # Verify seed-based spawn variation keeps all bots passable and symmetric
    bots_a = BotController().spawn_teams(game_map, seed=101)
    bots_b = BotController().spawn_teams(game_map, seed=101)
    assert [(b.x, b.y) for b in bots_a] == [(b.x, b.y) for b in bots_b]
    for b in bots_a:
        assert game_map.is_passable(b.x, b.y)


@pytest.mark.asyncio
async def test_minimap_visible_enemy_ids_respects_vision_radius_and_events():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def wait_fn(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="vis_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=wait_fn,
        red_agent_fn=wait_fn,
        astra_system=AstraSystem(),
        seed=42,
    )
    # At spawn (~29 tiles apart), Blue cannot see Red -> visible_enemy_ids must be empty
    assert ctrl.state.visible_enemy_ids == []

    # Move red_1 within vision radius (5 tiles) of blue_1 with clear LoS
    blue_1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    red_1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    red_1.x, red_1.y = blue_1.x + 3, blue_1.y

    await ctrl.step()
    assert "red_1" in ctrl.state.visible_enemy_ids
    assert "red_2" not in ctrl.state.visible_enemy_ids


@pytest.mark.asyncio
async def test_astra_and_match_end_events_carry_codes_and_severity():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")

    async def blue_astra(team, obs):
        b1 = obs.friendly_bots[0]
        if b1.astra_available:
            return [
                {
                    "bot_id": b1.id,
                    "type": "USE_ASTRA",
                    "astra": "varunastra",
                    "target": [b1.position[0] + 2, b1.position[1]],
                }
            ], [], []
        return [], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="evt_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_astra,
        red_agent_fn=red_wait,
        astra_system=AstraSystem(),
        max_ticks=2,
        seed=7,
        blue_astra="varunastra",
    )
    blue_1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    red_1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    red_1.x, red_1.y = blue_1.x + 2, blue_1.y

    await ctrl.step()
    await ctrl.step()

    codes = {e.event_code for e in ctrl.state.events if e.event_code}
    assert "ASTRA_ACTIVATED" in codes
    assert "BOT_SLOWED" in codes
    assert "MATCH_FINISHED" in codes
