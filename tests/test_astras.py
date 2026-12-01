"""Tests for AstraSystem: Agneyastra, Varunastra, cooldowns, energy, and fire extinguishing."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.astras.system import AstraSystem
from app.engine.action_validator import ActionValidator
from app.engine.bot_controller import BotController
from app.maps.loader import MapLoader
from app.schemas.game import ActiveZone, TeamId


def test_agneyastra_damage_cooldown_and_varunastra_extinguish():
    loader = MapLoader()
    game_map = loader.get_map("open_arena")
    bots = BotController().spawn_teams(game_map)
    astra_sys = AstraSystem()
    validator = ActionValidator(astra_sys)

    blue_1 = bots[0]
    red_1 = bots[2]
    blue_1.x, blue_1.y = 8, 5
    red_1.x, red_1.y = 10, 5
    zones: list[ActiveZone] = []

    # Cast Agneyastra
    events = astra_sys.cast(1, blue_1, "agneyastra", (10, 5), bots, zones, game_map)
    assert any(e.type == "astra" and e.astra_name == "agneyastra" for e in events)
    assert red_1.hp == 85  # 100 - 15 burst (balanced spec)
    assert blue_1.energy == 70  # 100 - 30 (balanced energy cost)
    assert blue_1.astra_cooldowns["agneyastra"] == 3  # balanced cooldown
    assert len(zones) == 1
    assert zones[0].kind == "fire"
    # Burn StatusEffect applied to red_1
    assert any(se.kind == "burn" for se in red_1.status_effects)

    # Cooldown prevents immediate recast
    verdict = validator.validate_team_actions(
        TeamId.BLUE,
        [{"bot_id": blue_1.id, "type": "USE_ASTRA", "astra": "agneyastra", "target": [10, 5]}],
        bots,
        game_map,
    )
    assert verdict[0].valid is False

    # Tick burn StatusEffect deals 5 burn damage/tick (not zone-based)
    burn_events = astra_sys.tick_burn_effects(2, bots)
    assert any(e.type == "burn" for e in burn_events)
    assert red_1.hp == 80  # 85 - 5 burn/tick

    # Red casts Varunastra on fire zone -> extinguishes fire and removes burn from blue_1 if in range
    red_1.x, red_1.y = 10, 5
    blue_1.x, blue_1.y = 11, 5
    ext_events = astra_sys.cast(3, red_1, "varunastra", (10, 5), bots, zones, game_map)
    assert any(e.type == "extinguish" for e in ext_events)
    assert blue_1.slowed_ticks == 3
    assert blue_1.hp == 85  # 100 - 15 Varunastra damage
    assert zones[0].remaining_ticks == 0
