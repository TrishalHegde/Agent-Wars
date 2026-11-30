"""Nagapasha: Serpent-binding Astra — deals 15 damage and immobilizes for 3 ticks.

Balanced spec:
  - 15 burst damage to target enemy (range 4).
  - Immobilizes for 3 ticks (up from 2).
  - Immobilized bots CANNOT MOVE but CAN still ATTACK and USE_ASTRA.
  - Cooldown 3 ticks, energy cost 30.
"""

from typing import List, Optional, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, StatusEffect


class Nagapasha(AstraAbility):
    name = "nagapasha"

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
                message=f"{caster.id} launched Nagapasha serpent coils at {list(target)}!",
            )
        ]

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
                    message=f"Nagapasha struck {hit_bot.id}!",
                )
            )
            hit_bot.immobilized_ticks = max(hit_bot.immobilized_ticks, defn.duration_ticks)
            hit_bot.status_effects = [
                se for se in hit_bot.status_effects if se.kind != "immobilize"
            ]
            hit_bot.status_effects.append(
                StatusEffect(
                    id=f"immob_{hit_bot.id}_{tick}",
                    source_id=caster.id,
                    target_id=hit_bot.id,
                    kind="immobilize",
                    duration=defn.duration_ticks,
                    start_tick=tick,
                    expiration_tick=tick + defn.duration_ticks,
                )
            )
            events.append(
                CombatEvent(
                    tick=tick,
                    type="immobilize",
                    event_code="BOT_IMMOBILIZED",
                    actor_id=caster.id,
                    target_id=hit_bot.id,
                    to_pos=(hit_bot.x, hit_bot.y),
                    astra_name=self.name,
                    message=(
                        f"{hit_bot.id} immobilized by Nagapasha for {defn.duration_ticks} ticks! "
                        "(MOVE blocked; ATTACK and USE_ASTRA still allowed)"
                    ),
                )
            )

        return events
