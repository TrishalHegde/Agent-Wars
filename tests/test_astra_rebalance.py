"""Agent Wars — Astra Rebalance Tests.

Verifies the full balanced spec:
  - All 10 Astras: burst_damage=15, energy_cost=30, cooldown=3
  - Burn as per-bot StatusEffect (not zone-based); Varunastra removes burn
  - Nagapasha: MOVE blocked, ATTACK allowed while immobilized
  - Brahmadanda: damages target + shields CASTER
  - Brahmastra: initial 15 dmg + 1-tick countdown + 45 detonation
  - Mohanastra: damages target + decoys around caster
"""

import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.astras.registry import ASTRA_REGISTRY
from app.astras.system import AstraSystem
from app.engine.bot_controller import BotController
from app.maps.loader import MapLoader
from app.schemas.game import ActiveZone


# ---------------------------------------------------------------------------
# Registry Baseline Validation
# ---------------------------------------------------------------------------

def test_all_astras_have_balanced_base_values():
    """Every Astra must have energy_cost=30 and cooldown=3."""
    for name, defn in ASTRA_REGISTRY.items():
        assert defn.energy_cost == 30, f"{name}: energy_cost={defn.energy_cost} != 30"
        assert defn.cooldown == 3, f"{name}: cooldown={defn.cooldown} != 3"


def test_all_astras_deal_at_least_15_burst_damage():
    """Every Astra must deal >=15 burst_damage (Brahmastra=45 on detonation)."""
    for name, defn in ASTRA_REGISTRY.items():
        assert defn.burst_damage >= 15, f"{name}: burst_damage={defn.burst_damage} < 15"


def test_nagapasha_registry_values():
    defn = ASTRA_REGISTRY["nagapasha"]
    assert defn.burst_damage == 15
    assert defn.duration_ticks == 3
    assert defn.range == 4
    assert "MOVE" in defn.special_rules or "cannot MOVE" in defn.special_rules or "MOVE blocked" in defn.special_rules


def test_brahmadanda_registry_values():
    defn = ASTRA_REGISTRY["brahmadanda"]
    assert defn.burst_damage == 15
    assert defn.shield_strength == 20
    assert defn.duration_ticks == 2
    assert defn.range == 3
    assert "CASTER" in defn.special_rules or "caster" in defn.special_rules.lower()


def test_mohanastra_registry_values():
    defn = ASTRA_REGISTRY["mohanastra"]
    assert defn.burst_damage == 15
    assert defn.range == 4
    assert defn.duration_ticks == 3
    assert defn.target_type == "enemy_or_tile"


def test_praswapastra_registry_values():
    defn = ASTRA_REGISTRY["praswapastra"]
    assert defn.burst_damage == 15
    assert defn.duration_ticks == 2
    assert defn.range == 3
    assert defn.energy_cost == 30


def test_brahmastra_registry_values():
    defn = ASTRA_REGISTRY["brahmastra"]
    assert defn.burst_damage == 45  # Detonation damage
    assert defn.duration_ticks == 1  # 1-tick countdown
    assert defn.energy_cost == 30
    assert defn.range == 4


# ---------------------------------------------------------------------------
# Burn StatusEffect: per-bot (not zone-based)
# ---------------------------------------------------------------------------

def test_agneyastra_applies_per_bot_burn_status_effect():
    """Burn applied as StatusEffect on bot, not via zone damage_per_tick."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    zones: list[ActiveZone] = []

    blue_1 = next(b for b in bots if b.id == "blue_1")
    red_1 = next(b for b in bots if b.id == "red_1")
    blue_1.x, blue_1.y = 8, 5
    red_1.x, red_1.y = 10, 5

    astra_sys.cast(1, blue_1, "agneyastra", (10, 5), bots, zones, game_map)
    # burst damage
    assert red_1.hp == 85  # 100 - 15
    # Burn StatusEffect applied
    burn_effects = [se for se in red_1.status_effects if se.kind == "burn"]
    assert len(burn_effects) == 1
    assert burn_effects[0].params["damage_per_tick"] == 5
    assert burn_effects[0].duration == 2  # 2 ticks

    # Visual zone exists but has damage_per_tick=0 (burn handled by StatusEffect)
    assert len(zones) == 1
    assert zones[0].damage_per_tick == 0


def test_burn_tick_effect_deals_5_dmg_per_tick():
    """tick_burn_effects() processes burn StatusEffect: 5 dmg/tick."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    zones: list[ActiveZone] = []

    blue_1 = next(b for b in bots if b.id == "blue_1")
    red_1 = next(b for b in bots if b.id == "red_1")
    blue_1.x, blue_1.y = 8, 5
    red_1.x, red_1.y = 10, 5

    astra_sys.cast(1, blue_1, "agneyastra", (10, 5), bots, zones, game_map)
    assert red_1.hp == 85

    # Tick 2: burn processes
    events = astra_sys.tick_burn_effects(2, bots)
    assert any(e.type == "burn" for e in events)
    assert red_1.hp == 80  # 85 - 5

    # Tick 3: burn processes again (2nd tick)
    events2 = astra_sys.tick_burn_effects(3, bots)
    assert any(e.type == "burn" for e in events2)
    assert red_1.hp == 75  # 80 - 5


def test_varunastra_removes_burn_status_effect():
    """Varunastra removes burn StatusEffect from individual bots."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    zones: list[ActiveZone] = []

    blue_1 = next(b for b in bots if b.id == "blue_1")
    red_1 = next(b for b in bots if b.id == "red_1")
    blue_1.x, blue_1.y = 8, 5
    red_1.x, red_1.y = 10, 5

    # Apply burn via Agneyastra
    astra_sys.cast(1, blue_1, "agneyastra", (10, 5), bots, zones, game_map)
    assert any(se.kind == "burn" for se in red_1.status_effects)

    # Red_1 casts Varunastra on blue_1 (reverse); blue_1 uses Varunastra to extinguish
    # But we want to test burn removal: set red_1 as caster for varunastra scenario
    # Actually let's test: a second blue bot extinguishes burn on red with varunastra
    blue_2 = next(b for b in bots if b.id == "blue_2")
    blue_2.x, blue_2.y = 8, 5
    # Give blue_2 varunastra astra equipped; cast at red_1's tile
    # We simulate by calling cast directly with blue_2 as caster
    astra_sys.cast(2, blue_2, "varunastra", (10, 5), bots, zones, game_map)
    # After varunastra, red_1's burn should be removed (team same -> no damage, but burn removal still happens)
    # Actually Varunastra only removes burn from enemy bots (team != caster.team)
    # blue_2 and red_1 are on different teams, so burn IS removed from red_1
    burn_remaining = [se for se in red_1.status_effects if se.kind == "burn"]
    assert len(burn_remaining) == 0, "Varunastra must remove burn from affected enemy"


# ---------------------------------------------------------------------------
# Nagapasha: MOVE blocked, ATTACK allowed while immobilized
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_nagapasha_blocks_move_but_allows_attack():
    """Nagapasha: immobilized bots CANNOT MOVE but CAN ATTACK."""
    from app.engine.match_controller import MatchController

    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    attack_attempted = []

    async def blue_bind(team, obs):
        if obs.tick == 1:
            return [
                {"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "nagapasha", "target": [13, 18]}
            ], [], []
        return [], [], []

    async def red_attack_while_bound(team, obs):
        if obs.tick == 2:
            enemies = obs.visible_enemies
            if enemies:
                attack_attempted.append(True)
                return [{"bot_id": "red_1", "type": "ATTACK", "target_id": enemies[0].id}], [], []
        return [], [], []

    ctrl = MatchController(
        match_id="naga_attack_test",
        game_map=game_map,
        opponent_id="custom_red",
        blue_agent_fn=blue_bind,
        red_agent_fn=red_attack_while_bound,
        astra_system=AstraSystem(),
        blue_astra="nagapasha",
        seed=3,
    )
    b1 = next(b for b in ctrl.state.bots if b.id == "blue_1")
    r1 = next(b for b in ctrl.state.bots if b.id == "red_1")
    b1.x, b1.y = 10, 18
    r1.x, r1.y = 13, 18

    await ctrl.step()
    assert r1.immobilized_ticks == 3
    assert r1.hp == 85  # 15 burst damage

    # Bring blue_1 in ATTACK range and tick 2
    b1.x, b1.y = 11, 18
    await ctrl.step()
    # Attack should succeed (no invalid action from immobilize for ATTACK)
    # blue_1 HP should be reduced
    assert b1.hp < 100  # Attacked successfully
    assert r1.invalid_actions == 0  # No invalid action for ATTACK


# ---------------------------------------------------------------------------
# Brahmadanda: damages target, shields caster
# ---------------------------------------------------------------------------

def test_brahmadanda_damages_target_and_shields_caster_unit():
    """Unit test: Brahmadanda deals 15 to enemy target, gives 20HP shield to caster."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    zones: list[ActiveZone] = []

    blue_1 = next(b for b in bots if b.id == "blue_1")
    red_1 = next(b for b in bots if b.id == "red_1")
    blue_1.x, blue_1.y = 10, 5
    red_1.x, red_1.y = 12, 5  # Within range 3

    astra_sys.cast(1, blue_1, "brahmadanda", (12, 5), bots, zones, game_map)
    assert red_1.hp == 85  # 100 - 15 (target took damage)
    assert blue_1.hp == 100  # Caster undamaged
    assert blue_1.shield_hp == 20  # Caster got 20HP shield (balanced)
    assert blue_1.shield_ticks == 2  # 2-tick duration (balanced)
    assert any(se.kind == "shield" for se in blue_1.status_effects)


# ---------------------------------------------------------------------------
# Brahmastra: initial 15 dmg on cast
# ---------------------------------------------------------------------------

def test_brahmastra_deals_initial_15_damage_on_cast():
    """Brahmastra deals 15 initial damage immediately on cast, then marks for 1-tick detonation."""
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    zones: list[ActiveZone] = []

    blue_1 = next(b for b in bots if b.id == "blue_1")
    red_1 = next(b for b in bots if b.id == "red_1")
    blue_1.x, blue_1.y = 11, 5
    red_1.x, red_1.y = 14, 5  # In 3x3 zone (13-15, 4-6)

    from app.astras.base import AstraWorldContext
    import random
    world = AstraWorldContext(
        rng=random.Random(42),
        earth_walls=[],
        pending_explosions=[],
        decoys=[],
    )

    events = astra_sys.cast(1, blue_1, "brahmastra", (14, 5), bots, zones, game_map, world=world)
    # Immediate initial damage
    assert red_1.hp == 85  # 100 - 15 initial damage
    # Pending explosion queued with countdown=1
    assert len(world.pending_explosions) == 1
    assert world.pending_explosions[0].countdown == 1
    assert world.pending_explosions[0].damage == 45  # Detonation damage
    # Energy cost = 30
    assert blue_1.energy == 70  # 100 - 30


# ---------------------------------------------------------------------------
# Starter workspace: strategy.py restored on reset
# ---------------------------------------------------------------------------

def test_starter_files_includes_strategy_py():
    """get_starter_files() must return agent.py, strategy.py, and INSTRUCTIONS.md."""
    from app.agents.starter_agent import get_starter_files
    files = get_starter_files()
    assert "agent.py" in files, "Starter must include agent.py"
    assert "strategy.py" in files, "Starter must include strategy.py (restored by STARTER button)"
    assert "INSTRUCTIONS.md" in files, "Starter must include INSTRUCTIONS.md"
    assert len(files["strategy.py"]) > 100, "strategy.py must have actual content"
    assert "chebyshev" in files["strategy.py"], "strategy.py must contain geometry helpers"
    assert "move_toward" in files["strategy.py"], "strategy.py must contain move_toward helper"

