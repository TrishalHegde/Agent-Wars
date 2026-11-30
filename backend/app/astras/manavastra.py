"""Manavastra: Deals 15 damage then teleports target to a deterministic safe nearby tile.

Balanced spec:
  - 15 burst damage to target enemy (range 5).
  - Displaces target to passable tile 3–6 tiles away using match RNG.
  - Cooldown 3 ticks, energy cost 30.
"""

from typing import List, Optional, Set, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.engine.vision_system import tile_distance
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent


class Manavastra(AstraAbility):
    name = "manavastra"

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
                message=f"{caster.id} invoked Manavastra spatial warp at {list(target)}!",
            )
        ]

        hit_bot = next(
            (b for b in all_bots if b.alive and b.team != caster.team and (b.x, b.y) == target),
            None,
        )
        if hit_bot is None:
            return events

        # Deal 15 damage first
        events.extend(
            apply_damage_with_status(
                tick=tick,
                target=hit_bot,
                base_damage=defn.burst_damage,
                attacker=caster,
                astra_name=self.name,
                event_type="damage",
                message=f"Manavastra struck {hit_bot.id} before warping!",
            )
        )

        # Only teleport if still alive
        if not hit_bot.alive:
            return events

        occupied: Set[Tuple[int, int]] = {(b.x, b.y) for b in all_bots if b.alive}
        fire_tiles: Set[Tuple[int, int]] = set()
        for z in active_zones:
            if z.kind == "fire" and z.remaining_ticks > 0:
                fire_tiles.update(z.tiles)
        wall_tiles: Set[Tuple[int, int]] = set()
        if world is not None:
            for ew in world.earth_walls:
                if ew.remaining_ticks > 0:
                    wall_tiles.update(ew.tiles)
            for d in world.decoys:
                occupied.add((d.x, d.y))

        # Deterministic safe nearby tile selection (3..6 tiles away, fallback 1..6)
        candidates: List[Tuple[int, int]] = []
        fallback: List[Tuple[int, int]] = []
        for x in range(max(0, hit_bot.x - 6), min(game_map.width, hit_bot.x + 7)):
            for y in range(max(0, hit_bot.y - 6), min(game_map.height, hit_bot.y + 7)):
                d = tile_distance((hit_bot.x, hit_bot.y), (x, y))
                if d == 0:
                    continue
                if (
                    game_map.is_passable(x, y)
                    and (x, y) not in occupied
                    and (x, y) not in wall_tiles
                    and (x, y) not in fire_tiles
                ):
                    if 3 <= d <= 6:
                        candidates.append((x, y))
                    else:
                        fallback.append((x, y))

        pool = candidates if candidates else fallback
        if not pool:
            return events

        rng = world.rng if world is not None else None
        dest = rng.choice(pool) if rng is not None else pool[0]
        from_pos = (hit_bot.x, hit_bot.y)
        hit_bot.x, hit_bot.y = dest[0], dest[1]

        events.append(
            CombatEvent(
                tick=tick,
                type="teleport",
                event_code="BOT_TELEPORTED",
                actor_id=caster.id,
                target_id=hit_bot.id,
                from_pos=from_pos,
                to_pos=dest,
                astra_name=self.name,
                message=f"Manavastra teleported {hit_bot.id} {list(from_pos)} -> {list(dest)}!",
            )
        )
        return events
