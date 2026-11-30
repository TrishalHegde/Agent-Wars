"""Comprehensive tests for backend-enforced basic movement constraints, feedback, and organizer rules."""

import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.astras.system import AstraSystem
from app.engine.action_validator import ActionValidator
from app.engine.bot_controller import BotController
from app.engine.match_controller import MatchController
from app.engine.movement_system import MovementSystem
from app.maps.loader import MapLoader
from app.schemas.agent import ActionType, BotAction
from app.schemas.game import MovementRulesConfig, TeamId


@pytest.mark.asyncio
async def test_valid_movement_and_success_feedback_in_observation():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    feedback_seen = []

    async def blue_move(team, obs):
        b1 = obs.friendly_bots[0]
        if obs.tick == 2:
            feedback_seen.append(b1.last_move_result)
        if obs.tick == 1:
            return [{"bot_id": b1.id, "type": "MOVE", "target": [b1.position[0] + 1, b1.position[1]]}], [], []
        return [], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController("mv_ok", game_map, "custom_red", blue_move, red_wait, AstraSystem(), seed=1)
    await ctrl.step()
    await ctrl.step()
    assert feedback_seen[0] is not None
    assert feedback_seen[0].success is True
    assert feedback_seen[0].reason_code == "OK"


def test_movement_beyond_bounds_and_range_and_malformed_targets():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map, seed=1)
    validator = ActionValidator(AstraSystem())
    b1 = bots[0]
    b1.x, b1.y = 2, 2

    # Out of bounds
    v_oob = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": b1.id, "type": "MOVE", "target": [-1, 2]}], bots, game_map
    )
    assert v_oob[0].valid is False
    assert v_oob[0].reason_code == "OUT_OF_BOUNDS"

    # Exceeds movement range
    v_rng = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": b1.id, "type": "MOVE", "target": [6, 2]}], bots, game_map
    )
    assert v_rng[0].valid is False
    assert v_rng[0].reason_code == "EXCEEDS_MOVEMENT_RANGE"

    # Malformed target (string / wrong length / float)
    for bad_target in ("invalid", [1], [1.5, 2], None):
        v_bad = validator.validate_team_actions(
            TeamId.BLUE, [{"bot_id": b1.id, "type": "MOVE", "target": bad_target}], bots, game_map
        )
        assert v_bad[0].valid is False
        assert v_bad[0].reason_code == "INVALID_TARGET"


def test_occupied_tiles_and_obstacles_do_not_auto_route():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map, seed=1)
    validator = ActionValidator(AstraSystem())
    b1, b2 = bots[0], bots[1]

    # Occupied tile
    b1.x, b1.y = 4, 4
    b2.x, b2.y = 5, 4
    v_occ = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": b1.id, "type": "MOVE", "target": [5, 4]}], bots, game_map
    )
    assert v_occ[0].valid is False
    assert v_occ[0].reason_code == "OCCUPIED"

    # Obstacle: must reject and NEVER auto-redirect bot around obstacle
    obs = game_map.definition.obstacles[0]
    b1.x, b1.y = obs.x - 1, obs.y
    v_obs = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": b1.id, "type": "MOVE", "target": [obs.x, obs.y]}], bots, game_map
    )
    assert v_obs[0].valid is False
    assert v_obs[0].reason_code == "OBSTACLE"
    assert v_obs[0].action.type == ActionType.WAIT


def test_dead_and_unauthorized_bots_rejected():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map, seed=1)
    validator = ActionValidator(AstraSystem())

    # Dead bot
    bots[0].alive = False
    v_dead = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": "blue_1", "type": "MOVE", "target": [5, 11]}], bots, game_map
    )
    assert any(v.reason_code == "BOT_NOT_ALIVE" and not v.valid for v in v_dead)

    # Unauthorized enemy bot ID submitted by Blue
    v_unauth = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": "red_1", "type": "MOVE", "target": [32, 11]}], bots, game_map
    )
    assert any(v.reason_code == "BOT_NOT_AUTHORIZED" and not v.valid for v in v_unauth)


def test_slow_status_and_organizer_rules_enforced_equally_on_both_teams():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map, seed=1)
    validator = ActionValidator(AstraSystem())

    # Slowed bot restricted to slowed_move_range=1
    bots[0].x, bots[0].y = 10, 10
    bots[0].slowed_ticks = 2
    v_slow = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": "blue_1", "type": "MOVE", "target": [12, 10]}], bots, game_map
    )
    assert v_slow[0].valid is False
    assert v_slow[0].reason_code == "EXCEEDS_MOVEMENT_RANGE"

    # Organizer Manhattan metric rejects diagonal 1-tile move when base_move_range=1
    rules = MovementRulesConfig(base_move_range=1, slowed_move_range=0, distance_metric="manhattan")
    bots[0].slowed_ticks = 0
    bots[2].x, bots[2].y = 20, 20
    v_blue_diag = validator.validate_team_actions(
        TeamId.BLUE, [{"bot_id": "blue_1", "type": "MOVE", "target": [11, 11]}], bots, game_map, movement_rules=rules
    )
    v_red_diag = validator.validate_team_actions(
        TeamId.RED, [{"bot_id": "red_1", "type": "MOVE", "target": [21, 21]}], bots, game_map, movement_rules=rules
    )
    assert v_blue_diag[0].reason_code == "EXCEEDS_MOVEMENT_RANGE"
    assert v_red_diag[0].reason_code == "EXCEEDS_MOVEMENT_RANGE"


def test_atomic_movement_execution_defense_in_depth():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map, seed=1)
    ms = MovementSystem()
    bmap = {b.id: b for b in bots}
    obs = game_map.definition.obstacles[0]
    bmap["blue_1"].x, bmap["blue_1"].y = obs.x - 1, obs.y

    # Even if MovementSystem is called directly with an obstacle/OOB move, it refuses atomically
    ms.execute_moves(
        1,
        [BotAction(bot_id="blue_1", type=ActionType.MOVE, target=(obs.x, obs.y))],
        bmap,
        game_map=game_map,
    )
    assert (bmap["blue_1"].x, bmap["blue_1"].y) == (obs.x - 1, obs.y)
    assert bmap["blue_1"].last_move_result["reason_code"] == "OBSTACLE"


@pytest.mark.asyncio
async def test_movement_failure_feedback_available_in_next_observation():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    seen = []

    async def blue_oob(team, obs):
        b1 = obs.friendly_bots[0]
        if obs.tick == 2:
            seen.append((b1.move_allowance, b1.last_move_result))
        if obs.tick == 1:
            return [{"bot_id": b1.id, "type": "MOVE", "target": [-5, -5]}], [], []
        return [], [], []

    async def red_wait(team, obs):
        return [], [], []

    ctrl = MatchController("fb_test", game_map, "custom_red", blue_oob, red_wait, AstraSystem(), seed=1)
    await ctrl.step()
    await ctrl.step()
    allowance, fb = seen[0]
    assert allowance == 2
    assert fb is not None
    assert fb.success is False
    assert fb.reason_code == "OUT_OF_BOUNDS"

