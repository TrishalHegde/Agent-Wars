"""Shared damage & status-effect resolution for normal attacks, Astras, and zones."""

from typing import List, Optional

from app.config import DEFEND_DAMAGE_MULTIPLIER
from app.schemas.game import BotState, CombatEvent


def apply_damage_with_status(
    tick: int,
    target: BotState,
    base_damage: int,
    attacker: Optional[BotState] = None,
    astra_name: Optional[str] = None,
    event_type: str = "damage",
    message: Optional[str] = None,
    from_pos: Optional[tuple] = None,
    to_pos: Optional[tuple] = None,
) -> List[CombatEvent]:
    """Apply DEFEND reduction, Brahmadanda shield absorption, HP damage, and Praswapastra wake-up."""
    events: List[CombatEvent] = []
    mitigated = int(base_damage * (DEFEND_DAMAGE_MULTIPLIER if target.defending else 1.0))

    absorbed = 0
    hp_damage = mitigated
    if target.shield_hp > 0 and mitigated > 0:
        absorbed = min(target.shield_hp, mitigated)
        target.shield_hp -= absorbed
        hp_damage = mitigated - absorbed
        if target.shield_hp == 0:
            target.shield_ticks = 0
            target.status_effects = [
                se for se in target.status_effects if se.kind != "shield"
            ]
        events.append(
            CombatEvent(
                tick=tick,
                type="shield",
                event_code="SHIELD_ABSORBED",
                severity="normal",
                actor_id=attacker.id if attacker else None,
                target_id=target.id,
                to_pos=(target.x, target.y),
                astra_name="brahmadanda",
                damage=absorbed,
                message=f"{target.id}'s Brahmadanda shield absorbed {absorbed} DMG ({target.shield_hp} shield left).",
            )
        )

    if hp_damage > 0:
        target.hp = max(0, target.hp - hp_damage)
        target.damage_received += hp_damage
        if attacker is not None:
            attacker.damage_dealt += hp_damage

    # Praswapastra: any incoming damage (> 0) wakes a sleeping bot immediately
    if mitigated > 0 and target.sleep_ticks > 0:
        target.sleep_ticks = 0
        target.status_effects = [
            se for se in target.status_effects if se.kind != "sleep"
        ]
        events.append(
            CombatEvent(
                tick=tick,
                type="wake",
                event_code="BOT_WOKEN",
                severity="normal",
                target_id=target.id,
                to_pos=(target.x, target.y),
                astra_name="praswapastra",
                message=f"{target.id} was woken up by incoming damage!",
            )
        )

    if message or hp_damage > 0 or event_type == "attack":
        events.append(
            CombatEvent(
                tick=tick,
                type=event_type,  # type: ignore[arg-type]
                event_code="ATTACK_RESOLVED" if event_type == "attack" else "DAMAGE_APPLIED",
                severity="normal",
                actor_id=attacker.id if attacker else None,
                target_id=target.id,
                from_pos=from_pos,
                to_pos=to_pos or (target.x, target.y),
                astra_name=astra_name,
                damage=hp_damage,
                message=message or f"{target.id} took {hp_damage} DMG.",
            )
        )

    return events

