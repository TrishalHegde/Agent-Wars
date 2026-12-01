"""User authentication, registration, profile, and Astra allotment routes."""

import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException, Request

from app.auth.security import generate_token, hash_password, verify_password
from app.astras.allotment import (
    ASTRA_LORE,
    QUIZ_QUESTIONS,
    allot_random_astra,
    evaluate_quiz,
    get_astra_allotment_details,
)
from app.schemas.auth import (
    AstraAllotmentRequest,
    AstraAllotmentResult,
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UserProfile,
    UserStats,
)

router = APIRouter(prefix="/api")


def _format_user_profile(user_row: Dict[str, Any], token: Optional[str] = None) -> UserProfile:
    astra_id = user_row.get("allotted_astra") or "agneyastra"
    lore = ASTRA_LORE.get(astra_id, ASTRA_LORE["agneyastra"])
    stats = UserStats(
        wins=user_row.get("wins", 0),
        losses=user_row.get("losses", 0),
        draws=user_row.get("draws", 0),
        total_matches=user_row.get("wins", 0) + user_row.get("losses", 0) + user_row.get("draws", 0),
        rating=user_row.get("rating", 1200),
    )
    return UserProfile(
        user_id=user_row["user_id"],
        username=user_row["username"],
        team_name=user_row["team_name"],
        callsign=user_row.get("callsign", f"CMD-{user_row['username'][:6].upper()}"),
        avatar=user_row.get("avatar", "avatar_1"),
        role=user_row.get("role", "player"),
        status=user_row.get("status", "active"),
        submission_locked=bool(user_row.get("submission_locked", 0)),
        locked_submission_id=user_row.get("locked_submission_id"),
        allotted_astra=astra_id,
        allotment_method=user_row.get("allotment_method", "default"),
        title=lore.get("affinity_title", "Vedic Warrior"),
        stats=stats,
        created_at=user_row.get("created_at", ""),
        token=token,
    )


def _get_optional_user(request: Request, authorization: Optional[str] = None) -> Optional[Dict[str, Any]]:
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
    if not token:
        token = request.headers.get("x-auth-token")
    if not token:
        return None
    return request.app.state.repo.get_user_by_token(token)


def _get_current_user(request: Request, authorization: Optional[str] = None) -> Dict[str, Any]:
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
    if not token:
        token = request.headers.get("x-auth-token")

    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")

    user = request.app.state.repo.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    return user


def _require_admin(request: Request, authorization: Optional[str] = None) -> Dict[str, Any]:
    user = _get_current_user(request, authorization)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Organizer / Admin permissions required.")
    return user


@router.post("/auth/register", response_model=AuthResponse)
def register(payload: RegisterRequest, request: Request):
    repo = request.app.state.repo
    cfg = repo.get_event_config()
    if not cfg.get("registration_open", True):
        raise HTTPException(status_code=403, detail="Event registration is currently closed by organizers.")

    existing_players = [u for u in repo.list_users(limit=1000) if u.get("role") != "admin"]
    if len(existing_players) >= int(cfg.get("max_players", 64)):
        raise HTTPException(status_code=403, detail="Event registration capacity reached.")

    existing = repo.get_user_by_username(payload.username)
    if existing:
        raise HTTPException(status_code=409, detail="Username is already taken.")

    pwd_hash = hash_password(payload.password)
    user = repo.create_user(
        username=payload.username,
        password_hash=pwd_hash,
        team_name=payload.team_name,
        callsign=payload.callsign,
        allotted_astra="agneyastra",
        allotment_method="default",
    )

    token = generate_token()
    repo.create_session(user["user_id"], token)
    repo.add_notification(
        user["user_id"],
        "welcome",
        "Welcome to Agent Wars V1",
        f"Squad '{payload.team_name}' registered. Next: claim your Astra in the Allotment Chamber and test in Studio!",
    )
    profile = _format_user_profile(user, token=token)

    return AuthResponse(
        success=True,
        token=token,
        user=profile,
        message="Registration successful! Welcome to Agent Wars.",
    )


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request):
    repo = request.app.state.repo
    user = repo.get_user_by_username(payload.username)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    token = generate_token()
    repo.create_session(user["user_id"], token)
    profile = _format_user_profile(user, token=token)

    return AuthResponse(
        success=True,
        token=token,
        user=profile,
        message="Login successful.",
    )


@router.get("/auth/me", response_model=UserProfile)
def get_me(request: Request, authorization: Optional[str] = Header(None)):
    user = _get_current_user(request, authorization)
    token = authorization[7:].strip() if authorization and authorization.startswith("Bearer ") else None
    return _format_user_profile(user, token=token)


@router.post("/auth/logout")
def logout(request: Request, authorization: Optional[str] = Header(None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
        request.app.state.repo.delete_session(token)
    return {"success": True, "message": "Logged out successfully."}


@router.get("/auth/users", response_model=List[UserProfile])
def list_players(request: Request):
    repo = request.app.state.repo
    users = repo.list_users(limit=50)
    return [_format_user_profile(u) for u in users]


# ---------------------------------------------------------------------------
# Astra Allotment: Quiz & Wheel
# ---------------------------------------------------------------------------

@router.get("/player/quiz-questions")
def get_quiz_questions():
    """Return the 5 personality quiz questions with tactical Vedic options."""
    return {"questions": QUIZ_QUESTIONS, "total": len(QUIZ_QUESTIONS)}


@router.post("/player/allot-astra", response_model=AstraAllotmentResult)
def allot_astra(
    payload: AstraAllotmentRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Allot an Astra to the authenticated player via Quiz or Random Wheel."""
    user = _get_current_user(request, authorization)
    repo = request.app.state.repo

    chosen_astra: str
    if payload.method == "quiz":
        if not payload.quiz_answers:
            raise HTTPException(status_code=400, detail="quiz_answers map is required for quiz allotment.")
        chosen_astra = evaluate_quiz(payload.quiz_answers)
    elif payload.method == "random":
        chosen_astra = payload.selected_astra or allot_random_astra()
    else:
        chosen_astra = payload.selected_astra or "agneyastra"

    if chosen_astra not in ASTRA_LORE:
        chosen_astra = "agneyastra"

    repo.update_user_astra(user["user_id"], chosen_astra, payload.method)
    details = get_astra_allotment_details(chosen_astra, method=payload.method)

    return AstraAllotmentResult(
        astra=details["astra"],
        name=details["name"],
        sanskrit_name=details["sanskrit_name"],
        element=details["element"],
        affinity_title=details["affinity_title"],
        description=details["description"],
        tactical_role=details["tactical_role"],
        method=payload.method,
        allotted_at=details["allotted_at"],
    )


@router.get("/player/allotment-info/{astra_id}")
def get_allotment_info(astra_id: str):
    """Retrieve full lore, tactical role, and details for any Astra."""
    return get_astra_allotment_details(astra_id)
