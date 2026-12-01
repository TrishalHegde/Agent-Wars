"""Tournament bracket generation, progression, and public leaderboard routes (WS-05)."""

from typing import List, Optional
from fastapi import APIRouter, Header, HTTPException, Request

from app.api.auth_routes import _format_user_profile, _require_admin
from app.schemas.auth import (
    CreateTournamentRequest,
    ManagedMatchRecord,
    TournamentMatchResolveRequest,
    TournamentResponse,
    UserProfile,
)

router = APIRouter(prefix="/api")


@router.get("/leaderboard", response_model=List[UserProfile])
def get_leaderboard(request: Request):
    """Public ranked leaderboard of active commanders (excludes admin accounts)."""
    users = request.app.state.repo.list_users(limit=100)
    players = [u for u in users if u.get("role") != "admin"]
    return [_format_user_profile(u) for u in players]


@router.get("/tournaments", response_model=List[TournamentResponse])
def list_tournaments(request: Request):
    return [TournamentResponse(**t) for t in request.app.state.repo.list_tournaments()]


@router.get("/tournaments/{tournament_id}", response_model=TournamentResponse)
def get_tournament(tournament_id: str, request: Request):
    t = request.app.state.repo.get_tournament(tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found.")
    return TournamentResponse(**t)


@router.post("/admin/tournaments/create", response_model=TournamentResponse)
def create_tournament(
    payload: CreateTournamentRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo

    all_users = repo.list_users(limit=500)
    eligible = [u for u in all_users if u.get("role") != "admin" and u.get("status") == "active"]
    if payload.participant_user_ids:
        id_set = set(payload.participant_user_ids)
        eligible = [u for u in eligible if u["user_id"] in id_set]

    if len(eligible) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 active players are required to generate a tournament bracket.",
        )

    # Sort by rating descending (seeding)
    eligible.sort(key=lambda u: (-int(u.get("rating", 1200)), -int(u.get("wins", 0))))

    t = repo.create_tournament(
        name=payload.name,
        map_id=payload.map_id,
        fmt=payload.format,
        participants=eligible,
    )
    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="CREATE_TOURNAMENT",
        target_type="tournament",
        target_id=t["tournament_id"],
        reason=f"Generated {payload.format} bracket with {len(eligible)} players",
        outcome="success",
        details={"map_id": payload.map_id, "players": [u["username"] for u in eligible]},
    )
    repo.add_notification(
        "ALL",
        "tournament",
        f"Tournament Bracket Live: {payload.name}",
        f"{len(eligible)} squads seeded into {payload.name} on {payload.map_id}.",
    )
    return TournamentResponse(**t)


@router.post("/admin/tournaments/{tournament_id}/fixtures/{fixture_id}/start", response_model=ManagedMatchRecord)
async def start_tournament_fixture(
    tournament_id: str,
    fixture_id: str,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    gm = request.app.state.game_manager

    t = repo.get_tournament(tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found.")

    fx = next((f for f in t["fixtures"] if f["fixture_id"] == fixture_id), None)
    if not fx:
        raise HTTPException(status_code=404, detail="Fixture not found.")
    if fx["status"] != "ready":
        raise HTTPException(status_code=400, detail=f"Fixture status is '{fx['status']}', expected 'ready'.")

    blue_user = repo.get_user_by_id(fx["blue_user_id"])
    red_user = repo.get_user_by_id(fx["red_user_id"])
    if not blue_user or not red_user:
        raise HTTPException(status_code=404, detail="Bracket participant user missing.")

    blue_files = repo.get_player_match_code(blue_user["user_id"], prefer_locked=True)
    red_files = repo.get_player_match_code(red_user["user_id"], prefer_locked=True)
    blue_astra = blue_user.get("allotted_astra") or "agneyastra"
    red_astra = red_user.get("allotted_astra") or "agneyastra"

    state = await gm.start_match(
        team_id=blue_user["user_id"],
        red_team_id=red_user["user_id"],
        map_id=t["map_id"],
        opponent_id="custom_red",
        speed=1.0,
        blue_astra=blue_astra,
        red_astra=red_astra,
        files=blue_files,
        red_files=red_files,
    )

    rec = repo.create_managed_match(
        match_id=state.match_id,
        match_type="tournament",
        blue_user_id=blue_user["user_id"],
        blue_username=blue_user["username"],
        blue_team_name=blue_user["team_name"],
        red_user_id=red_user["user_id"],
        red_username=red_user["username"],
        red_team_name=red_user["team_name"],
        map_id=t["map_id"],
        blue_astra=blue_astra,
        red_astra=red_astra,
        status="running",
        tournament_id=tournament_id,
        fixture_id=fixture_id,
    )
    repo.set_fixture_match(fixture_id, state.match_id, status="running")

    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="START_TOURNAMENT_FIXTURE",
        target_type="fixture",
        target_id=fixture_id,
        reason=f"Launched Round {fx['round_number']} fixture in {t['name']}",
        outcome="success",
        details={"match_id": state.match_id},
    )
    repo.add_notification(
        blue_user["user_id"],
        "tournament",
        f"Round {fx['round_number']} Match Live!",
        f"You are facing {red_user['username']} in {t['name']} (Match ID: {state.match_id}).",
    )
    repo.add_notification(
        red_user["user_id"],
        "tournament",
        f"Round {fx['round_number']} Match Live!",
        f"You are facing {blue_user['username']} in {t['name']} (Match ID: {state.match_id}).",
    )
    return ManagedMatchRecord(**rec)


@router.post("/admin/tournaments/{tournament_id}/fixtures/{fixture_id}/resolve", response_model=TournamentResponse)
def resolve_tournament_fixture(
    tournament_id: str,
    fixture_id: str,
    payload: TournamentMatchResolveRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
):
    admin = _require_admin(request, authorization)
    repo = request.app.state.repo
    t = repo.get_tournament(tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found.")

    fx = next((f for f in t["fixtures"] if f["fixture_id"] == fixture_id), None)
    if not fx:
        raise HTTPException(status_code=404, detail="Fixture not found.")
    if payload.winner_user_id not in (fx.get("blue_user_id"), fx.get("red_user_id")):
        raise HTTPException(status_code=400, detail="Winner must be one of the fixture participants.")

    win_side = "blue" if payload.winner_user_id == fx.get("blue_user_id") else "red"
    updated = repo.advance_tournament_winner(
        tournament_id=tournament_id,
        fixture_id=fixture_id,
        winner_user_id=payload.winner_user_id,
        winner_side=win_side,
        resolution_note=f"Organizer resolved: {payload.reason}",
    )
    repo.add_audit_log(
        actor_user_id=admin["user_id"],
        actor_username=admin["username"],
        action="RESOLVE_TOURNAMENT_FIXTURE",
        target_type="fixture",
        target_id=fixture_id,
        reason=payload.reason,
        outcome="success",
        details={"winner_user_id": payload.winner_user_id, "winner_side": win_side},
    )
    return TournamentResponse(**updated)
