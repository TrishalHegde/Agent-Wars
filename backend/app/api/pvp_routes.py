"""Player-to-Player (PvP) match creation, lobby rooms, and execution."""

import json
import random
import string
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException, Request

from app.api.auth_routes import _get_current_user
from app.schemas.auth import CreatePvPRoomRequest, JoinPvPRoomRequest, PvPRoomInfo
from app.schemas.game import MatchState

router = APIRouter(prefix="/api/pvp")


def _generate_room_code() -> str:
    """Generate 6-character human-friendly room code like 'WAR-742'."""
    digits = "".join(random.choices(string.digits, k=3))
    chars = "".join(random.choices(string.ascii_uppercase, k=3))
    return f"WAR-{chars}{digits}"


@router.post("/rooms/create", response_model=PvPRoomInfo)
def create_room(
    payload: CreatePvPRoomRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Host creates a new PvP challenge room."""
    user = _get_current_user(request, authorization)
    repo = request.app.state.repo

    room_code = _generate_room_code()
    host_astra = payload.astra or user.get("allotted_astra") or "agneyastra"
    
    # If no custom files provided, pull host's current workspace
    host_files = payload.files
    if not host_files:
        host_files = repo.get_workspace(user["user_id"])

    room = repo.create_pvp_room(
        room_code=room_code,
        host_user_id=user["user_id"],
        host_username=user["username"],
        host_team_name=user["team_name"],
        host_astra=host_astra,
        map_id=payload.map_id,
        host_files=host_files,
    )

    return PvPRoomInfo(**room)


@router.get("/rooms", response_model=List[PvPRoomInfo])
def list_rooms(request: Request):
    """List active PvP challenge rooms."""
    repo = request.app.state.repo
    rooms = repo.list_pvp_rooms()
    return [PvPRoomInfo(**r) for r in rooms]


@router.get("/rooms/{room_code}", response_model=PvPRoomInfo)
def get_room(room_code: str, request: Request):
    """Fetch status of a specific PvP room."""
    repo = request.app.state.repo
    room = repo.get_pvp_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="PvP room not found.")
    return PvPRoomInfo(**room)


@router.post("/rooms/{room_code}/join", response_model=PvPRoomInfo)
def join_room(
    room_code: str,
    payload: JoinPvPRoomRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Guest joins an existing open PvP room."""
    user = _get_current_user(request, authorization)
    repo = request.app.state.repo

    room = repo.get_pvp_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="PvP room not found.")
    if room["status"] != "waiting":
        raise HTTPException(status_code=400, detail=f"Room is already {room['status']}.")
    if room["host_user_id"] == user["user_id"]:
        raise HTTPException(status_code=400, detail="Cannot join your own room as opponent.")

    guest_astra = payload.astra or user.get("allotted_astra") or "agneyastra"
    guest_files = payload.files
    if not guest_files:
        guest_files = repo.get_workspace(user["user_id"])

    updated = repo.join_pvp_room(
        room_code=room_code,
        guest_user_id=user["user_id"],
        guest_username=user["username"],
        guest_team_name=user["team_name"],
        guest_astra=guest_astra,
        guest_files=guest_files,
    )
    return PvPRoomInfo(**updated)


@router.post("/rooms/{room_code}/start", response_model=MatchState)
async def start_pvp_match(
    room_code: str,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Start the PvP match between Host (Blue) and Guest (Red)."""
    user = _get_current_user(request, authorization)
    repo = request.app.state.repo
    gm = request.app.state.game_manager

    if user.get("status") != "active":
        raise HTTPException(status_code=403, detail=f"Account is {user.get('status')}.")
    cfg = repo.get_event_config()
    if cfg.get("match_creation_paused"):
        raise HTTPException(status_code=503, detail="Match creation is temporarily paused by organizers.")

    room = repo.get_pvp_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="PvP room not found.")
    if room["status"] not in ("ready", "waiting"):
        raise HTTPException(status_code=400, detail=f"Room is already {room['status']}.")
    if room["host_user_id"] != user["user_id"] and room.get("guest_user_id") != user["user_id"]:
        raise HTTPException(status_code=403, detail="Only room participants can start the match.")

    # Parse files
    host_files = json.loads(room["host_files_json"]) if room.get("host_files_json") else None
    guest_files = json.loads(room["guest_files_json"]) if room.get("guest_files_json") else None

    # Start live match through game engine!
    # Host is team_blue, Guest is team_red
    state = await gm.start_match(
        team_id=room["host_user_id"],
        map_id=room["map_id"],
        opponent_id="custom_red",
        speed=1.0,
        blue_astra=room["host_astra"],
        red_astra=room.get("guest_astra") or "agneyastra",
        files=host_files,
        red_team_id=room.get("guest_user_id") or "team_red",
        red_files=guest_files,
    )

    repo.create_managed_match(
        match_id=state.match_id,
        match_type="pvp",
        blue_user_id=room["host_user_id"],
        blue_username=room["host_username"],
        blue_team_name=room["host_team_name"],
        red_user_id=room.get("guest_user_id") or "team_red",
        red_username=room.get("guest_username") or "Red AI",
        red_team_name=room.get("guest_team_name") or "Red Team",
        map_id=room["map_id"],
        blue_astra=room["host_astra"],
        red_astra=room.get("guest_astra") or "agneyastra",
        status="running",
    )

    repo.update_pvp_room(
        room_code=room_code,
        status="running",
        match_id=state.match_id,
    )

    return state
