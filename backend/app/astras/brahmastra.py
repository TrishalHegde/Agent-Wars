"""Brahmastra: Deals 15 initial damage, marks zone for 1 tick, then detonates for 45 AoE.

Balanced spec:
  - 15 immediate burst damage to enemies in 3x3 zone on cast.
  - Marks zone with PendingExplosion countdown = 1 tick.
  - After 1 tick: 45 AoE damage to enemies in zone.
  - Countdown reduced from 2 to 1 tick; energy cost 30 (down from 45).
  - Survives caster death.
  - Cooldown 3 ticks.
"""

import uuid
from typing import List, Optional, Tuple

from app.astras.agneyastra import _area_tiles
from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, PendingExplosion

_INITIAL_DAMAGE = 15  # Immediate damage on cast (separate from registry burst_damage=45 detonation)


class Brahmastra(AstraAbility):
    name = "brahmastra"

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
        affected = _area_tiles(target, defn.radius, game_map)
        affected_set = set(affected)

        events: List[CombatEvent] = [
            CombatEvent(
                tick=tick,
                type="astra",
                event_code="ASTRA_ACTIVATED",
                severity="critical",
                actor_id=caster.id,
                from_pos=(caster.x, caster.y),
                to_pos=target,
                astra_name=self.name,
                message=(
                    f"{caster.id} marked {list(target)} for Brahmastra — "
                    f"detonation in {defn.duration_ticks} tick(s)!"
                ),
            )
        ]

        # Immediate 15 HP impact damage to enemies already in zone
        for bot in all_bots:
            if not bot.alive or bot.team == caster.team:
                continue
            if (bot.x, bot.y) in affected_set:
                events.extend(
                    apply_damage_with_status(
                        tick=tick,
                        target=bot,
                        base_damage=_INITIAL_DAMAGE,
                        attacker=caster,
                        astra_name=self.name,
                        event_type="damage",
                        message=f"Brahmastra shockwave struck {bot.id} ({_INITIAL_DAMAGE} initial dmg)!",
                    )
                )

        # Queue detonation explosion (burst_damage = 45 from registry)
        if world is not None:
            world.pending_explosions.append(
                PendingExplosion(
                    id=f"brahma_{uuid.uuid4().hex[:8]}",
                    astra=self.name,
                    owner_team=caster.team,
                    caster_id=caster.id,
                    center=target,
                    tiles=affected,
                    countdown=defn.duration_ticks,  # 1 tick
                    damage=defn.burst_damage,       # 45 on detonation
                )
            )

        return events
