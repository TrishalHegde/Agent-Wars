"""Organizer / Admin Command Center API routes (WS-02, WS-03, WS-04, WS-09)."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException, Request

from app.api.auth_routes import _format_user_profile, _require_admin
from app.schemas.auth import (
    AdminArrangeMatchRequest,
    AdminAuditLogEntry,
    AdminMatchActionRequest,
    AdminSubmissionReviewRequest,
    AdminUserStatusRequest,
    EventConfig,
    ManagedMatchRecord,
    UpdateEventConfigRequest,
    UserProfile,
)
from app.schemas.game import MatchState

router = APIRouter(prefix="/api/admin")


@router.get("/overview")
async def admin_overview(request: Request, authorization: Optional[str] = Header(None)):
    _require_admin(request, authorization)
    repo = request.app.state.repo
    gm = request.app.state.game_manager

    cfg = repo.get_event_config()
    users = repo.list_users(limit=1000)
    players = [u for u in users if u.get("role") != "admin"]
    matches = repo.list_managed_matches(limit=500)
    submissions = repo.list_all_submissions(limit=500)
    tournaments = repo.list_tournaments()

    runtime_ok = False
    try:
        ok, _ = await gm.runtime_client.validate(
            {"agent.py": "class TeamAgent:\n    def decide(self, obs):\n        return []\n"}
        )
        runtime_ok = bool(ok)
    except Exception:
        runtime_ok = False

    return {
        "event_config": cfg,
        "health": {
            "backend": True,
            "database": True,
            "agent_runtime": runtime_ok,
        },
        "counts": {
            "total_players": len(players),
            "active_players": sum(1 for p in players if p.get("status") == "active"),
            "disqualified_players": sum(1 for p in players if p.get("status") == "disqualified"),
            "locked_players": sum(1 for p in players if p.get("submission_locked")),
            "total_submissions": len(submissions),
            "approved_submissions": sum(1 for s in submissions if s.get("lifecycle_status") in ("APPROVED", "LOCKED")),
            "running_matches": sum(1 for m in matches if m.get("status") in ("running", "paused")),
            "completed_matches": sum(1 for m in matches if m.get("status") == "completed"),
            "failed_or_interrupted_matches": sum(1 for m in matches if m.get("status") in ("failed", "interrupted")),
            "tournaments": len(tournaments),
        },
    }


@router.put("/event-config", response_model=EventConfig)
def update_event_config(
    payload: UpdateEventConfigRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    updates = payload.model_dump(exclude={"reason"}, exclude_none=True)
    updated = repo.update_event_config(updates)
    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="UPDATE_EVENT_CONFIG",
        target_type="event_config",
        target_id="global",
        reason=payload.reason,
        outcome="success",
        details=updates,
    )
    if payload.announcement:
        repo.add_notification("ALL", "announcement", "Organizer Announcement", payload.announcement)
    return EventConfig(**updated)


@router.get("/users", response_model=List[UserProfile])
def admin_list_users(request: Request, authorization: Optional[str] = Header(None)):
    _require_admin(request, authorization)
    users = request.app.state.repo.list_users(limit=500)
    return [_format_user_profile(u) for u in users]


@router.post("/users/{user_id}/status", response_model=UserProfile)
def admin_update_user_status(
    user_id: str,
    payload: AdminUserStatusRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    target = repo.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.status and payload.status not in ("active", "disqualified", "suspended"):
        raise HTTPException(status_code=400, detail="Invalid status.")
    if payload.role and payload.role not in ("player", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role.")

    updated = repo.update_user_admin_fields(
        user_id=user_id,
        status=payload.status,
        role=payload.role,
        submission_locked=payload.submission_locked,
    )
    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="UPDATE_USER_STATUS",
        target_type="user",
        target_id=user_id,
        reason=payload.reason,
        outcome="success",
        details=payload.model_dump(exclude_none=True),
    )
    if payload.status:
        repo.add_notification(
            user_id,
            "account",
            f"Account Status: {payload.status.upper()}",
            f"Organizer updated your account status to '{payload.status}'. Reason: {payload.reason}",
        )
    return _format_user_profile(updated)


@router.get("/submissions")
def admin_list_submissions(request: Request, authorization: Optional[str] = Header(None)):
    _require_admin(request, authorization)
    return request.app.state.repo.list_all_submissions(limit=300)


@router.get("/submissions/{submission_id}")
def admin_get_submission(
    submission_id: str,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    _require_admin(request, authorization)
    sub = request.app.state.repo.get_submission_by_id(submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    return sub


@router.post("/submissions/{submission_id}/review")
def admin_review_submission(
    submission_id: str,
    payload: AdminSubmissionReviewRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    if payload.lifecycle_status not in ("APPROVED", "REJECTED", "LOCKED"):
        raise HTTPException(status_code=400, detail="lifecycle_status must be APPROVED, REJECTED, or LOCKED.")

    updated = repo.review_submission(submission_id, payload.lifecycle_status, payload.notes)
    if not updated:
        raise HTTPException(status_code=404, detail="Submission not found.")

    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action=f"SUBMISSION_{payload.lifecycle_status}",
        target_type="submission",
        target_id=submission_id,
        reason=payload.reason,
        outcome="success",
        details={"team_id": updated.team_id, "notes": payload.notes},
    )
    repo.add_notification(
        updated.team_id,
        "submission",
        f"Submission v{updated.version}: {payload.lifecycle_status}",
        f"Organizer marked submission {submission_id} as {payload.lifecycle_status}. {payload.notes}".strip(),
    )
    return updated


@router.post("/submissions/lock-all")
def admin_lock_all_submissions(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    locked_count = repo.lock_all_latest_submissions()
    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="LOCK_ALL_SUBMISSIONS",
        target_type="event",
        target_id="all_players",
        reason="Submission deadline freeze",
        outcome="success",
        details={"locked_players": locked_count},
    )
    repo.add_notification(
        "ALL",
        "deadline",
        "Submissions Locked",
        "All official bot submissions are now locked for competition matches.",
    )
    return {"locked_players": locked_count, "submissions_locked": True}


@router.post("/matches/arrange", response_model=ManagedMatchRecord)
async def admin_arrange_match(
    payload: AdminArrangeMatchRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Organizer arranges and launches an official fight between any two registered players."""
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    gm = request.app.state.game_manager

    if payload.blue_user_id == payload.red_user_id:
        raise HTTPException(status_code=400, detail="Blue and Red players must be different.")

    blue_user = repo.get_user_by_id(payload.blue_user_id)
    red_user = repo.get_user_by_id(payload.red_user_id)
    if not blue_user or not red_user:
        raise HTTPException(status_code=404, detail="Player not found.")

    if blue_user.get("status") != "active" or red_user.get("status") != "active":
        raise HTTPException(status_code=400, detail="Both players must have 'active' status to fight.")

    blue_files = repo.get_player_match_code(
        blue_user["user_id"], prefer_locked=payload.use_locked_submissions
    )
    red_files = repo.get_player_match_code(
        red_user["user_id"], prefer_locked=payload.use_locked_submissions
    )
    blue_astra = payload.blue_astra or blue_user.get("allotted_astra") or "agneyastra"
    red_astra = payload.red_astra or red_user.get("allotted_astra") or "agneyastra"

    try:
        state: MatchState = await gm.start_match(
            team_id=blue_user["user_id"],
            red_team_id=red_user["user_id"],
            map_id=payload.map_id,
            opponent_id="custom_red",
            speed=payload.speed,
            seed=payload.seed,
            blue_astra=blue_astra,
            red_astra=red_astra,
            files=blue_files,
            red_files=red_files,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    rec = repo.create_managed_match(
        match_id=state.match_id,
        match_type=payload.match_type,
        blue_user_id=blue_user["user_id"],
        blue_username=blue_user["username"],
        blue_team_name=blue_user["team_name"],
        red_user_id=red_user["user_id"],
        red_username=red_user["username"],
        red_team_name=red_user["team_name"],
        map_id=payload.map_id,
        blue_astra=blue_astra,
        red_astra=red_astra,
        status="running",
    )

    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="ARRANGE_MATCH",
        target_type="match",
        target_id=state.match_id,
        reason=payload.reason,
        outcome="success",
        details={
            "blue": blue_user["username"],
            "red": red_user["username"],
            "map_id": payload.map_id,
        },
    )
    repo.add_notification(
        blue_user["user_id"],
        "match",
        "Official Match Started",
        f"You are scheduled on BLUE vs {red_user['username']} ({red_user['team_name']}) on {payload.map_id}. Match ID: {state.match_id}",
    )
    repo.add_notification(
        red_user["user_id"],
        "match",
        "Official Match Started",
        f"You are scheduled on RED vs {blue_user['username']} ({blue_user['team_name']}) on {payload.map_id}. Match ID: {state.match_id}",
    )
    return ManagedMatchRecord(**rec)


@router.get("/matches", response_model=List[ManagedMatchRecord])
def admin_list_matches(
    status: Optional[str] = None,
    request: Request = None,
    authorization: Optional[str] = Header(None),
):
    _require_admin(request, authorization)
    rows = request.app.state.repo.list_managed_matches(status=status, limit=200)
    return [ManagedMatchRecord(**r) for r in rows]


@router.post("/matches/{match_id}/action", response_model=ManagedMatchRecord)
async def admin_match_action(
    match_id: str,
    payload: AdminMatchActionRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    gm = request.app.state.game_manager

    rec = repo.get_managed_match(match_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Managed match not found.")

    action = payload.action.lower()
    if action in ("pause", "resume", "stop"):
        try:
            await gm.control_match(match_id, action)
        except KeyError:
            if action == "stop":
                repo.update_managed_match(match_id, status="cancelled", reason=payload.reason)
            else:
                raise HTTPException(status_code=400, detail="Match is not currently active in memory.")
    elif action == "restart":
        # Stop active instance if running and launch a fresh rematch
        try:
            await gm.control_match(match_id, "stop")
        except Exception:
            pass
        blue_files = repo.get_player_match_code(rec["blue_user_id"], prefer_locked=True)
        red_files = repo.get_player_match_code(rec["red_user_id"], prefer_locked=True)
        new_state = await gm.start_match(
            team_id=rec["blue_user_id"],
            red_team_id=rec["red_user_id"],
            map_id=rec["map_id"],
            opponent_id="custom_red",
            blue_astra=rec["blue_astra"],
            red_astra=rec["red_astra"],
            files=blue_files,
            red_files=red_files,
        )
        new_rec = repo.create_managed_match(
            match_id=new_state.match_id,
            match_type=rec["match_type"],
            blue_user_id=rec["blue_user_id"],
            blue_username=rec["blue_username"],
            blue_team_name=rec["blue_team_name"],
            red_user_id=rec["red_user_id"],
            red_username=rec["red_username"],
            red_team_name=rec["red_team_name"],
            map_id=rec["map_id"],
            blue_astra=rec["blue_astra"],
            red_astra=rec["red_astra"],
            status="running",
            tournament_id=rec.get("tournament_id"),
            fixture_id=rec.get("fixture_id"),
        )
        if rec.get("fixture_id"):
            repo.set_fixture_match(rec["fixture_id"], new_state.match_id, status="running")
        repo.update_managed_match(match_id, status="cancelled", reason=f"Restarted as {new_state.match_id}: {payload.reason}")
        repo.add_audit_log(
            actor_user_id=admin["user_id"],
            actor_username=admin["username"],
            action="RESTART_MATCH",
            target_type="match",
            target_id=match_id,
            reason=payload.reason,
            outcome="success",
            details={"new_match_id": new_state.match_id},
        )
        return ManagedMatchRecord(**new_rec)
    elif action == "resolve":
        if payload.winner not in ("blue", "red", "draw"):
            raise HTTPException(status_code=400, detail="winner must be 'blue', 'red', or 'draw'.")
        try:
            await gm.control_match(match_id, "stop")
        except Exception:
            pass
        repo.update_managed_match(
            match_id,
            status="completed",
            winner=payload.winner,
            reason=f"Admin resolution: {payload.reason}",
        )
        if repo.claim_match_stats_once(match_id):
            is_draw = payload.winner == "draw"
            if not rec["blue_user_id"].startswith("team_"):
                repo.update_user_match_stats(rec["blue_user_id"], won=(payload.winner == "blue"), is_draw=is_draw)
            if not rec["red_user_id"].startswith("team_"):
                repo.update_user_match_stats(rec["red_user_id"], won=(payload.winner == "red"), is_draw=is_draw)
            if rec.get("tournament_id") and rec.get("fixture_id"):
                win_side = "blue" if payload.winner == "draw" else payload.winner
                win_uid = rec["blue_user_id"] if win_side == "blue" else rec["red_user_id"]
                repo.advance_tournament_winner(
                    tournament_id=rec["tournament_id"],
                    fixture_id=rec["fixture_id"],
                    winner_user_id=win_uid,
                    winner_side=win_side,
                    resolution_note=f"Admin resolution: {payload.reason}",
                )
    else:
        raise HTTPException(status_code=400, detail="Unsupported match action.")

    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action=f"MATCH_{action.upper()}",
        target_type="match",
        target_id=match_id,
        reason=payload.reason,
        outcome="success",
        details={"winner": payload.winner},
    )
    return ManagedMatchRecord(**repo.get_managed_match(match_id))


@router.get("/audit-logs", response_model=List[AdminAuditLogEntry])
def admin_audit_logs(request: Request, authorization: Optional[str] = Header(None)):
    _require_admin(request, authorization)
    rows = request.app.state.repo.list_audit_logs(limit=200)
    return [AdminAuditLogEntry(**r) for r in rows]
