"""Mohanastra: Deals damage to target, then projects 3 illusion decoys around caster.

Balanced spec:
  - 15 burst damage to target enemy (range 4).
  - Spawns 3 IllusionDecoys around CASTER for 3 ticks.
  - target_type changed from "self" to "enemy_or_tile".
  - Cooldown 3 ticks, energy cost 30.
"""

import time
import uuid
from typing import List, Optional, Set, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, IllusionDecoy


class Mohanastra(AstraAbility):
    name = "mohanastra"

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
                message=f"{caster.id} invoked Mohanastra at {list(target)} — 3 illusions materialized!",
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
                    message=f"Mohanastra struck {hit_bot.id}!",
                )
            )

        if world is None:
            return events

        # Spawn 3 decoys around CASTER
        occupied: Set[Tuple[int, int]] = {
            (b.x, b.y) for b in all_bots if b.alive
        } | {(d.x, d.y) for d in world.decoys}
        for ew in world.earth_walls:
            if ew.remaining_ticks > 0:
                occupied.update(ew.tiles)

        candidates: List[Tuple[int, int]] = []
        for r in (1, 2):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if dx == 0 and dy == 0:
                        continue
                    tx, ty = caster.x + dx, caster.y + dy
                    if (
                        game_map.is_passable(tx, ty)
                        and (tx, ty) not in occupied
                        and (tx, ty) not in candidates
                    ):
                        candidates.append((tx, ty))

        world.rng.shuffle(candidates)
        chosen = candidates[:3]
        now_ms = int(time.time() * 1000)
        expires_at_ms = now_ms + int((defn.duration_seconds or 5.0) * 1000)

        for idx, (dx, dy) in enumerate(chosen):
            decoy_id = f"{caster.id}_decoy_{uuid.uuid4().hex[:6]}"
            world.decoys.append(
                IllusionDecoy(
                    id=decoy_id,
                    owner_id=caster.id,
                    owner_team=caster.team,
                    variant=caster.variant,
                    x=dx,
                    y=dy,
                    facing=caster.facing,
                    remaining_ticks=defn.duration_ticks,
                    expires_at_ms=expires_at_ms,
                )
            )
            events.append(
                CombatEvent(
                    tick=tick,
                    type="illusion",
                    event_code="DECOY_SPAWNED",
                    actor_id=caster.id,
                    target_id=decoy_id,
                    to_pos=(dx, dy),
                    astra_name=self.name,
                    message=f"Mohanastra spawned illusion {idx + 1} at {[dx, dy]}.",
                )
            )

        return events
