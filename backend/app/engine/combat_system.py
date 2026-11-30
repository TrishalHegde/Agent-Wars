"""CombatSystem: resolves DEFEND, ATTACK, and eliminations."""

import math
from typing import Dict, List, Optional

from app.astras.damage import apply_damage_with_status
from app.config import (
    ATTACK_COOLDOWN,
    ATTACK_ENERGY_COST,
)
from app.config import ATTACK_DAMAGE
from app.schemas.agent import ActionType, BotAction
from app.schemas.game import BotState, CombatEvent, IllusionDecoy


class CombatSystem:
    """Resolves combat actions, damage, and eliminations."""

    def apply_defends(
        self,
        tick: int,
        actions: List[BotAction],
        bots_by_id: Dict[str, BotState],
    ) -> List[CombatEvent]:
        events: List[CombatEvent] = []
        for action in actions:
            if action.type != ActionType.DEFEND:
                continue
            bot = bots_by_id.get(action.bot_id)
            if not bot or not bot.alive:
                continue
            bot.defending = True
            bot.actions_executed += 1
            bot.last_action = "DEFEND"
            events.append(
                CombatEvent(
                    tick=tick,
                    type="defend",
                    actor_id=bot.id,
                    message=f"{bot.id} raised defensive shields.",
                )
            )
        return events

    def execute_attacks(
        self,
        tick: int,
        actions: List[BotAction],
        bots_by_id: Dict[str, BotState],
        decoys: Optional[List[IllusionDecoy]] = None,
    ) -> List[CombatEvent]:
        events: List[CombatEvent] = []
        decoy_by_id = {d.id: d for d in decoys} if decoys else {}
        for action in actions:
            if action.type != ActionType.ATTACK or not action.target_id:
                continue
            attacker = bots_by_id.get(action.bot_id)
            if not attacker or not attacker.alive:
                continue

            # Attacking an illusion decoy destroys it without dealing real damage
            if action.target_id in decoy_by_id:
                decoy = decoy_by_id.pop(action.target_id)
                if decoys is not None and decoy in decoys:
                    decoys.remove(decoy)
                attacker.facing = math.atan2(decoy.y - attacker.y, decoy.x - attacker.x)
                attacker.energy -= ATTACK_ENERGY_COST
                attacker.attack_cooldown = ATTACK_COOLDOWN
                attacker.actions_executed += 1
                attacker.last_action = "ATTACK"
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="illusion",
                        event_code="DECOY_DESTROYED",
                        actor_id=attacker.id,
                        target_id=decoy.id,
                        from_pos=(attacker.x, attacker.y),
                        to_pos=(decoy.x, decoy.y),
                        astra_name="mohanastra",
                        message=f"{attacker.id} struck an illusion decoy ({decoy.id}) — it vanished!",
                    )
                )
                continue

            target = bots_by_id.get(action.target_id)
            if not target or not target.alive:
                continue

            attacker.facing = math.atan2(target.y - attacker.y, target.x - attacker.x)
            attacker.energy -= ATTACK_ENERGY_COST
            attacker.attack_cooldown = ATTACK_COOLDOWN
            attacker.actions_executed += 1
            attacker.last_action = "ATTACK"

            events.extend(
                apply_damage_with_status(
                    tick=tick,
                    target=target,
                    base_damage=ATTACK_DAMAGE,
                    attacker=attacker,
                    event_type="attack",
                    from_pos=(attacker.x, attacker.y),
                    to_pos=(target.x, target.y),
                    message=f"{attacker.id} fired on {target.id}.",
                )
            )
        return events

    def process_eliminations(
        self,
        tick: int,
        all_bots: List[BotState],
    ) -> List[CombatEvent]:
        events: List[CombatEvent] = []
        for bot in all_bots:
            if bot.alive and bot.hp <= 0:
                bot.hp = 0
                bot.alive = False
                bot.defending = False
                bot.sleep_ticks = 0
                bot.immobilized_ticks = 0
                bot.shield_hp = 0
                bot.shield_ticks = 0
                bot.status_effects = []
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="elimination",
                        event_code="BOT_ELIMINATED",
                        severity="major",
                        target_id=bot.id,
                        to_pos=(bot.x, bot.y),
                        message=f"{bot.id} ({bot.team.value}) has been eliminated!",
                    )
                )
        return events

