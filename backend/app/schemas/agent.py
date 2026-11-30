"""TeamAgent Observation and Action schemas."""

from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    MOVE = "MOVE"
    ATTACK = "ATTACK"
    USE_ASTRA = "USE_ASTRA"
    DEFEND = "DEFEND"
    WAIT = "WAIT"


class BotAction(BaseModel):
    bot_id: str
    type: ActionType = ActionType.WAIT
    target: Optional[Tuple[int, int]] = None
    target_id: Optional[str] = None
    astra: Optional[str] = None


class MovementFeedback(BaseModel):
    success: bool
    reason_code: str
    message: str
    requested_target: Optional[Tuple[int, int]] = None
    tick: int = 0


class FriendlyBotObservation(BaseModel):
    id: str
    variant: str
    position: Tuple[int, int]
    hp: int
    max_hp: int
    energy: int
    max_energy: int
    alive: bool
    slowed_ticks: int
    immobilized_ticks: int = 0
    sleep_ticks: int = 0
    shield_hp: int = 0
    shield_ticks: int = 0
    move_allowance: int = 2
    attack_cooldown: int
    astra_available: bool
    astra_used: Optional[str] = None
    astra_cooldowns: Dict[str, int]
    status_effects: List[Dict[str, Any]] = Field(default_factory=list)
    last_move_result: Optional[MovementFeedback] = None


class VisibleEnemyObservation(BaseModel):
    id: str
    variant: str
    position: Tuple[int, int]
    hp: int
    max_hp: int
    defending: bool


class ZoneObservation(BaseModel):
    kind: Literal["fire", "water"]
    tiles: List[Tuple[int, int]]
    remaining_ticks: int


class AstraCatalogEntry(BaseModel):
    id: str = ""
    name: str
    display_name: str = ""
    energy_cost: int
    cooldown: int
    range: int
    radius: int
    target_type: str = "tile"
    area_of_effect: str = "3x3 (radius 1)"
    duration_ticks: int = 0
    status_effect: Optional[str] = None
    description: str
    icon: str = "sparkles"
    vfx: str = ""


class EarthWallObservation(BaseModel):
    id: str
    tiles: List[Tuple[int, int]]
    hp: int
    remaining_ticks: int


class PendingExplosionObservation(BaseModel):
    id: str
    astra: str
    center: Tuple[int, int]
    tiles: List[Tuple[int, int]]
    countdown: int


class MapObservation(BaseModel):
    id: str
    width: int
    height: int
    obstacles: List[Dict[str, Any]]


class Observation(BaseModel):
    tick: int
    max_ticks: int
    team_id: str
    equipped_astra: Optional[AstraCatalogEntry] = None
    friendly_bots: List[FriendlyBotObservation]
    visible_enemies: List[VisibleEnemyObservation]
    active_zones: List[ZoneObservation] = Field(default_factory=list)
    earth_walls: List[EarthWallObservation] = Field(default_factory=list)
    pending_explosions: List[PendingExplosionObservation] = Field(default_factory=list)
    available_astras: List[AstraCatalogEntry] = Field(default_factory=list)
    map: MapObservation
    rules: Dict[str, Any]

