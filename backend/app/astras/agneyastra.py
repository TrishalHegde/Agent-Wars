"""Agneyastra: Fire-based area burst with per-bot burn status effect.

Balanced spec:
  - 15 burst damage to enemies in 3x3 zone (radius 1).
  - Applies burn StatusEffect (5 dmg/tick × 2 ticks) per enemy bot hit.
  - Fire zone (ActiveZone) created for visual area, but burn damage is
    handled via per-bot StatusEffect (so Varunastra can remove it individually).
  - Cooldown 3 ticks, energy cost 30.
"""

import uuid
from typing import List, Optional, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, StatusEffect


def _area_tiles(center: Tuple[int, int], radius: int, game_map: LoadedMap) -> List[Tuple[int, int]]:
    cx, cy = center
    tiles: List[Tuple[int, int]] = []
    for dx in range(-radius, radius + 1):
        for dy in range(-radius, radius + 1):
            tx, ty = cx + dx, cy + dy
            if game_map.in_bounds(tx, ty):
                tiles.append((tx, ty))
    return tiles


class Agneyastra(AstraAbility):
    name = "agneyastra"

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
                message=f"{caster.id} unleashed Agneyastra at {list(target)}!",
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
                        message=f"Agneyastra scorched {bot.id}!",
                    )
                )
                # Per-bot burn StatusEffect (replaces zone-only burn)
                bot.status_effects = [se for se in bot.status_effects if se.kind != "burn"]
                bot.status_effects.append(
                    StatusEffect(
                        id=f"burn_{bot.id}_{tick}_{uuid.uuid4().hex[:4]}",
                        source_id=caster.id,
                        target_id=bot.id,
                        kind="burn",
                        duration=defn.duration_ticks,
                        start_tick=tick,
                        expiration_tick=tick + defn.duration_ticks,
                        params={"damage_per_tick": defn.dot_damage},
                    )
                )
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="burn",
                        event_code="BOT_BURNING",
                        severity="normal",
                        actor_id=caster.id,
                        target_id=bot.id,
                        to_pos=(bot.x, bot.y),
                        astra_name=self.name,
                        message=(
                            f"{bot.id} is burning! {defn.dot_damage} dmg/tick "
                            f"for {defn.duration_ticks} ticks."
                        ),
                    )
                )

        # Destroy enemy IllusionDecoys in blast
        if world is not None and world.decoys:
            kept = []
            for d in world.decoys:
                if d.owner_team != caster.team and (d.x, d.y) in affected_set:
                    events.append(
                        CombatEvent(
                            tick=tick,
                            type="illusion",
                            event_code="DECOY_DESTROYED",
                            target_id=d.id,
                            to_pos=(d.x, d.y),
                            astra_name="mohanastra",
                            message=f"Illusion decoy {d.id} vanished in Agneyastra blast!",
                        )
                    )
                else:
                    kept.append(d)
            world.decoys[:] = kept

        # Visual fire zone (tiles/remaining_ticks kept for renderer; burn damage via StatusEffect)
        active_zones.append(
            ActiveZone(
                id=f"fire_{uuid.uuid4().hex[:8]}",
                kind="fire",
                astra=self.name,
                owner_team=caster.team,
                tiles=affected,
                remaining_ticks=defn.duration_ticks,
                damage_per_tick=0,  # Burn via per-bot StatusEffect; zone is visual only
            )
        )
        return events
