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
