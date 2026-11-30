"""Bhaumastra: Deals 15 damage to enemy on target tile, raises a 3-tile EarthWall.

Balanced spec:
  - 15 burst damage to enemy bot on target tile (if present).
  - Raises 3-tile EarthWall blocking movement and LoS for 3 ticks.
  - target_type remains "tile" (wall is always at target tile).
  - Cooldown 3 ticks, energy cost 30.
"""

import uuid
from typing import List, Optional, Set, Tuple

from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent, EarthWall


class Bhaumastra(AstraAbility):
    name = "bhaumastra"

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
                message=f"{caster.id} raised Bhaumastra earth wall at {list(target)}!",
            )
        ]

        # Deal 15 damage to enemy bot at target tile (before the wall rises)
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
                    message=f"Bhaumastra crushed {hit_bot.id} as the earth rose!",
                )
            )

        if world is None:
            return events

        # Orient 3-tile wall perpendicular to caster -> target axis
        dx = target[0] - caster.x
        dy = target[1] - caster.y
        if abs(dx) >= abs(dy):
            offsets = [(0, -1), (0, 0), (0, 1)]
        else:
            offsets = [(-1, 0), (0, 0), (1, 0)]

        occupied: Set[Tuple[int, int]] = {(b.x, b.y) for b in all_bots if b.alive}
        existing_walls: Set[Tuple[int, int]] = set()
        for ew in world.earth_walls:
            if ew.remaining_ticks > 0:
                existing_walls.update(ew.tiles)

        wall_tiles: List[Tuple[int, int]] = []
        for ox, oy in offsets:
            wx, wy = target[0] + ox, target[1] + oy
            if (
                game_map.is_passable(wx, wy)
                and (wx, wy) not in occupied
                and (wx, wy) not in existing_walls
            ):
                wall_tiles.append((wx, wy))

        if wall_tiles:
            wall = EarthWall(
                id=f"ewall_{uuid.uuid4().hex[:8]}",
                owner_team=caster.team,
                tiles=wall_tiles,
                hp=defn.wall_hp,
                max_hp=defn.wall_hp,
                remaining_ticks=defn.duration_ticks,
            )
            world.earth_walls.append(wall)
            events.append(
                CombatEvent(
                    tick=tick,
                    type="wall",
                    event_code="EARTH_WALL_CREATED",
                    actor_id=caster.id,
                    to_pos=target,
                    astra_name=self.name,
                    message=(
                        f"Bhaumastra erected {len(wall_tiles)} earth wall tiles "
                        f"for {defn.duration_ticks} ticks."
                    ),
                )
            )

        return events
