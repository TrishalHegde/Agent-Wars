"""Tests for gameplay balance revision: one-time Astras, normal combat priority, and speed determinism."""

import sys
from pathlib import Path
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.baseline_ai import AstraPolicy, BaselineTacticalAI, get_baseline_ai
from app.astras.system import AstraSystem
from app.engine.action_validator import ActionValidator
from app.engine.bot_controller import BotController
from app.engine.match_controller import MatchController
from app.engine.observation_generator import ObservationGenerator
from app.engine.vision_system import VisionSystem
from app.maps.loader import MapLoader
from app.schemas.agent import ActionType
from app.schemas.game import ActiveZone, TeamId


def test_bot_starts_with_one_astra_and_cannot_reuse_after_consumption():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bot_ctrl = BotController()
    bots = bot_ctrl.spawn_teams(game_map)
    astra_sys = AstraSystem()
    validator = ActionValidator(astra_sys)

    blue_1, blue_2 = bots[0], bots[1]
    red_1 = bots[2]
    assert blue_1.astra_available is True
    assert blue_2.astra_available is True

    blue_1.x, blue_1.y = 8, 5
    red_1.x, red_1.y = 10, 5
    zones: list[ActiveZone] = []

    # 1. Valid first Astra cast
    v1 = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "USE_ASTRA", "astra": "agneyastra", "target": [10, 5]}],
        bots,
        game_map,
    )
    assert v1[0].valid is True
    events = astra_sys.cast(1, blue_1, "agneyastra", (10, 5), bots, zones, game_map)
    assert blue_1.astra_available is False
    assert blue_1.astra_used == "agneyastra"
    assert any("permanently unavailable" in e.message.lower() for e in events)

    # 2. Blue_2 remains independent and still has its Astra available
    assert blue_2.astra_available is True

    # 3. Cooldowns & energy regeneration across many ticks never reset Astra availability
    for _ in range(10):
        bot_ctrl.begin_tick(bots)
    assert blue_1.energy == 100
    assert blue_1.astra_cooldowns["agneyastra"] == 0
    assert blue_1.astra_available is False

    # 4. Attempting to reuse Astra (same or different) is rejected
    v2 = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "USE_ASTRA", "astra": "varunastra", "target": [10, 5]}],
        bots,
        game_map,
    )
    assert v2[0].valid is False
    assert v2[0].action.type == ActionType.WAIT


def test_normal_attacks_remain_available_and_do_not_consume_astra():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    validator = ActionValidator(astra_sys)

    blue_1 = bots[0]
    red_1 = bots[2]
    blue_1.x, blue_1.y = 8, 5
    red_1.x, red_1.y = 10, 5

    # Normal attack before Astra does not consume Astra
    v_atk = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "ATTACK", "target_id": red_1.id}],
        bots,
        game_map,
    )
    assert v_atk[0].valid is True
    assert blue_1.astra_available is True

    # Consume Astra
    astra_sys.cast(1, blue_1, "agneyastra", (10, 5), bots, [], game_map)
    assert blue_1.astra_available is False

    # Normal attack still valid after Astra is consumed
    v_atk2 = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "ATTACK", "target_id": red_1.id}],
        bots,
        game_map,
    )
    assert v_atk2[0].valid is True


def test_observation_reflects_astra_availability():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    obs_gen = ObservationGenerator(VisionSystem(), astra_sys)

    obs1 = obs_gen.generate(1, TeamId.BLUE, bots, [], game_map)
    assert obs1.friendly_bots[0].astra_available is True
    assert obs1.friendly_bots[1].astra_available is True

    astra_sys.cast(1, bots[0], "agneyastra", (bots[0].x, bots[0].y), bots, [], game_map)
    obs2 = obs_gen.generate(2, TeamId.BLUE, bots, [], game_map)
    assert obs2.friendly_bots[0].astra_available is False
    assert obs2.friendly_bots[0].astra_used == "agneyastra"
    assert obs2.friendly_bots[1].astra_available is True


def test_baseline_ai_prioritizes_normal_attack_and_saves_astra_for_tactical_moments():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    obs_gen = ObservationGenerator(VisionSystem(), astra_sys)
    ai = BaselineTacticalAI(astra_policy=AstraPolicy(enabled=True))

    # Ordinary 1v1 engagement: healthy enemy in normal attack range -> AI must ATTACK, not USE_ASTRA
    bots[0].x, bots[0].y = 8, 5
    bots[1].x, bots[1].y = 1, 1  # out of range
    bots[2].x, bots[2].y = 10, 5
    bots[2].hp = 100
    bots[3].x, bots[3].y = 18, 12  # out of vision

    obs = obs_gen.generate(1, TeamId.BLUE, bots, [], game_map).model_dump()
    actions = ai.decide(obs)
    b1_act = next(a for a in actions if a["bot_id"] == "blue_1")
    assert b1_act["type"] == "ATTACK"

    # High-value tactical moment: 2 enemies clustered within 3x3 AOE -> AI uses Astra
    bots[3].x, bots[3].y = 10, 6
    obs_cluster = obs_gen.generate(2, TeamId.BLUE, bots, [], game_map).model_dump()
    actions_cluster = ai.decide(obs_cluster)
    b1_cluster_act = next(a for a in actions_cluster if a["bot_id"] == "blue_1")
    assert b1_cluster_act["type"] == "USE_ASTRA"


@pytest.mark.asyncio
async def test_spectator_speed_does_not_alter_simulation_outcome():
    loader = MapLoader()
    game_map = loader.get_map("ruins")

    async def run_sim(speed: float):
        ai_blue = get_baseline_ai("baseline_tactical")
        ai_red = get_baseline_ai("baseline_aggressive")

        async def blue_fn(team, obs):
            return ai_blue.decide(obs.model_dump()), [], []

        async def red_fn(team, obs):
            return ai_red.decide(obs.model_dump()), [], []

        ctrl = MatchController(
            match_id=f"det_{speed}",
            game_map=game_map,
            opponent_id="baseline_aggressive",
            blue_agent_fn=blue_fn,
            red_agent_fn=red_fn,
            speed=speed,
            max_ticks=60,
            seed=123,
        )
        while ctrl.state.status == "running":
            await ctrl.step()
        return ctrl.state.results

    res_1x = await run_sim(1.0)
    res_4x = await run_sim(4.0)
    assert res_1x is not None and res_4x is not None
    assert res_1x.winner == res_4x.winner
    assert res_1x.duration_ticks == res_4x.duration_ticks
    assert res_1x.blue_remaining_hp == res_4x.blue_remaining_hp
    assert res_1x.red_remaining_hp == res_4x.red_remaining_hp

