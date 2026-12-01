"""Participant Dashboard, Live Spectator Directory, Docs, Policies & Runbook routes (WS-06, WS-07, WS-08, WS-12, WS-13)."""

from typing import List, Optional
from fastapi import APIRouter, Header, Request

from app.api.auth_routes import _format_user_profile, _get_current_user
from app.schemas.auth import EventConfig, ManagedMatchRecord

router = APIRouter(prefix="/api")


@router.get("/event/public-info", response_model=EventConfig)
def get_public_event_info(request: Request):
    """Public event banner, registration state, and submission lock indicator."""
    return EventConfig(**request.app.state.repo.get_event_config())


@router.get("/participant/dashboard")
def participant_dashboard(request: Request, authorization: Optional[str] = Header(None)):
    """Team-scoped dashboard data (WS-06): profile, lock status, submissions, matches, notifications."""
    user = _get_current_user(request, authorization)
    repo = request.app.state.repo
    uid = user["user_id"]

    cfg = repo.get_event_config()
    subs = repo.list_submissions(uid)
    matches = repo.list_managed_matches(user_id=uid, limit=30)
    notifications = repo.list_notifications(uid, limit=30)
    tournaments = repo.list_tournaments()

    upcoming_fixtures = []
    for t in tournaments:
        for fx in t["fixtures"]:
            if fx["status"] in ("ready", "running") and uid in (fx.get("blue_user_id"), fx.get("red_user_id")):
                upcoming_fixtures.append({
                    "tournament_name": t["name"],
                    "round_number": fx["round_number"],
                    "status": fx["status"],
                    "opponent_username": fx["red_username"] if fx.get("blue_user_id") == uid else fx["blue_username"],
                    "match_id": fx.get("match_id"),
                })

    return {
        "profile": _format_user_profile(user),
        "event_config": cfg,
        "submissions": subs,
        "matches": [ManagedMatchRecord(**m) for m in matches],
        "upcoming_fixtures": upcoming_fixtures,
        "notifications": notifications,
    }


@router.get("/spectator/matches", response_model=List[ManagedMatchRecord])
def list_spectator_matches(request: Request):
    """Public spectator match directory for live and recent official/PvP/tournament fights (WS-07)."""
    rows = request.app.state.repo.list_managed_matches(limit=50)
    return [ManagedMatchRecord(**r) for r in rows]


@router.get("/docs/event-guide")
def get_event_guide():
    """Self-contained Participant Docs, Bot SDK Reference, Policies & Organizer Runbook (WS-08, WS-12, WS-13)."""
    return {
        "version": "1.0.0",
        "bot_api": {
            "entry_point": "agent.py -> class TeamAgent with decide(self, observation: dict) -> list[dict]",
            "allowed_files": ["agent.py", "strategy.py (optional)", "INSTRUCTIONS.md"],
            "sandbox_limits": {
                "timeout_seconds": 0.75,
                "isolation": "python -I isolated subprocess, no network/filesystem access, blocked os/sys/subprocess/socket",
                "max_file_bytes": 100000,
            },
            "action_schema": [
                {"type": "MOVE", "fields": {"bot_id": "str", "target": "[x, y]"}, "notes": "Chebyshev <= 2 tiles (1 if slowed)"},
                {"type": "ATTACK", "fields": {"bot_id": "str", "target_id": "str"}, "notes": "Range <= 3 + LOS, 20 dmg, 10 EN, 1t CD"},
                {"type": "DEFEND", "fields": {"bot_id": "str"}, "notes": "Halves incoming attack damage this tick"},
                {"type": "USE_ASTRA", "fields": {"bot_id": "str", "astra": "str", "target": "[x, y]"}, "notes": "One-time per bot per match using team equipped Astra"},
                {"type": "WAIT", "fields": {"bot_id": "str"}, "notes": "No-op; conserves energy (+10 EN/tick)"},
            ],
        },
        "policies": {
            "conduct": [
                "No attempts to escape the Python sandbox, probe host paths, or exhaust worker CPU/memory.",
                "One squad account per team; colluding or sharing exploit payloads results in immediate disqualification.",
                "Official tournament matches run exclusively on APPROVED or LOCKED submission snapshots.",
            ],
            "privacy_and_retention": {
                "data_collected": "Username, hashed password (PBKDF2-SHA256), squad/callsign, submitted Python code, match telemetry.",
                "access_control": "Private workspaces and submissions are isolated per squad; opponents only observe public fog-of-war game state.",
                "retention": "Competition match logs and submissions are retained for event auditing and deleted upon organizer archival.",
            },
            "dispute_resolution": "Organizers may pause, restart, or manually resolve interrupted/disputed matches; every administrative action is permanently recorded in the Audit Log.",
        },
        "organizer_runbook": [
            "1. Pre-Event: Verify /api/health/full shows Backend, Database, and Agent Runtime healthy.",
            "2. Registration & Allotment: Keep Registration Open while teams join and complete Quiz/Wheel Astra allotment.",
            "3. Deadline Freeze: Click 'LOCK ALL SUBMISSIONS' in Admin Console before Round 1 begins.",
            "4. Bracket & Matches: Generate Knockout Bracket or Arrange Direct Fights; launch Spectator Fullscreen on stage display.",
            "5. Incident Handling: Use Pause/Stop/Restart or Manual Resolve (with reason) if a match hangs or a team forfeits.",
        ],
    }
