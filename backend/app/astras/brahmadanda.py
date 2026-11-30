"""Brahmadanda: Deals 15 damage to target enemy; shields CASTER for 20 HP × 2 ticks.

Balanced spec:
  - 15 burst damage to enemy at target tile (range 3).
  - Applies 20 HP shield to CASTER (not target) for 2 ticks.
  - target_type changed from "self" to "enemy_or_tile".
  - Cooldown 3 ticks, energy cost 30.
"""

from typing import List, Optional, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, StatusEffect


class Brahmadanda(AstraAbility):
    name = "brahmadanda"

    def execute(
        self,
        tick: int,
        caster: BotState,
        target: Tuple[int, int],
        all_bots: List[BotState],
        active_zones: List[ActiveZone],
        game_map: LoadedMap,
        world: Optional[AstraWorldContext] = None,
    ) -> List[CombatEvent]:
        defn = self.definition
        events: List[CombatEvent] = [
            CombatEvent(
                tick=tick,
                type="astra",
                event_code="ASTRA_ACTIVATED",
                severity="major",
                actor_id=caster.id,
                from_pos=(caster.x, caster.y),
                to_pos=target,
                astra_name=self.name,
                message=f"{caster.id} launched Brahmadanda at {list(target)} and raised a barrier!",
            )
        ]

        # Deal 15 damage to enemy at target tile
        hit_bot = next(
            (b for b in all_bots if b.alive and b.team != caster.team and (b.x, b.y) == target),
            None,
        )
        if hit_bot is not None:
            events.extend(
                apply_damage_with_status(
                    tick=tick,
                    target=hit_bot,
                    base_damage=defn.burst_damage,
                    attacker=caster,
                    astra_name=self.name,
                    event_type="damage",
                    message=f"Brahmadanda struck {hit_bot.id}!",
                )
            )

        # Apply shield to CASTER
        caster.shield_hp = defn.shield_strength
        caster.shield_ticks = defn.duration_ticks
        caster.status_effects = [se for se in caster.status_effects if se.kind != "shield"]
        caster.status_effects.append(
            StatusEffect(
                id=f"shield_{caster.id}_{tick}",
                source_id=caster.id,
                target_id=caster.id,
                kind="shield",
                duration=defn.duration_ticks,
                start_tick=tick,
                expiration_tick=tick + defn.duration_ticks,
                params={"shield_strength": defn.shield_strength},
            )
        )
        events.append(
            CombatEvent(
                tick=tick,
                type="shield",
                event_code="SHIELD_CREATED",
                actor_id=caster.id,
                target_id=caster.id,
                to_pos=(caster.x, caster.y),
                astra_name=self.name,
                message=(
                    f"{caster.id} gained {defn.shield_strength} HP shield "
                    f"for {defn.duration_ticks} ticks."
                ),
            )
        )
        return events
