"""Core game state, map, bot, and event schemas."""

from enum import Enum
from typing import Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field


class TeamId(str, Enum):
    BLUE = "blue"
    RED = "red"


class BotVariant(str, Enum):
    ALPHA = "bot_alpha"
    BETA = "bot_beta"
    GAMMA = "bot_gamma"
    DELTA = "bot_delta"


class ObstacleDef(BaseModel):
    id: str
    type: Literal["wall", "pillar", "crate", "rock", "ruin"]
    x: int
    y: int
    width: int = 1
    height: int = 1
    blocks_movement: bool = True
    blocks_vision: bool = True


class TerrainPatch(BaseModel):
    x: int
    y: int
    w: int
    h: int
    type: str


class TerrainDef(BaseModel):
    base: str
    patches: List[TerrainPatch] = Field(default_factory=list)


class MapDefinition(BaseModel):
    id: str
    name: str
    width: int
    height: int
    difficulty: str
    description: str
    tactical_notes: str = ""
    terrain: TerrainDef
    obstacles: List[ObstacleDef] = Field(default_factory=list)
    spawns: Dict[str, List[Tuple[int, int]]]


class MovementRulesConfig(BaseModel):
    """Organizer-configurable fundamental movement constraints (no auto-pathfinding)."""

    base_move_range: int = Field(default=2, ge=1, le=5)
    slowed_move_range: int = Field(default=1, ge=0, le=3)
    distance_metric: Literal["chebyshev", "manhattan"] = "chebyshev"
    allow_occupied_tile: bool = False
    enforce_status_restrictions: bool = True


class StatusEffect(BaseModel):
    id: str
    source_id: Optional[str] = None
    target_id: str
    kind: Literal["burn", "slow", "immobilize", "shield", "sleep", "illusion"]
    duration: int
    start_tick: int
    expiration_tick: int
    params: Dict[str, int] = Field(default_factory=dict)


class BotState(BaseModel):
    id: str
    name: str
    team: TeamId
    variant: BotVariant
    x: int
    y: int
    facing: float = 0.0  # radians
    hp: int = 100
    max_hp: int = 100
    energy: int = 100
    max_energy: int = 100
    alive: bool = True
    defending: bool = False
    slowed_ticks: int = 0
    immobilized_ticks: int = 0
    sleep_ticks: int = 0
    shield_hp: int = 0
    shield_ticks: int = 0
    attack_cooldown: int = 0
    astra_available: bool = True
    astra_used: Optional[str] = None
    astra_cooldowns: Dict[str, int] = Field(default_factory=dict)
    status_effects: List[StatusEffect] = Field(default_factory=list)
    damage_dealt: int = 0
    damage_received: int = 0
    actions_executed: int = 0
    invalid_actions: int = 0
    astras_used: int = 0
    last_action: str = "WAIT"
    last_move_result: Optional[Dict[str, object]] = None


class ActiveZone(BaseModel):
    id: str
    kind: Literal["fire", "water"]
    astra: str
    owner_team: TeamId
    tiles: List[Tuple[int, int]]
    remaining_ticks: int
    damage_per_tick: int = 0


class EarthWall(BaseModel):
    id: str
    owner_team: TeamId
    tiles: List[Tuple[int, int]]
    hp: int = 40
    max_hp: int = 40
    remaining_ticks: int = 4


class PendingExplosion(BaseModel):
    id: str
    astra: str = "brahmastra"
    owner_team: TeamId
    caster_id: str
    center: Tuple[int, int]
    tiles: List[Tuple[int, int]]
    countdown: int = 2
    damage: int = 45


class IllusionDecoy(BaseModel):
    id: str
    owner_id: str
    owner_team: TeamId
    variant: BotVariant
    x: int
    y: int
    facing: float = 0.0
    remaining_ticks: int = 6
    expires_at_ms: int = 0


class CombatEvent(BaseModel):
    tick: int
    type: Literal[
        "move", "attack", "astra", "defend", "wait",
        "damage", "burn", "extinguish", "slow", "immobilize",
        "shield", "teleport", "push", "wall", "sleep", "wake",
        "illusion", "explosion", "elimination", "match_end", "error"
    ]
    event_code: Optional[str] = None
    severity: Literal["low", "normal", "major", "critical"] = "normal"
    actor_id: Optional[str] = None
    target_id: Optional[str] = None
    from_pos: Optional[Tuple[int, int]] = None
    to_pos: Optional[Tuple[int, int]] = None
    astra_name: Optional[str] = None
    damage: int = 0
    message: str


class MatchStats(BaseModel):
    winner: Optional[str] = None  # "blue", "red", or "draw"
    loser: Optional[str] = None
    reason: str = ""
    duration_ticks: int = 0
    blue_remaining_hp: int = 0
    red_remaining_hp: int = 0
    blue_damage_dealt: int = 0
    red_damage_dealt: int = 0
    bots: List[BotState] = Field(default_factory=list)


class MatchState(BaseModel):
    match_id: str
    map_id: str
    opponent_id: str
    seed: Optional[int] = None          # Deterministic seed for reproducible matches
    equipped_astras: Dict[str, str] = Field(
        default_factory=lambda: {"blue": "agneyastra", "red": "agneyastra"}
    )
    movement_rules: MovementRulesConfig = Field(default_factory=MovementRulesConfig)
    status: Literal["pending", "running", "paused", "completed", "stopped", "error"] = "pending"
    tick: int = 0
    max_ticks: int = 120
    speed: float = 1.0
    bots: List[BotState] = Field(default_factory=list)
    visible_enemy_ids: List[str] = Field(default_factory=list)
    active_zones: List[ActiveZone] = Field(default_factory=list)
    earth_walls: List[EarthWall] = Field(default_factory=list)
    pending_explosions: List[PendingExplosion] = Field(default_factory=list)
    decoys: List[IllusionDecoy] = Field(default_factory=list)
    events: List[CombatEvent] = Field(default_factory=list)
    logs: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    results: Optional[MatchStats] = None

