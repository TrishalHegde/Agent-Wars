"""Praswapastra: Deals 15 damage and puts target to sleep for 2 ticks.

Balanced spec:
  - 15 burst damage to target enemy (range 3, down from 4).
  - Sleep for 2 ticks (down from 3). Any further damage wakes the target.
  - Cooldown 3 ticks, energy cost 30 (down from 35).
"""

from typing import List, Optional, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, StatusEffect


class Praswapastra(AstraAbility):
    name = "praswapastra"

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
                message=f"{caster.id} cast Praswapastra slumber mist at {list(target)}!",
            )
        ]

        hit_bot = next(
            (b for b in all_bots if b.alive and b.team != caster.team and (b.x, b.y) == target),
            None,
        )
        if hit_bot is not None:
            # Deal 15 damage first (may wake from sleep if already sleeping)
            events.extend(
                apply_damage_with_status(
                    tick=tick,
                    target=hit_bot,
                    base_damage=defn.burst_damage,
                    attacker=caster,
                    astra_name=self.name,
                    event_type="damage",
                    message=f"Praswapastra struck {hit_bot.id}!",
                )
            )
            # Only sleep if still alive after damage
            if hit_bot.alive:
                hit_bot.sleep_ticks = max(hit_bot.sleep_ticks, defn.duration_ticks)
                hit_bot.status_effects = [se for se in hit_bot.status_effects if se.kind != "sleep"]
                hit_bot.status_effects.append(
                    StatusEffect(
                        id=f"sleep_{hit_bot.id}_{tick}",
                        source_id=caster.id,
                        target_id=hit_bot.id,
                        kind="sleep",
                        duration=defn.duration_ticks,
                        start_tick=tick,
                        expiration_tick=tick + defn.duration_ticks,
                    )
                )
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="sleep",
                        event_code="BOT_ASLEEP",
                        actor_id=caster.id,
                        target_id=hit_bot.id,
                        to_pos=(hit_bot.x, hit_bot.y),
                        astra_name=self.name,
                        message=f"{hit_bot.id} fell asleep for {defn.duration_ticks} ticks!",
                    )
                )

        return events
