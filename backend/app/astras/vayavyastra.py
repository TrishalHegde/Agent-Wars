"""Vayavyastra: Wind blast dealing light damage and pushing enemies away."""

from typing import List, Optional, Set, Tuple

from app.astras.agneyastra import _area_tiles
from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.damage import apply_damage_with_status
from app.maps.loader import LoadedMap
from app.schemas.game import ActiveZone, BotState, CombatEvent


def _sign(v: int) -> int:
    return (v > 0) - (v < 0)


class Vayavyastra(AstraAbility):
    name = "vayavyastra"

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
                message=f"{caster.id} unleashed Vayavyastra gale at {list(target)}!",
            )
        ]

        affected = _area_tiles(target, defn.radius, game_map)
        affected_set = set(affected)

        wall_tiles: Set[Tuple[int, int]] = set()
        if world is not None:
            for ew in world.earth_walls:
                if ew.remaining_ticks > 0:
                    wall_tiles.update(ew.tiles)

        occupied: Set[Tuple[int, int]] = {(b.x, b.y) for b in all_bots if b.alive}

        for bot in all_bots:
            if not bot.alive or bot.team == caster.team:
                continue
            if (bot.x, bot.y) not in affected_set:
                continue

            events.extend(
                apply_damage_with_status(
                    tick=tick,
                    target=bot,
                    base_damage=defn.burst_damage,
                    attacker=caster,
                    astra_name=self.name,
                    event_type="damage",
                    message=f"Vayavyastra wind struck {bot.id}!",
                )
            )

            # Determine push direction away from impact center (or away from caster if on center)
            dx = _sign(bot.x - target[0])
            dy = _sign(bot.y - target[1])
            if dx == 0 and dy == 0:
                dx = _sign(bot.x - caster.x)
                dy = _sign(bot.y - caster.y)
            if dx == 0 and dy == 0:
                dx = 1

            start_pos = (bot.x, bot.y)
            cur_x, cur_y = bot.x, bot.y
            for _ in range(defn.push_distance):
                nx, ny = cur_x + dx, cur_y + dy
                if not game_map.is_passable(nx, ny):
                    break
                if (nx, ny) in wall_tiles:
                    break
                if (nx, ny) in occupied:
                    break
                cur_x, cur_y = nx, ny

            if (cur_x, cur_y) != start_pos:
                occupied.discard(start_pos)
                occupied.add((cur_x, cur_y))
                bot.x, bot.y = cur_x, cur_y
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="push",
                        event_code="BOT_PUSHED",
                        actor_id=caster.id,
                        target_id=bot.id,
                        from_pos=start_pos,
                        to_pos=(cur_x, cur_y),
                        astra_name=self.name,
                        message=f"Vayavyastra pushed {bot.id} {list(start_pos)} -> {[cur_x, cur_y]}.",
                    )
                )

        return events

