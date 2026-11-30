"""Comprehensive tests for grid movement, obstacle collision, and intermediate path validation."""

import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
RUNTIME_DIR = ROOT_DIR / "agent-runtime"
for d in (BACKEND_DIR, RUNTIME_DIR):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from runner import execute_agent
from app.agents.baseline_ai import get_baseline_ai
from app.astras.system import AstraSystem
from app.engine.action_validator import ActionValidator
from app.engine.bot_controller import BotController
from app.engine.match_controller import MatchController
from app.maps.loader import MapLoader
from app.schemas.agent import ActionType
from app.schemas.game import TeamId


def test_cannot_jump_through_obstacle_with_multi_tile_move():
    loader = MapLoader()
    game_map = loader.get_map("tactical_arena")
    bots = BotController().spawn_teams(game_map)
    validator = ActionValidator(AstraSystem())

    wall = next(o for o in game_map.definition.obstacles if o.id == "wall_wm")
    blue_1 = bots[0]
    blue_1.x, blue_1.y = wall.x - 1, wall.y + 1

    # Straight 2-tile jump across wall -> (wall.x + 1, wall.y + 1) must be rejected
    v = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "MOVE", "target": [wall.x + 1, wall.y + 1]}],
        bots,
        game_map,
    )
    assert v[0].valid is False
    assert v[0].action.type == ActionType.WAIT
    assert "intermediate tile blocked" in (v[0].reason or "").lower()

    # Diagonal 2-tile jump across wall is also blocked
    v_diag = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "MOVE", "target": [wall.x + 1, wall.y + 3]}],
        bots,
        game_map,
    )
    assert v_diag[0].valid is False
    assert v_diag[0].action.type == ActionType.WAIT


def test_diagonal_and_corner_stepping_around_single_pillar():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    validator = ActionValidator(AstraSystem())

    crate = next(o for o in game_map.definition.obstacles if o.id == "crate_nw1")
    blue_1 = bots[0]
    blue_1.x, blue_1.y = crate.x - 1, crate.y

    # Straight jump across crate is rejected
    v_straight = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "MOVE", "target": [crate.x + 1, crate.y]}],
        bots,
        game_map,
    )
    assert v_straight[0].valid is False

    # Stepping around via (crate.x, crate.y - 1) to (crate.x + 1, crate.y - 1) is valid
    v_around = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "MOVE", "target": [crate.x + 1, crate.y - 1]}],
        bots,
        game_map,
    )
    assert v_around[0].valid is True
    assert v_around[0].action.type == ActionType.MOVE


def test_cannot_move_through_another_living_bot():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    validator = ActionValidator(AstraSystem())

    blue_1 = bots[0]
    red_1 = bots[2]
    blue_1.x, blue_1.y = 4, 5
    red_1.x, red_1.y = 5, 5

    # Cannot jump straight through red_1 to (6, 5)
    v = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "MOVE", "target": [6, 5]}],
        bots,
        game_map,
    )
    assert v[0].valid is False
    assert v[0].action.type == ActionType.WAIT


@pytest.mark.asyncio
async def test_rejected_move_leaves_bot_at_original_position_and_handles_cross_team_conflict():
    loader = MapLoader()
    game_map = loader.get_map("tactical_arena")
    wall = next(o for o in game_map.definition.obstacles if o.id == "wall_wn")
    start_x, start_y = wall.x - 1, wall.y + 1

    async def blue_illegal(team, obs):
        # Attempt to jump straight through wall_wn
        return [{"bot_id": "blue_1", "type": "MOVE", "target": [wall.x + 1, start_y]}], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="obs_reject_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_illegal,
        red_agent_fn=red_wait,
        max_ticks=5,
    )
    blue_1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    blue_1.x, blue_1.y = start_x, start_y

    await ctrl.step()
    # Bot must remain at original position
    assert (blue_1.x, blue_1.y) == (start_x, start_y)
    assert blue_1.invalid_actions == 1

    # Now test cross-team simultaneous move to the exact same empty tile (3, 3)
    red_1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    blue_1.x, blue_1.y = 4, 3
    red_1.x, red_1.y = 2, 3

    async def blue_to_3_3(team, obs):
        return [{"bot_id": "blue_1", "type": "MOVE", "target": [3, 3]}], [], []

    async def red_to_3_3(team, obs):
        return [{"bot_id": "red_1", "type": "MOVE", "target": [3, 3]}], [], []

    ctrl.blue_agent_fn = blue_to_3_3
    ctrl.red_agent_fn = red_to_3_3
    await ctrl.step()

    # Only one bot may occupy (3, 3); they must never share a tile
    assert (blue_1.x, blue_1.y) != (red_1.x, red_1.y)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "map_id", ["open_arena", "ruins", "tactical_arena", "complex_battlefield"]
)
async def test_all_four_maps_never_allow_bots_on_obstacles_or_overlapping(map_id):
    loader = MapLoader()
    game_map = loader.get_map(map_id)
    ai_blue = get_baseline_ai("baseline_tactical")
    ai_red = get_baseline_ai("baseline_tactical")

    async def blue_fn(team, obs):
        return ai_blue.decide(obs.model_dump()), [], []

    async def red_fn(team, obs):
        return ai_red.decide(obs.model_dump()), [], []

    ctrl = MatchController(
        match_id=f"map_check_{map_id}",
        game_map=game_map,
        opponent_id="baseline_tactical",
        blue_agent_fn=blue_fn,
        red_agent_fn=red_fn,
        max_ticks=40,
    )

    while ctrl.state.status == "running":
        await ctrl.step()
        alive_positions = []
        for bot in ctrl.state.bots:
            assert game_map.in_bounds(bot.x, bot.y)
            assert game_map.is_passable(bot.x, bot.y), (
                f"Bot {bot.id} landed on obstacle at {(bot.x, bot.y)} in {map_id}"
            )
            if bot.alive:
                alive_positions.append((bot.x, bot.y))
        assert len(alive_positions) == len(set(alive_positions)), (
            f"Overlapping alive bots on {map_id}: {alive_positions}"
        )


@pytest.mark.asyncio
async def test_participant_code_cannot_bypass_movement_rules():
    loader = MapLoader()
    game_map = loader.get_map("ruins")

    # Malicious participant attempts to jump 10 tiles or mutate obs
    cheating_agent = {
        "agent.py": (
            "def decide(obs):\n"
            "    b1 = obs['friendly_bots'][0]\n"
            "    return [{'bot_id': b1['id'], 'type': 'MOVE', 'target': [18, 10]}]\n"
        )
    }

    async def blue_fn(team, obs):
        return execute_agent(cheating_agent, obs.model_dump())

    async def red_fn(team, obs):
        return [], [], []

    ctrl = MatchController(
        match_id="cheat_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_fn,
        red_agent_fn=red_fn,
        max_ticks=3,
    )
    blue_1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    start_pos = (blue_1.x, blue_1.y)

    await ctrl.step()
    assert (blue_1.x, blue_1.y) == start_pos
    assert blue_1.invalid_actions == 1

