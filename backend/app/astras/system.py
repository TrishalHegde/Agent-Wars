"""AstraSystem: central dispatcher, registry bridge, and world-effect tick processor."""

from typing import Dict, List, Optional, Tuple

from app.astras.agneyastra import Agneyastra
from app.astras.base import AstraAbility, AstraWorldContext
from app.astras.bhaumastra import Bhaumastra
from app.astras.brahmadanda import Brahmadanda
from app.astras.brahmastra import Brahmastra
from app.astras.damage import apply_damage_with_status
from app.astras.manavastra import Manavastra
from app.astras.mohanastra import Mohanastra
from app.astras.nagapasha import Nagapasha
from app.astras.praswapastra import Praswapastra
from app.astras.registry import ASTRA_ORDER, get_astra_definition, list_astra_definitions
from app.astras.varunastra import Varunastra
from app.astras.vayavyastra import Vayavyastra
from app.maps.loader import LoadedMap
from app.schemas.agent import AstraCatalogEntry
from app.schemas.game import (
    ActiveZone,
    BotState,
    CombatEvent,
    EarthWall,
    IllusionDecoy,
    PendingExplosion,
)


class AstraSystem:
    """Manages all 10 registered Astras and active battlefield world effects."""

    def __init__(self) -> None:
        self._abilities: Dict[str, AstraAbility] = {}
        for ability_cls in (
            Agneyastra,
            Varunastra,
            Mohanastra,
            Vayavyastra,
            Nagapasha,
            Brahmadanda,
            Manavastra,
            Bhaumastra,
            Praswapastra,
            Brahmastra,
        ):
            self.register(ability_cls())

    def register(self, ability: AstraAbility) -> None:
        self._abilities[ability.name.lower()] = ability

    def get(self, name: str) -> Optional[AstraAbility]:
        return self._abilities.get(name.lower())

    def is_valid_astra(self, name: str) -> bool:
        return name.lower() in self._abilities

    def catalog(self) -> List[AstraCatalogEntry]:
        return [
            self._abilities[k].catalog_entry()
            for k in ASTRA_ORDER
            if k in self._abilities
        ]

    def registry_definitions(self):
        return list_astra_definitions()

    def cast(
        self,
        tick: int,
        caster: BotState,
        astra_name: str,
        target: Tuple[int, int],
        all_bots: List[BotState],
        active_zones: List[ActiveZone],
        game_map: LoadedMap,
        world: Optional[AstraWorldContext] = None,
    ) -> List[CombatEvent]:
        ability = self.get(astra_name)
        if not ability:
            return []
        caster.energy -= ability.energy_cost
        caster.astra_available = False
        caster.astra_used = ability.name
        caster.astra_cooldowns[ability.name] = ability.cooldown
        caster.astras_used += 1
        caster.actions_executed += 1
        caster.last_action = f"USE_ASTRA:{ability.name}"
        events = ability.execute(
            tick, caster, target, all_bots, active_zones, game_map, world=world
        )
        events.append(
            CombatEvent(
                tick=tick,
                type="astra",
                actor_id=caster.id,
                astra_name=ability.name,
                message=(
                    f"{caster.id} consumed {ability.definition.display_name}. "
                    "Astra permanently unavailable for this match."
                ),
            )
        )
        return events

    def tick_burn_effects(
        self,
        tick: int,
        all_bots: List[BotState],
    ) -> List[CombatEvent]:
        """Process per-bot burn StatusEffect damage each tick.

        Agneyastra now applies burn as a StatusEffect (not zone-based damage)
        so Varunastra can remove burn from individual bots.
        """
        events: List[CombatEvent] = []
        for bot in all_bots:
            if not bot.alive:
                continue
            burn_effects = [se for se in bot.status_effects if se.kind == "burn"]
            for se in burn_effects:
                dmg_per_tick = se.params.get("damage_per_tick", 5) if se.params else 5
                if dmg_per_tick > 0:
                    events.extend(
                        apply_damage_with_status(
                            tick=tick,
                            target=bot,
                            base_damage=dmg_per_tick,
                            attacker=None,
                            astra_name="agneyastra",
                            event_type="burn",
                            message=f"{bot.id} took {dmg_per_tick} burn damage (tick {tick}).",
                        )
                    )
        return events

    def tick_zones(
        self,
        tick: int,
        all_bots: List[BotState],
        active_zones: List[ActiveZone],
    ) -> List[CombatEvent]:
        events: List[CombatEvent] = []
        remaining: List[ActiveZone] = []

        for zone in active_zones:
            if zone.remaining_ticks <= 0 or not zone.tiles:
                continue
            tile_set = set(zone.tiles)
            if zone.damage_per_tick > 0:
                for bot in all_bots:
                    if not bot.alive or bot.team == zone.owner_team:
                        continue
                    if (bot.x, bot.y) in tile_set:
                        events.extend(
                            apply_damage_with_status(
                                tick=tick,
                                target=bot,
                                base_damage=zone.damage_per_tick,
                                attacker=None,
                                astra_name=zone.astra,
                                event_type="burn",
                                message=f"{bot.id} took burn DMG from {zone.astra}.",
                            )
                        )
            zone.remaining_ticks -= 1
            if zone.remaining_ticks > 0:
                remaining.append(zone)

        active_zones[:] = remaining
        return events

    def tick_world_effects(
        self,
        tick: int,
        all_bots: List[BotState],
        active_zones: List[ActiveZone],
        earth_walls: List[EarthWall],
        pending_explosions: List[PendingExplosion],
        decoys: List[IllusionDecoy],
    ) -> List[CombatEvent]:
        """Advance all persistent world effects by 1 tick and clean up expired ones."""
        events = self.tick_burn_effects(tick, all_bots)
        events += self.tick_zones(tick, all_bots, active_zones)

        # 1. EarthWalls (Bhaumastra)
        kept_walls: List[EarthWall] = []
        for wall in earth_walls:
            wall.remaining_ticks -= 1
            if wall.remaining_ticks > 0 and wall.hp > 0:
                kept_walls.append(wall)
            else:
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="wall",
                        event_code="EARTH_WALL_EXPIRED",
                        astra_name="bhaumastra",
                        message="Bhaumastra earth wall crumbled.",
                    )
                )
        earth_walls[:] = kept_walls

        # 2. PendingExplosions (Brahmastra)
        kept_explosions: List[PendingExplosion] = []
        bots_by_id = {b.id: b for b in all_bots}
        for exp in pending_explosions:
            exp.countdown -= 1
            if exp.countdown > 0:
                kept_explosions.append(exp)
                continue

            # Detonate! Applies to bots currently in exp.tiles at detonation time
            tile_set = set(exp.tiles)
            caster = bots_by_id.get(exp.caster_id)
            events.append(
                CombatEvent(
                    tick=tick,
                    type="explosion",
                    event_code="BRAHMASTRA_DETONATED",
                    severity="critical",
                    actor_id=exp.caster_id,
                    to_pos=exp.center,
                    astra_name=exp.astra,
                    message=f"BRAHMASTRA DETONATED at {list(exp.center)}!",
                )
            )
            for bot in all_bots:
                if not bot.alive or bot.team == exp.owner_team:
                    continue
                if (bot.x, bot.y) in tile_set:
                    events.extend(
                        apply_damage_with_status(
                            tick=tick,
                            target=bot,
                            base_damage=exp.damage,
                            attacker=caster,
                            astra_name=exp.astra,
                            event_type="damage",
                            message=f"Brahmastra devastated {bot.id}!",
                        )
                    )
        pending_explosions[:] = kept_explosions

        # 3. IllusionDecoys (Mohanastra)
        kept_decoys: List[IllusionDecoy] = []
        for decoy in decoys:
            decoy.remaining_ticks -= 1
            if decoy.remaining_ticks > 0:
                kept_decoys.append(decoy)
            else:
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="illusion",
                        event_code="DECOY_EXPIRED",
                        target_id=decoy.id,
                        to_pos=(decoy.x, decoy.y),
                        astra_name="mohanastra",
                        message=f"Illusion {decoy.id} faded away.",
                    )
                )
        decoys[:] = kept_decoys

        return events
