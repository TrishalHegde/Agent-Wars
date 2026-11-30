"""Central authoritative Astra Registry for Agent Wars.

All 10 finalized Astras are defined here as the single source of truth for
metadata, costs, ranges, targeting, status/world effects, and VFX references.

Balance baseline (all Astras):
  - Base damage  : 15 HP
  - Energy cost  : 30
  - Cooldown     : 3 turns
  - Each Astra has damage + a unique secondary effect.
"""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AstraDefinition(BaseModel):
    id: str
    name: str
    display_name: str
    description: str
    icon: str
    energy_cost: int
    range: int
    target_type: Literal["tile", "self", "enemy_or_tile"]
    target_restrictions: str
    area_of_effect: str
    radius: int = 0
    duration_ticks: int = 0
    duration_seconds: Optional[float] = None
    cooldown: int = 3
    burst_damage: int = 0
    dot_damage: int = 0
    shield_strength: int = 0
    push_distance: int = 0
    wall_hp: int = 0
    status_effect: Optional[str] = None
    terrain_interaction: str = "None"
    special_rules: str = "One use per bot per match."
    vfx: str
    available: bool = True


ASTRA_ORDER: List[str] = [
    "agneyastra",
    "varunastra",
    "mohanastra",
    "vayavyastra",
    "nagapasha",
    "brahmadanda",
    "manavastra",
    "bhaumastra",
    "praswapastra",
    "brahmastra",
]


ASTRA_REGISTRY: Dict[str, AstraDefinition] = {
    "agneyastra": AstraDefinition(
        id="agneyastra",
        name="agneyastra",
        display_name="Agneyastra",
        description=(
            "Ignites a 3x3 fire zone at target tile. Deals 15 burst damage and "
            "applies a 2-tick burn status (5 dmg/tick) to each enemy hit."
        ),
        icon="flame",
        energy_cost=30,
        range=4,
        target_type="tile",
        target_restrictions="In-bounds tile within range 4.",
        area_of_effect="3x3 (radius 1)",
        radius=1,
        duration_ticks=2,
        cooldown=3,
        burst_damage=15,
        dot_damage=5,
        status_effect="burn",
        terrain_interaction="Applies per-bot burn status; extinguished by Varunastra.",
        special_rules="One use per bot per match. Target DEFEND halves burst and burn damage.",
        vfx="fire_meteor",
    ),
    "varunastra": AstraDefinition(
        id="varunastra",
        name="varunastra",
        display_name="Varunastra",
        description=(
            "Summons a 3x3 hydro surge at target tile. Deals 15 damage, slows enemies "
            "for 2 ticks, removes burn status effects, and extinguishes fire zones."
        ),
        icon="droplets",
        energy_cost=30,
        range=4,
        target_type="tile",
        target_restrictions="In-bounds tile within range 4.",
        area_of_effect="3x3 (radius 1)",
        radius=1,
        duration_ticks=2,
        cooldown=3,
        burst_damage=15,
        status_effect="slow",
        terrain_interaction="Extinguishes overlapping Agneyastra fire zones. Removes burn status.",
        special_rules="One use per bot per match. Slow reduces move range to 1 tile.",
        vfx="hydro_surge",
    ),
    "mohanastra": AstraDefinition(
        id="mohanastra",
        name="mohanastra",
        display_name="Mohanastra",
        description=(
            "Deals 15 damage to a target enemy and projects 3 indistinguishable "
            "illusion decoys around the caster for 3 ticks. Decoys vanish when hit."
        ),
        icon="sparkles",
        energy_cost=30,
        range=4,
        target_type="enemy_or_tile",
        target_restrictions="Enemy bot or tile within range 4.",
        area_of_effect="Self + 3 adjacent/nearby passable tiles",
        radius=2,
        duration_ticks=3,
        duration_seconds=5.0,
        cooldown=3,
        burst_damage=15,
        status_effect="illusion",
        terrain_interaction="Spawns decoys only on passable, unoccupied tiles near caster.",
        special_rules=(
            "Decoys have 0 HP, deal 0 damage, do not count for scoring, and vanish on hit "
            "or after 3 ticks. Damage deals to actual target; decoys appear around caster."
        ),
        vfx="illusion_mirage",
    ),
    "vayavyastra": AstraDefinition(
        id="vayavyastra",
        name="vayavyastra",
        display_name="Vayavyastra",
        description=(
            "Unleashes a 3x3 wind blast that deals 15 damage and knocks enemies "
            "back up to 2 tiles away from the impact."
        ),
        icon="wind",
        energy_cost=30,
        range=4,
        target_type="tile",
        target_restrictions="In-bounds tile within range 4.",
        area_of_effect="3x3 (radius 1)",
        radius=1,
        cooldown=3,
        burst_damage=15,
        push_distance=2,
        status_effect="knockback",
        terrain_interaction="Stops push before obstacles, earth walls, map bounds, or occupied tiles.",
        special_rules="One use per bot per match.",
        vfx="wind_gale",
    ),
    "nagapasha": AstraDefinition(
        id="nagapasha",
        name="nagapasha",
        display_name="Nagapasha",
        description=(
            "Fires binding serpent coils at a target, dealing 15 damage and "
            "immobilizing them for 3 ticks. ATTACK and USE_ASTRA remain allowed."
        ),
        icon="link",
        energy_cost=30,
        range=4,
        target_type="enemy_or_tile",
        target_restrictions="Enemy bot or tile within range 4.",
        area_of_effect="Single target (tile)",
        radius=0,
        duration_ticks=3,
        cooldown=3,
        burst_damage=15,
        status_effect="immobilize",
        terrain_interaction="None",
        special_rules=(
            "Immobilized bots cannot MOVE; ATTACK and USE_ASTRA remain available. "
            "DEFEND and WAIT always allowed."
        ),
        vfx="serpent_bind",
    ),
    "brahmadanda": AstraDefinition(
        id="brahmadanda",
        name="brahmadanda",
        display_name="Brahmadanda",
        description=(
            "Deals 15 damage to a target enemy (range 3) and raises a sacred "
            "20-HP barrier on the CASTER for 2 ticks that absorbs incoming damage."
        ),
        icon="shield",
        energy_cost=30,
        range=3,
        target_type="enemy_or_tile",
        target_restrictions="Enemy bot or tile within range 3.",
        area_of_effect="Single target + Self (caster shield)",
        radius=0,
        duration_ticks=2,
        cooldown=3,
        burst_damage=15,
        shield_strength=20,
        status_effect="shield",
        terrain_interaction="None",
        special_rules=(
            "Damages target, then shields CASTER (not target). "
            "Shield absorbs damage before bot HP. Expires after 2 ticks or depletion."
        ),
        vfx="golden_barrier",
    ),
    "manavastra": AstraDefinition(
        id="manavastra",
        name="manavastra",
        display_name="Manavastra",
        description=(
            "Deals 15 damage to a targeted enemy and displaces them to a "
            "deterministic safe nearby tile (3–6 tiles away), disrupting positioning."
        ),
        icon="shuffle",
        energy_cost=30,
        range=5,
        target_type="enemy_or_tile",
        target_restrictions="Enemy bot or tile within range 5.",
        area_of_effect="Single target",
        radius=0,
        cooldown=3,
        burst_damage=15,
        status_effect="teleport",
        terrain_interaction="Selects passable, unoccupied, non-fire-zone tile within bounds.",
        special_rules="Deterministic destination selection using match RNG. Damages before teleport.",
        vfx="spatial_warp",
    ),
    "bhaumastra": AstraDefinition(
        id="bhaumastra",
        name="bhaumastra",
        display_name="Bhaumastra",
        description=(
            "Deals 15 damage to any enemy at target tile and raises a 3-tile "
            "earthen wall at target location for 3 ticks blocking movement and LoS."
        ),
        icon="mountain",
        energy_cost=30,
        range=4,
        target_type="tile",
        target_restrictions="In-bounds tile within range 4.",
        area_of_effect="3-tile line perpendicular to cast direction",
        radius=1,
        duration_ticks=3,
        cooldown=3,
        burst_damage=15,
        wall_hp=40,
        status_effect="earth_wall",
        terrain_interaction="Places temporary EarthWall tiles without overwriting existing obstacles or bots.",
        special_rules="Blocks movement, pathfinding, and line of sight until expired. Damages enemy on target tile.",
        vfx="earth_spire",
    ),
    "praswapastra": AstraDefinition(
        id="praswapastra",
        name="praswapastra",
        display_name="Praswapastra",
        description=(
            "Deals 15 damage to an enemy and puts them to sleep for 2 ticks, "
            "preventing all actions. Any further incoming damage wakes the target immediately."
        ),
        icon="moon",
        energy_cost=30,
        range=3,
        target_type="enemy_or_tile",
        target_restrictions="Enemy bot or tile within range 3.",
        area_of_effect="Single target",
        radius=0,
        duration_ticks=2,
        cooldown=3,
        burst_damage=15,
        status_effect="sleep",
        terrain_interaction="None",
        special_rules="Sleeping bots are forced to WAIT. Any damage (>0) or death clears sleep.",
        vfx="slumber_mist",
    ),
    "brahmastra": AstraDefinition(
        id="brahmastra",
        name="brahmastra",
        display_name="Brahmastra",
        description=(
            "Deals 15 initial damage to any enemies in the target zone, then marks "
            "a 3x3 area for 1 tick before detonating for 45 massive area damage. "
            "Survives caster death."
        ),
        icon="sun",
        energy_cost=30,
        range=4,
        target_type="tile",
        target_restrictions="In-bounds tile within range 4.",
        area_of_effect="3x3 (radius 1)",
        radius=1,
        duration_ticks=1,
        cooldown=3,
        burst_damage=45,
        status_effect="pending_explosion",
        terrain_interaction="Visible warning zone on battlefield; initial + detonation AoE damages.",
        special_rules=(
            "Deals 15 dmg immediately on cast to enemies in zone, then 45 AoE on detonation "
            "after 1 tick. Visible to opponents before detonation; survives caster elimination."
        ),
        vfx="celestial_nova",
    ),
}


def get_astra_definition(astra_id: str) -> Optional[AstraDefinition]:
    return ASTRA_REGISTRY.get(astra_id.lower())


def list_astra_definitions() -> List[AstraDefinition]:
    return [ASTRA_REGISTRY[k] for k in ASTRA_ORDER if k in ASTRA_REGISTRY]
