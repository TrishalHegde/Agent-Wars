"""Authentication, Astra Allotment, and PvP Matchmaking schemas."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=4, max_length=128)
    team_name: str = Field(..., min_length=2, max_length=48)
    callsign: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserStats(BaseModel):
    wins: int = 0
    losses: int = 0
    draws: int = 0
    total_matches: int = 0
    rating: int = 1200


class UserProfile(BaseModel):
    user_id: str
    username: str
    team_name: str
    callsign: str
    avatar: str
    role: str = "player"  # "player" or "admin"
    status: str = "active"  # "active", "disqualified", "suspended"
    submission_locked: bool = False
    locked_submission_id: Optional[str] = None
    allotted_astra: str
    allotment_method: str  # "quiz", "random", or "default"
    title: str
    stats: UserStats
    created_at: str
    token: Optional[str] = None


class AuthResponse(BaseModel):
    success: bool
    token: str
    user: UserProfile
    message: str = "Success"


class AstraAllotmentRequest(BaseModel):
    method: str  # "quiz" or "random"
    selected_astra: Optional[str] = None  # if determined or rolled
    quiz_answers: Optional[Dict[str, str]] = None


class AstraAllotmentResult(BaseModel):
    astra: str
    name: str
    sanskrit_name: str
    element: str
    affinity_title: str
    description: str
    tactical_role: str
    method: str
    allotted_at: str


class CreatePvPRoomRequest(BaseModel):
    map_id: str = "open_arena"
    astra: Optional[str] = None
    files: Optional[Dict[str, str]] = None


class JoinPvPRoomRequest(BaseModel):
    room_code: str
    astra: Optional[str] = None
    files: Optional[Dict[str, str]] = None


class PvPRoomInfo(BaseModel):
    room_code: str
    host_user_id: str
    host_username: str
    host_team_name: str
    host_astra: str
    guest_user_id: Optional[str] = None
    guest_username: Optional[str] = None
    guest_team_name: Optional[str] = None
    guest_astra: Optional[str] = None
    map_id: str
    status: str  # "waiting", "ready", "running", "completed", "cancelled"
    match_id: Optional[str] = None
    winner: Optional[str] = None
    created_at: str
    updated_at: str


# ---------------------------------------------------------------------------
# Event Operations, Admin & Organizer Dashboard (WS-04, WS-05, WS-06)
# ---------------------------------------------------------------------------

class EventConfig(BaseModel):
    event_name: str = "Agent Wars V1 Championship"
    registration_open: bool = True
    submissions_locked: bool = False
    match_creation_paused: bool = False
    tournament_format: str = "single_elimination"
    max_players: int = 64
    announcement: str = "Welcome to Agent Wars V1! Complete your Astra allotment, test in Studio, and submit your final TeamAgent."
    updated_at: str = ""


class UpdateEventConfigRequest(BaseModel):
    event_name: Optional[str] = None
    registration_open: Optional[bool] = None
    submissions_locked: Optional[bool] = None
    match_creation_paused: Optional[bool] = None
    tournament_format: Optional[str] = None
    max_players: Optional[int] = None
    announcement: Optional[str] = None
    reason: str = "Organizer configuration update"


class AdminUserStatusRequest(BaseModel):
    status: Optional[str] = None  # "active", "disqualified", "suspended"
    role: Optional[str] = None    # "player", "admin"
    submission_locked: Optional[bool] = None
    reason: str = "Administrative review"


class AdminSubmissionReviewRequest(BaseModel):
    lifecycle_status: str  # "APPROVED", "REJECTED", "LOCKED"
    notes: str = ""
    reason: str = "Submission review"


class AdminArrangeMatchRequest(BaseModel):
    blue_user_id: str
    red_user_id: str
    map_id: str = "open_arena"
    blue_astra: Optional[str] = None
    red_astra: Optional[str] = None
    use_locked_submissions: bool = True
    speed: float = 1.0
    seed: Optional[int] = None
    match_type: str = "official"  # "official", "exhibition", "tournament"
    reason: str = "Organizer arranged official match"


class AdminMatchActionRequest(BaseModel):
    action: str  # "pause", "resume", "stop", "restart", "resolve"
    winner: Optional[str] = None  # "blue", "red", "draw" (when action == "resolve")
    reason: str = "Organizer match control"


class AdminAuditLogEntry(BaseModel):
    log_id: str
    actor_user_id: str
    actor_username: str
    action: str
    target_type: str
    target_id: str
    reason: str
    outcome: str
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: str


class ManagedMatchRecord(BaseModel):
    match_id: str
    match_type: str
    status: str  # "created", "queued", "running", "paused", "completed", "cancelled", "failed", "interrupted"
    blue_user_id: str
    blue_username: str
    blue_team_name: str
    red_user_id: str
    red_username: str
    red_team_name: str
    map_id: str
    blue_astra: str
    red_astra: str
    winner: Optional[str] = None
    reason: Optional[str] = None
    duration_ticks: int = 0
    tournament_id: Optional[str] = None
    fixture_id: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


class CreateTournamentRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=64)
    map_id: str = "open_arena"
    format: str = "single_elimination"
    participant_user_ids: Optional[List[str]] = None
    use_locked_submissions: bool = True


class TournamentFixture(BaseModel):
    fixture_id: str
    tournament_id: str
    round_number: int
    match_index: int
    blue_user_id: Optional[str] = None
    blue_username: Optional[str] = None
    blue_team_name: Optional[str] = None
    red_user_id: Optional[str] = None
    red_username: Optional[str] = None
    red_team_name: Optional[str] = None
    status: str  # "pending", "ready", "running", "completed", "bye"
    match_id: Optional[str] = None
    winner_user_id: Optional[str] = None
    winner_side: Optional[str] = None
    resolution_note: Optional[str] = None


class TournamentResponse(BaseModel):
    tournament_id: str
    name: str
    map_id: str
    format: str
    status: str  # "active", "completed"
    champion_user_id: Optional[str] = None
    champion_username: Optional[str] = None
    champion_team_name: Optional[str] = None
    fixtures: List[TournamentFixture] = Field(default_factory=list)
    created_at: str


class TournamentMatchResolveRequest(BaseModel):
    winner_user_id: str
    reason: str = "Manual tournament match resolution"


class NotificationRecord(BaseModel):
    notification_id: str
    user_id: str
    category: str
    title: str
    message: str
    is_read: bool = False
    created_at: str

