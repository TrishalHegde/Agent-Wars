"""Tests for MapLoader, VisionSystem, ActionValidator, Combat, and MatchController."""

import sys
from pathlib import Path
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.baseline_ai import get_baseline_ai
from app.astras.system import AstraSystem
from app.engine.action_validator import ActionValidator
from app.engine.bot_controller import BotController
from app.engine.match_controller import MatchController
from app.engine.vision_system import VisionSystem
from app.maps.loader import MapLoader
from app.schemas.agent import ActionType
from app.schemas.game import TeamId


def test_all_four_maps_load_and_validate_spawns():
    loader = MapLoader()
    maps = loader.list_maps()
    ids = {m.id for m in maps}
    assert ids == {"open_arena", "ruins", "tactical_arena", "complex_battlefield"}
    for m in maps:
        loaded = loader.get_map(m.id)
        assert loaded.width >= 20
        assert loaded.height >= 14
        for pos in m.spawns["blue"] + m.spawns["red"]:
            assert loaded.is_passable(pos[0], pos[1])


def test_movement_limits_and_collision_validation():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    validator = ActionValidator(AstraSystem())

    # Valid 2-tile move
    b1 = bots[0]
    verdicts = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": b1.id, "type": "MOVE", "target": [b1.x + 2, b1.y]}],
        bots,
        game_map,
    )
    assert verdicts[0].valid is True
    assert verdicts[0].action.type == ActionType.MOVE

    # Exceeds 2-tile move limit -> falls back to WAIT
    verdicts = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": b1.id, "type": "MOVE", "target": [b1.x + 3, b1.y]}],
        bots,
        game_map,
    )
    assert verdicts[0].valid is False
    assert verdicts[0].action.type == ActionType.WAIT

    # Out of bounds -> falls back to WAIT
    verdicts = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": b1.id, "type": "MOVE", "target": [-1, b1.y]}],
        bots,
        game_map,
    )
    assert verdicts[0].valid is False

    # Obstacle collision (dynamically pick an obstacle from open_arena)
    obs = game_map.definition.obstacles[0]
    b1.x, b1.y = obs.x - 1, obs.y
    verdicts = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": b1.id, "type": "MOVE", "target": [obs.x, obs.y]}],
        bots,
        game_map,
    )
    assert verdicts[0].valid is False

    # Bot-to-bot collision
    b2 = bots[1]
    b2.x, b2.y = obs.x - 1, obs.y + 1
    verdicts = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": b1.id, "type": "MOVE", "target": [b2.x, b2.y]}],
        bots,
        game_map,
    )
    assert verdicts[0].valid is False


def test_vision_radius_and_line_of_sight_occlusion():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    vision = VisionSystem(vision_radius=5)

    # Initially spawns are far apart -> no enemies visible
    assert vision.get_visible_enemies(TeamId.BLUE, bots, game_map) == []

    # Place red_1 within 5 tiles, behind a sight-blocking obstacle
    pillar = next(o for o in game_map.definition.obstacles if o.blocks_vision)
    blue_1 = bots[0]
    red_1 = bots[2]
    blue_1.x, blue_1.y = pillar.x - 1, pillar.y
    red_1.x, red_1.y = pillar.x + pillar.width + 1, pillar.y
    assert vision.can_bot_see(blue_1, red_1, game_map) is False

    # Move red_1 to unobstructed tile within radius 5
    red_1.x, red_1.y = blue_1.x, blue_1.y - 2
    assert vision.can_bot_see(blue_1, red_1, game_map) is True


@pytest.mark.asyncio
async def test_full_match_simulation_to_completion():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    ai_blue = get_baseline_ai("baseline_tactical")
    ai_red = get_baseline_ai("baseline_aggressive")

    async def blue_fn(team, obs):
        return ai_blue.decide(obs.model_dump()), [], []

    async def red_fn(team, obs):
        return ai_red.decide(obs.model_dump()), [], []

    controller = MatchController(
        match_id="test_match",
        game_map=game_map,
        opponent_id="baseline_aggressive",
        blue_agent_fn=blue_fn,
        red_agent_fn=red_fn,
        max_ticks=80,
    )

    while controller.state.status == "running":
        await controller.step()

    assert controller.state.status == "completed"
    assert controller.state.results is not None
    assert controller.state.results.winner in ("blue", "red", "draw")
    assert controller.state.results.duration_ticks > 0

