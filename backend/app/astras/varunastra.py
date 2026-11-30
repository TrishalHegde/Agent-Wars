"""Varunastra: Water-based tactical strike that slows, extinguishes fire, and removes burn.

Balanced spec:
  - 15 burst damage to enemies in 3x3 zone (radius 1).
  - Slows affected enemies for 2 ticks.
  - Removes burn StatusEffect from affected enemy bots.
  - Extinguishes overlapping Agneyastra fire zones.
  - Cooldown 3 ticks, energy cost 30.
"""

from typing import List, Optional, Tuple

from app.astras.agneyastra import _area_tiles
from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, StatusEffect


class Varunastra(AstraAbility):
    name = "varunastra"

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
        events: List[CombatEvent] = []
        affected = _area_tiles(target, defn.radius, game_map)
        affected_set = set(affected)

        events.append(
            CombatEvent(
                tick=tick,
                type="astra",
                event_code="ASTRA_ACTIVATED",
                severity="major",
                actor_id=caster.id,
                from_pos=(caster.x, caster.y),
                to_pos=target,
                astra_name=self.name,
                message=f"{caster.id} invoked Varunastra at {list(target)}!",
            )
        )

        # Extinguish overlapping fire zones (visual zones)
        extinguished_count = 0
        for zone in active_zones:
            if zone.kind == "fire" and zone.remaining_ticks > 0:
                before = len(zone.tiles)
                zone.tiles = [t for t in zone.tiles if t not in affected_set]
                if len(zone.tiles) < before:
                    extinguished_count += 1
                    if not zone.tiles:
                        zone.remaining_ticks = 0

        if extinguished_count > 0:
            events.append(
                CombatEvent(
                    tick=tick,
                    type="extinguish",
                    actor_id=caster.id,
                    to_pos=target,
                    astra_name=self.name,
                    message=f"Varunastra extinguished {extinguished_count} fire zone(s)!",
                )
            )

        for bot in all_bots:
            if not bot.alive or bot.team == caster.team:
                continue
            if (bot.x, bot.y) in affected_set:
                # Burst damage
                events.extend(
                    apply_damage_with_status(
                        tick=tick,
                        target=bot,
                        base_damage=defn.burst_damage,
                        attacker=caster,
                        astra_name=self.name,
                        event_type="damage",
                        message=f"Varunastra hit {bot.id}!",
                    )
                )
                # Remove burn StatusEffect (Varunastra extinguishes fire)
                had_burn = any(se.kind == "burn" for se in bot.status_effects)
                bot.status_effects = [se for se in bot.status_effects if se.kind != "burn"]
                if had_burn:
                    events.append(
                        CombatEvent(
                            tick=tick,
                            type="extinguish",
                            event_code="BURN_REMOVED",
                            actor_id=caster.id,
                            target_id=bot.id,
                            to_pos=(bot.x, bot.y),
                            astra_name=self.name,
                            message=f"Varunastra extinguished burn on {bot.id}!",
                        )
                    )
                # Apply slow
                bot.slowed_ticks = max(bot.slowed_ticks, defn.duration_ticks)
                bot.status_effects = [se for se in bot.status_effects if se.kind != "slow"]
                bot.status_effects.append(
                    StatusEffect(
                        id=f"slow_{bot.id}_{tick}",
                        source_id=caster.id,
                        target_id=bot.id,
                        kind="slow",
                        duration=defn.duration_ticks,
                        start_tick=tick,
                        expiration_tick=tick + defn.duration_ticks,
                    )
                )
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="slow",
                        event_code="BOT_SLOWED",
                        severity="normal",
                        actor_id=caster.id,
                        target_id=bot.id,
                        to_pos=(bot.x, bot.y),
                        astra_name=self.name,
                        message=f"{bot.id} slowed by Varunastra for {defn.duration_ticks} ticks.",
                    )
                )

        return events
