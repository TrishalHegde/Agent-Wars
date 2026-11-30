"""Audit tests for starter SDK movement, team coordination, Astra logic, and backend validation."""

import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
RUNTIME_DIR = os.path.join(ROOT_DIR, "agent-runtime")
for _d in (BACKEND_DIR, RUNTIME_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from app.agents.starter_agent import get_starter_files
from app.astras.system import AstraSystem
from app.engine.action_validator import ActionValidator
from app.maps.loader import LoadedMap
from app.schemas.game import BotState, MapDefinition, ObstacleDef, TeamId, TerrainDef
from runner import execute_agent


def _make_map(width: int = 12, height: int = 10, obstacles=None) -> LoadedMap:
    return LoadedMap(
        MapDefinition(
            id="audit_map",
            name="Audit Map",
            width=width,
            height=height,
            difficulty="standard",
            description="Audit test map",
            terrain=TerrainDef(base="slate"),
            obstacles=obstacles or [],
            spawns={"blue": [(1, 4), (1, 6)], "red": [(10, 4), (10, 6)]},
        )
    )


def _make_obs(
    friendly_bots,
    visible_enemies=None,
    obstacles=None,
    width=12,
    height=10,
):
    return {
        "tick": 1,
        "max_ticks": 120,
        "team_id": "blue",
        "friendly_bots": friendly_bots,
        "visible_enemies": visible_enemies or [],
        "active_zones": [],
        "available_astras": [],
        "map": {
            "id": "audit_map",
            "width": width,
            "height": height,
            "obstacles": obstacles or [],
        },
        "rules": {
            "base_move_range": 2,
            "slowed_move_range": 1,
            "vision_radius": 5,
            "attack_range": 3,
            "attack_damage": 20,
            "attack_energy_cost": 10,
            "attack_cooldown": 1,
            "energy_regen_per_tick": 10,
        },
    }


def _bot_dict(
    bot_id="blue_1",
    pos=(2, 5),
    hp=100,
    energy=100,
    alive=True,
    slowed_ticks=0,
    attack_cooldown=0,
    astra_available=True,
    astra_used=None,
):
    return {
        "id": bot_id,
        "variant": "bot_alpha",
        "position": list(pos),
        "hp": hp,
        "max_hp": 100,
        "energy": energy,
        "max_energy": 100,
        "alive": alive,
        "slowed_ticks": slowed_ticks,
        "attack_cooldown": attack_cooldown,
        "astra_available": astra_available,
        "astra_used": astra_used,
        "astra_cooldowns": {"agneyastra": 0, "varunastra": 0},
    }


def _load_strategy_ns():
    files = get_starter_files()
    ns = {}
    exec(compile(files["agent.py"], "agent.py", "exec"), ns)
    # Map helper names used in tests to the self-contained functions in agent.py
    ns["choose_movement"] = ns["_move_toward"]
    ns["should_use_astra"] = ns["_want_astra"]
    return ns


class TestStarterMovementAndBFS:
    def test_movement_blocked_by_obstacles(self):
        ns = _load_strategy_ns()
        choose_movement = ns["choose_movement"]
        # Wall blocking x=4 from y=0..9 except y=9
        obstacles = [{"x": 4, "y": y, "width": 1, "height": 1, "blocks_movement": True} for y in range(9)]
        map_info = {"width": 12, "height": 10, "obstacles": obstacles}
        nxt = choose_movement((3, 5), (6, 5), 2, map_info, set())
        blocked = {(4, y) for y in range(9)}
        if nxt is not None:
            assert nxt not in blocked
            assert nxt[0] < 4

    def test_movement_blocked_by_enemy_occupied_tiles(self):
        ns = _load_strategy_ns()
        choose_movement = ns["choose_movement"]
        map_info = {"width": 12, "height": 10, "obstacles": []}
        enemy_pos = (4, 5)
        # Bot is 2 tiles away from enemy; must NOT return enemy_pos itself
        nxt = choose_movement((2, 5), enemy_pos, 2, map_info, {enemy_pos})
        assert nxt is not None
        assert nxt != enemy_pos
        assert max(abs(nxt[0] - enemy_pos[0]), abs(nxt[1] - enemy_pos[1])) == 1

    def test_movement_blocked_by_friendly_occupied_tiles(self):
        files = get_starter_files()
        # blue_1 at (3, 5) will move right toward (6, 5); blue_2 at (2, 5) must NOT
        # move onto (3, 5) because ActionValidator treats all current bot positions as occupied.
        obs = _make_obs(
            friendly_bots=[
                _bot_dict("blue_1", pos=(3, 5), attack_cooldown=1),
                _bot_dict("blue_2", pos=(2, 5), attack_cooldown=1),
            ],
            visible_enemies=[
                {"id": "red_1", "variant": "bot_gamma", "position": [7, 5], "hp": 100, "max_hp": 100, "defending": False}
            ],
        )
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors
        by_id = {a["bot_id"]: a for a in actions}
        assert by_id["blue_2"]["type"] == "MOVE"
        assert tuple(by_id["blue_2"]["target"]) != (3, 5)
        assert tuple(by_id["blue_2"]["target"]) != tuple(by_id["blue_1"]["target"])

    def test_paths_around_obstacles(self):
        ns = _load_strategy_ns()
        choose_movement = ns["choose_movement"]
        # Single obstacle directly ahead at (5, 5); bot at (4, 5) wants (6, 5)
        obstacles = [{"x": 5, "y": 5, "width": 1, "height": 1, "blocks_movement": True}]
        map_info = {"width": 12, "height": 10, "obstacles": obstacles}
        nxt = choose_movement((4, 5), (6, 5), 2, map_info, set())
        assert nxt is not None
        assert nxt != (5, 5)
        assert nxt != (6, 5)  # Cannot jump over (5, 5)

    def test_diagonal_and_corner_restrictions(self):
        ns = _load_strategy_ns()
        choose_movement = ns["choose_movement"]
        # Blocked midpoint at (4, 4) between (3, 3) and (5, 5)
        obstacles = [{"x": 4, "y": 4, "width": 1, "height": 1, "blocks_movement": True}]
        map_info = {"width": 12, "height": 10, "obstacles": obstacles}
        nxt = choose_movement((3, 3), (5, 5), 2, map_info, set())
        # Must NOT return (5, 5) because collinear 2-tile diagonal midpoint (4, 4) is blocked
        assert nxt is not None
        assert nxt != (5, 5)
        assert nxt != (4, 4)

    def test_movement_speed_when_slowed(self):
        files = get_starter_files()
        obs = _make_obs(
            friendly_bots=[_bot_dict("blue_1", pos=(2, 5), slowed_ticks=2)],
            visible_enemies=[
                {"id": "red_1", "variant": "bot_gamma", "position": [8, 5], "hp": 100, "max_hp": 100, "defending": False}
            ],
        )
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors
        move = actions[0]
        assert move["type"] == "MOVE"
        tx, ty = move["target"]
        assert max(abs(tx - 2), abs(ty - 5)) == 1

    def test_movement_destinations_do_not_overlap(self):
        files = get_starter_files()
        obs = _make_obs(
            friendly_bots=[
                _bot_dict("blue_1", pos=(2, 4)),
                _bot_dict("blue_2", pos=(2, 6)),
            ],
            visible_enemies=[],
        )
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors
        targets = [tuple(a["target"]) for a in actions if a["type"] == "MOVE"]
        assert len(targets) == len(set(targets))


class TestStarterAstraAudit:
    def test_astra_availability_respected(self):
        ns = _load_strategy_ns()
        should_use_astra = ns["should_use_astra"]
        bot_used = _bot_dict("blue_1", pos=(2, 5), energy=100, astra_available=False, astra_used="agneyastra")
        enemies = [
            {"id": "red_1", "position": [4, 5], "hp": 15},
            {"id": "red_2", "position": [4, 6], "hp": 15},
        ]
        assert should_use_astra(bot_used, enemies) is False

    def test_astra_range_respected(self):
        ns = _load_strategy_ns()
        should_use_astra = ns["should_use_astra"]
        bot = _bot_dict("blue_1", pos=(1, 5), energy=100, astra_available=True)
        # Enemy is 6 tiles away (> range 4), even though HP is low
        far_enemies = [{"id": "red_1", "position": [7, 5], "hp": 10}]
        assert should_use_astra(bot, far_enemies) is False

        # Enemy within range 4 with low HP triggers True
        near_enemies = [{"id": "red_1", "position": [5, 5], "hp": 10}]
        assert should_use_astra(bot, near_enemies) is True

    def test_starter_agent_does_not_spam_astra_every_sighting(self):
        files = get_starter_files()
        obs = _make_obs(
            friendly_bots=[_bot_dict("blue_1", pos=(2, 5), energy=100, astra_available=True)],
            visible_enemies=[
                {"id": "red_1", "variant": "bot_gamma", "position": [4, 5], "hp": 100, "max_hp": 100, "defending": False}
            ],
        )
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors
        # Should use normal ATTACK, not waste one-time Astra on a single full-HP enemy
        assert actions[0]["type"] == "ATTACK"

    def test_consumed_astra_cannot_be_reused_in_engine_or_starter(self):
        game_map = _make_map()
        astra_sys = AstraSystem()
        validator = ActionValidator(astra_sys)

        b1 = BotState(id="blue_1", name="Blue 1", team=TeamId.BLUE, variant="bot_alpha", x=2, y=5, hp=100, energy=100)
        r1 = BotState(id="red_1", name="Red 1", team=TeamId.RED, variant="bot_gamma", x=5, y=5, hp=100, energy=100)

        # First cast succeeds
        verdict1 = validator.validate_team_actions(
            TeamId.BLUE,
            [{"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "agneyastra", "target": [5, 5]}],
            [b1, r1],
            game_map,
        )
        assert verdict1[0].valid is True
        astra_sys.cast(1, b1, "agneyastra", (5, 5), [b1, r1], [], game_map)
        assert b1.astra_available is False

        # Reset cooldown and energy artificially to prove cooldown/energy never restore Astra
        b1.astra_cooldowns["agneyastra"] = 0
        b1.energy = 100
        verdict2 = validator.validate_team_actions(
            TeamId.BLUE,
            [{"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "varunastra", "target": [5, 5]}],
            [b1, r1],
            game_map,
        )
        assert verdict2[0].valid is False
        assert "already consumed" in (verdict2[0].reason or "").lower()

        # Starter TeamAgent also respects astra_available=False and attacks normally
        files = get_starter_files()
        obs = _make_obs(
            friendly_bots=[
                _bot_dict("blue_1", pos=(2, 5), energy=100, astra_available=False, astra_used="agneyastra")
            ],
            visible_enemies=[
                {"id": "red_1", "variant": "bot_gamma", "position": [5, 5], "hp": 15, "max_hp": 100, "defending": False},
                {"id": "red_2", "variant": "bot_delta", "position": [5, 6], "hp": 15, "max_hp": 100, "defending": False},
            ],
        )
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors
        assert actions[0]["type"] == "ATTACK"


class TestBackendInvalidActionRejection:
    def test_backend_rejects_invalid_moves_and_astra_range(self):
        game_map = _make_map(obstacles=[ObstacleDef(id="obs1", type="pillar", x=4, y=5, width=1, height=1, blocks_movement=True)])
        validator = ActionValidator(AstraSystem())

        b1 = BotState(id="blue_1", name="Blue 1", team=TeamId.BLUE, variant="bot_alpha", x=2, y=5, hp=100, energy=100, slowed_ticks=1)
        b2 = BotState(id="blue_2", name="Blue 2", team=TeamId.BLUE, variant="bot_beta", x=2, y=7, hp=100, energy=100)
        r1 = BotState(id="red_1", name="Red 1", team=TeamId.RED, variant="bot_gamma", x=8, y=5, hp=100, energy=100)

        # Slowed b1 trying to move 2 tiles -> rejected
        v_slow = validator.validate_team_actions(
            TeamId.BLUE,
            [{"bot_id": "blue_1", "type": "MOVE", "target": [3, 5]}],
            [b1, b2, r1],
            game_map,
        )
        assert v_slow[0].valid is True  # 1 tile is valid

        v_slow_2 = validator.validate_team_actions(
            TeamId.BLUE,
            [{"bot_id": "blue_1", "type": "MOVE", "target": [4, 5]}],
            [b1, b2, r1],
            game_map,
        )
        assert v_slow_2[0].valid is False

        # b2 trying to move onto b1's tile -> rejected
        v_occ = validator.validate_team_actions(
            TeamId.BLUE,
            [{"bot_id": "blue_2", "type": "MOVE", "target": [2, 5]}],
            [b1, b2, r1],
            game_map,
        )
        assert v_occ[0].valid is False

        # b2 trying to cast Astra out of range (dist 6 > 4) -> rejected
        v_astra = validator.validate_team_actions(
            TeamId.BLUE,
            [{"bot_id": "blue_2", "type": "USE_ASTRA", "astra": "agneyastra", "target": [8, 5]}],
            [b1, b2, r1],
            game_map,
        )
        assert v_astra[0].valid is False
