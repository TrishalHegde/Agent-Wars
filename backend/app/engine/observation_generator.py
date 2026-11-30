"""ObservationGenerator: builds filtered per-team Observations."""

from typing import Dict, List, Optional, Set, Tuple

from app.astras.system import AstraSystem
from app.config import (
    ATTACK_COOLDOWN,
    ATTACK_DAMAGE,
    ATTACK_ENERGY_COST,
    ATTACK_RANGE,
    BASE_MOVE_RANGE,
    ENERGY_REGEN_PER_TICK,
    MAX_TICKS,
    SLOWED_MOVE_RANGE,
    VISION_RADIUS,
)
from app.engine.vision_system import VisionSystem, has_line_of_sight, tile_distance
from app.maps.loader import LoadedMap
from app.schemas.agent import (
    EarthWallObservation,
    FriendlyBotObservation,
    MapObservation,
    MovementFeedback,
    Observation,
    PendingExplosionObservation,
    VisibleEnemyObservation,
    ZoneObservation,
)
from app.schemas.game import (
    ActiveZone,
    BotState,
    EarthWall,
    IllusionDecoy,
    MovementRulesConfig,
    PendingExplosion,
    TeamId,
)


class ObservationGenerator:
    """Generates team observations respecting vision and fog-of-war rules."""

    def __init__(self, vision_system: VisionSystem, astra_system: AstraSystem) -> None:
        self.vision_system = vision_system
        self.astra_system = astra_system

    def generate(
        self,
        tick: int,
        team: TeamId,
        all_bots: List[BotState],
        active_zones: List[ActiveZone],
        game_map: LoadedMap,
        equipped_astras: Optional[Dict[str, str]] = None,
        earth_walls: Optional[List[EarthWall]] = None,
        pending_explosions: Optional[List[PendingExplosion]] = None,
        decoys: Optional[List[IllusionDecoy]] = None,
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> Observation:
        rules = movement_rules or MovementRulesConfig()
        wall_tiles: Set[Tuple[int, int]] = set()
        for ew in earth_walls or []:
            if ew.remaining_ticks > 0:
                wall_tiles.update(ew.tiles)

        def _move_allowance(b: BotState) -> int:
            if not b.alive:
                return 0
            if rules.enforce_status_restrictions and (b.sleep_ticks > 0 or b.immobilized_ticks > 0):
                return 0
            if rules.enforce_status_restrictions and b.slowed_ticks > 0:
                return rules.slowed_move_range
            return rules.base_move_range

        friendlies = [
            FriendlyBotObservation(
                id=b.id,
                variant=b.variant.value,
                position=(b.x, b.y),
                hp=b.hp,
                max_hp=b.max_hp,
                energy=b.energy,
                max_energy=b.max_energy,
                alive=b.alive,
                slowed_ticks=b.slowed_ticks,
                immobilized_ticks=b.immobilized_ticks,
                sleep_ticks=b.sleep_ticks,
                shield_hp=b.shield_hp,
                shield_ticks=b.shield_ticks,
                move_allowance=_move_allowance(b),
                attack_cooldown=b.attack_cooldown,
                astra_available=b.astra_available,
                astra_used=b.astra_used,
                astra_cooldowns=dict(b.astra_cooldowns),
                status_effects=[se.model_dump() for se in b.status_effects],
                last_move_result=(
                    MovementFeedback.model_validate(b.last_move_result)
                    if b.last_move_result is not None
                    else None
                ),
            )
            for b in all_bots
            if b.team == team
        ]

        visible_enemies = [
            VisibleEnemyObservation(
                id=e.id,
                variant=e.variant.value,
                position=(e.x, e.y),
                hp=e.hp,
                max_hp=e.max_hp,
                defending=e.defending,
            )
            for e in self.vision_system.get_visible_enemies(
                team, all_bots, game_map, extra_vision_blocked=wall_tiles
            )
        ]

        # Include visible enemy Mohanastra decoys as indistinguishable enemies
        alive_friendlies = [b for b in all_bots if b.team == team and b.alive]
        for d in decoys or []:
            if d.owner_team == team or d.remaining_ticks <= 0:
                continue
            is_seen = any(
                tile_distance((ally.x, ally.y), (d.x, d.y)) <= self.vision_system.vision_radius
                and has_line_of_sight(
                    (ally.x, ally.y), (d.x, d.y), game_map, extra_vision_blocked=wall_tiles
                )
                for ally in alive_friendlies
            )
            if is_seen:
                visible_enemies.append(
                    VisibleEnemyObservation(
                        id=d.id,
                        variant=d.variant.value,
                        position=(d.x, d.y),
                        hp=100,
                        max_hp=100,
                        defending=False,
                    )
                )

        zones = [
            ZoneObservation(
                kind=z.kind,
                tiles=list(z.tiles),
                remaining_ticks=z.remaining_ticks,
            )
            for z in active_zones
            if z.remaining_ticks > 0
        ]

        wall_obs = [
            EarthWallObservation(
                id=ew.id,
                tiles=list(ew.tiles),
                hp=ew.hp,
                remaining_ticks=ew.remaining_ticks,
            )
            for ew in (earth_walls or [])
            if ew.remaining_ticks > 0
        ]

        exp_obs = [
            PendingExplosionObservation(
                id=exp.id,
                astra=exp.astra,
                center=exp.center,
                tiles=list(exp.tiles),
                countdown=exp.countdown,
            )
            for exp in (pending_explosions or [])
            if exp.countdown > 0
        ]

        obstacles = [
            {
                "id": o.id,
                "type": o.type,
                "x": o.x,
                "y": o.y,
                "width": o.width,
                "height": o.height,
                "blocks_movement": o.blocks_movement,
                "blocks_vision": o.blocks_vision,
            }
            for o in game_map.definition.obstacles
        ]

        equipped_entry = None
        if equipped_astras is not None:
            eq_id = equipped_astras.get(team.value)
            if eq_id:
                ability = self.astra_system.get(eq_id)
                if ability:
                    equipped_entry = ability.catalog_entry()

        return Observation(
            tick=tick,
            max_ticks=MAX_TICKS,
            team_id=team.value,
            equipped_astra=equipped_entry,
            friendly_bots=friendlies,
            visible_enemies=visible_enemies,
            active_zones=zones,
            earth_walls=wall_obs,
            pending_explosions=exp_obs,
            available_astras=self.astra_system.catalog(),
            map=MapObservation(
                id=game_map.id,
                width=game_map.width,
                height=game_map.height,
                obstacles=obstacles,
            ),
            rules={
                "base_move_range": rules.base_move_range,
                "slowed_move_range": rules.slowed_move_range,
                "distance_metric": rules.distance_metric,
                "allow_occupied_tile": rules.allow_occupied_tile,
                "enforce_status_restrictions": rules.enforce_status_restrictions,
                "vision_radius": VISION_RADIUS,
                "attack_range": ATTACK_RANGE,
                "attack_damage": ATTACK_DAMAGE,
                "attack_energy_cost": ATTACK_ENERGY_COST,
                "attack_cooldown": ATTACK_COOLDOWN,
                "energy_regen_per_tick": ENERGY_REGEN_PER_TICK,
            },
        )

