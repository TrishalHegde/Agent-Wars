"""Aindrastra: Chain-lightning strike that hits primary target and arcs to 1 nearby enemy.

Balanced spec:
  - Energy cost: 30, Cooldown: 3, Range: 4 tiles
  - Damage: 12 per hit
  - Chain reaction: jumps to at most 1 additional alive enemy within 2 tiles of primary target
  - Each target can only be hit once
  - No lingering effect
"""

from typing import List, Optional, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.engine.vision_system import tile_distance
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent

_CHAIN_RADIUS = 2


class Aindrastra(AstraAbility):
    name = "aindrastra"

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
                message=f"{caster.id} unleashed Aindrastra chain lightning at {list(target)}!",
            )
        ]

        # Primary target at target tile
        primary = next(
            (b for b in all_bots if b.alive and b.team != caster.team and (b.x, b.y) == target),
            None,
        )
        if primary is None:
            return events

        primary_pos = (primary.x, primary.y)
        events.extend(
            apply_damage_with_status(
                tick=tick,
                target=primary,
                base_damage=defn.burst_damage,
                attacker=caster,
                astra_name=self.name,
                event_type="damage",
                message=f"Aindrastra struck {primary.id} for {defn.burst_damage} lightning damage!",
            )
        )

        # Chain reaction: jump to at most ONE additional nearby enemy within 2 tiles of primary
        candidates = [
            b
            for b in all_bots
            if b.alive
            and b.team != caster.team
            and b.id != primary.id
            and tile_distance(primary_pos, (b.x, b.y)) <= _CHAIN_RADIUS
        ]
        if candidates:
            secondary = min(
                candidates,
                key=lambda b: (tile_distance(primary_pos, (b.x, b.y)), b.hp, b.id),
            )
            events.append(
                CombatEvent(
                    tick=tick,
                    type="astra",
                    event_code="CHAIN_LIGHTNING",
                    severity="normal",
                    actor_id=caster.id,
                    target_id=secondary.id,
                    from_pos=primary_pos,
                    to_pos=(secondary.x, secondary.y),
                    astra_name=self.name,
                    message=(
                        f"Aindrastra arced from {primary.id} to {secondary.id} "
                        f"({defn.burst_damage} damage)!"
                    ),
                )
            )
            events.extend(
                apply_damage_with_status(
                    tick=tick,
                    target=secondary,
                    base_damage=defn.burst_damage,
                    attacker=caster,
                    astra_name=self.name,
                    event_type="damage",
                    message=f"Aindrastra chain hit {secondary.id}!",
                )
            )

        return events
