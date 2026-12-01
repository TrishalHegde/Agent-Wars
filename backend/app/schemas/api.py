"""REST API request/response schemas."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.game import MovementRulesConfig


class WorkspaceFilesPayload(BaseModel):
    team_id: str = "team_alpha"
    files: Dict[str, str]


class StartMatchRequest(BaseModel):
    team_id: str = "team_blue"
    red_team_id: str = "team_red"
    map_id: str = "open_arena"
    opponent_id: str = "baseline_tactical"
    speed: float = 1.0
    seed: Optional[int] = None          # Optional deterministic seed; random if None
    blue_astra: str = "agneyastra"
    red_astra: str = "agneyastra"
    movement_rules: Optional[MovementRulesConfig] = None
    files: Optional[Dict[str, str]] = None
    red_files: Optional[Dict[str, str]] = None


class MatchControlRequest(BaseModel):
    action: str  # "pause", "resume", "stop", "speed"
    speed: Optional[float] = None


class SubmitAgentRequest(BaseModel):
    team_id: str = "team_alpha"
    files: Optional[Dict[str, str]] = None


class SubmissionRecord(BaseModel):
    submission_id: str
    team_id: str
    version: int
    code_snapshot: Dict[str, str]
    validation_status: str
    validation_report: str
    lifecycle_status: str = "APPROVED"  # UPLOADED, VALIDATING, TESTING, APPROVED, REJECTED, LOCKED
    is_locked: bool = False
    created_at: str


class OpponentInfo(BaseModel):
    id: str
    name: str
    difficulty: str
    description: str


# ---------------------------------------------------------------------------
# Batch Match Testing (Phase 6)
# ---------------------------------------------------------------------------

class BatchMatchRequest(BaseModel):
    team_id: str = "team_blue"
    red_team_id: str = "team_red"
    opponent_id: str = "baseline_tactical"
    map_id: str = "open_arena"
    num_matches: int = Field(default=5, ge=1, le=50)
    seed_start: Optional[int] = None   # First seed; subsequent seeds are seed_start+i
    blue_astra: str = "agneyastra"
    red_astra: str = "agneyastra"
    movement_rules: Optional[MovementRulesConfig] = None
    blue_submission_id: Optional[str] = None
    red_submission_id: Optional[str] = None
    files: Optional[Dict[str, str]] = None
    red_files: Optional[Dict[str, str]] = None


class BatchMatchResult(BaseModel):
    match_index: int
    seed: int
    winner: Optional[str]       # "blue", "red", or "draw"
    duration_ticks: int
    blue_hp: int
    red_hp: int
    blue_damage_dealt: int = 0
    red_damage_dealt: int = 0
    blue_astras_used: int = 0
    red_astras_used: int = 0
    bots: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None


class BatchMatchResponse(BaseModel):
    batch_id: str
    team_id: str
    opponent_id: str
    map_id: str
    num_matches: int
    status: str                 # "running" | "completed" | "error"
    completed: int = 0
    results: List[BatchMatchResult] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Match Statistics (Phase 7)
# ---------------------------------------------------------------------------

class TeamStats(BaseModel):
    team_id: str
    total_matches: int = 0
    wins: int = 0
    losses: int = 0
    draws: int = 0
    win_rate: float = 0.0
    avg_duration_ticks: float = 0.0
    avg_remaining_hp: float = 0.0
    total_damage_dealt: int = 0
    total_damage_received: int = 0
    total_astras_used: int = 0
    total_eliminations: int = 0
    total_deaths: int = 0

