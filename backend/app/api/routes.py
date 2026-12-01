"""REST API routes for maps, workspace, matches, validation, and submissions."""

import uuid
from typing import List
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from app.api.auth_routes import _get_optional_user
from app.schemas.api import (
    BatchMatchRequest,
    BatchMatchResponse,
    BatchMatchResult,
    MatchControlRequest,
    OpponentInfo,
    StartMatchRequest,
    SubmissionRecord,
    SubmitAgentRequest,
    TeamStats,
    WorkspaceFilesPayload,
)
from app.config import ALLOWED_PARTICIPANT_FILES
from app.schemas.game import MapDefinition, MatchState

router = APIRouter(prefix="/api")

MAX_FILE_BYTES = 100_000


def _assert_workspace_access(team_id: str, request: Request, authorization: str | None) -> None:
    """Enforce multi-user isolation (WS-11) for private user workspaces (`usr_*`)."""
    if team_id.startswith("usr_"):
        user = _get_optional_user(request, authorization)
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required for private squad workspace.")
        if user.get("role") != "admin" and user["user_id"] != team_id:
            raise HTTPException(status_code=403, detail="Access denied: cannot access another team's workspace.")


def _validate_file_sizes(files: dict[str, str]) -> None:
    for fname, content in files.items():
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File '{fname}' exceeds maximum allowed size ({MAX_FILE_BYTES} bytes).",
            )


@router.get("/health")
def health():
    return {"status": "ok", "service": "backend"}


@router.get("/health/full")
async def full_health(request: Request):
    """Comprehensive system health check (WS-09): backend, SQLite DB, and Agent Runtime."""
    repo = request.app.state.repo
    gm = request.app.state.game_manager
    db_ok = True
    try:
        repo.get_event_config()
    except Exception:
        db_ok = False

    runtime_ok = False
    try:
        ok, _ = await gm.runtime_client.validate({"agent.py": "class TeamAgent:\n    def decide(self, obs):\n        return []\n"})
        runtime_ok = bool(ok)
    except Exception:
        runtime_ok = False

    active_matches = sum(1 for m in gm.matches.values() if m.state.status in ("running", "paused"))
    return {
        "status": "ok" if (db_ok and runtime_ok) else "degraded",
        "backend": True,
        "database": db_ok,
        "agent_runtime": runtime_ok,
        "active_matches": active_matches,
        "total_loaded_matches": len(gm.matches),
    }


@router.get("/maps", response_model=List[MapDefinition])
def list_maps(request: Request):
    return request.app.state.game_manager.list_maps()


@router.get("/opponents", response_model=List[OpponentInfo])
def list_opponents(request: Request):
    return request.app.state.game_manager.list_opponents()


@router.get("/astras")
def list_astras(request: Request):
    return request.app.state.game_manager.astra_system.registry_definitions()


@router.get("/workspace/{team_id}")
def get_workspace(team_id: str, request: Request, authorization: str | None = Header(None)):
    _assert_workspace_access(team_id, request, authorization)
    files = request.app.state.repo.get_workspace(team_id)
    # Defense-in-depth: filter response to participant files only,
    # even though save_workspace already enforces this at write time.
    safe_files = {k: v for k, v in files.items() if k in ALLOWED_PARTICIPANT_FILES}
    return {"team_id": team_id, "files": safe_files}


@router.put("/workspace")
def save_workspace(
    payload: WorkspaceFilesPayload,
    request: Request,
    authorization: str | None = Header(None),
):
    _assert_workspace_access(payload.team_id, request, authorization)
    _validate_file_sizes(payload.files)
    files = request.app.state.repo.save_workspace(payload.team_id, payload.files)
    return {"team_id": payload.team_id, "files": files, "saved": True}


@router.post("/workspace/{team_id}/reset")
def reset_workspace(team_id: str, request: Request, authorization: str | None = Header(None)):
    _assert_workspace_access(team_id, request, authorization)
    files = request.app.state.repo.reset_workspace(team_id)
    return {"team_id": team_id, "files": files, "reset": True}


@router.post("/agent/validate")
async def validate_agent(payload: WorkspaceFilesPayload, request: Request):
    valid, errors = await request.app.state.game_manager.runtime_client.validate(
        payload.files
    )
    return {"valid": valid, "errors": errors}


@router.post("/matches", response_model=MatchState)
async def start_match(payload: StartMatchRequest, request: Request):
    gm = request.app.state.game_manager
    try:
        state = await gm.start_match(
            team_id=payload.team_id,
            map_id=payload.map_id,
            opponent_id=payload.opponent_id,
            speed=payload.speed,
            seed=payload.seed,
            blue_astra=payload.blue_astra,
            red_astra=payload.red_astra,
            movement_rules=payload.movement_rules,
            files=payload.files,
            red_team_id=payload.red_team_id,
            red_files=payload.red_files,
        )
        if payload.files is not None:
            request.app.state.repo.save_workspace(payload.team_id, payload.files)
        if payload.red_files is not None:
            request.app.state.repo.save_workspace(payload.red_team_id, payload.red_files)
        return state
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/matches/{match_id}", response_model=MatchState)
def get_match(match_id: str, request: Request):
    try:
        return request.app.state.game_manager.get_match(match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/matches/{match_id}/control", response_model=MatchState)
async def control_match(
    match_id: str, payload: MatchControlRequest, request: Request
):
    try:
        return await request.app.state.game_manager.control_match(
            match_id, payload.action, payload.speed
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/submissions", response_model=SubmissionRecord)
async def submit_agent(
    payload: SubmitAgentRequest,
    request: Request,
    authorization: str | None = Header(None),
):
    repo = request.app.state.repo
    gm = request.app.state.game_manager
    _assert_workspace_access(payload.team_id, request, authorization)

    cfg = repo.get_event_config()
    if cfg.get("submissions_locked"):
        raise HTTPException(
            status_code=403,
            detail="Official submissions are locked by organizers.",
        )

    user = repo.get_user_by_id(payload.team_id) if payload.team_id.startswith("usr_") else None
    if user:
        if user.get("status") != "active":
            raise HTTPException(status_code=403, detail=f"Account is {user.get('status')}.")
        if user.get("submission_locked"):
            raise HTTPException(status_code=403, detail="Your team submission has been locked by an organizer.")

    if payload.files is not None:
        _validate_file_sizes(payload.files)
        files = repo.save_workspace(payload.team_id, payload.files)
    else:
        files = repo.get_workspace(payload.team_id)

    valid, errors = await gm.runtime_client.validate(files)
    if not valid:
        # Persist rejected submission record for auditability before raising 400 (WS-02)
        repo.create_submission(
            team_id=payload.team_id,
            code_snapshot=files,
            validation_status="invalid",
            validation_report="; ".join(errors) if errors else "Validation failed.",
            lifecycle_status="REJECTED",
            is_locked=False,
        )
        raise HTTPException(
            status_code=400,
            detail={"message": "Agent validation failed", "errors": errors},
        )

    rec = repo.create_submission(
        team_id=payload.team_id,
        code_snapshot=files,
        validation_status="valid",
        validation_report="Syntax, TeamAgent interface, and smoke test passed.",
        lifecycle_status="APPROVED",
        is_locked=False,
    )
    if user:
        repo.add_notification(
            user["user_id"],
            "submission",
            f"Submission v{rec.version} Approved",
            f"Snapshot {rec.submission_id} passed sandbox validation and is ready for tournament play.",
        )
    return rec


@router.get("/submissions/{team_id}", response_model=List[SubmissionRecord])
def list_submissions(team_id: str, request: Request, authorization: str | None = Header(None)):
    _assert_workspace_access(team_id, request, authorization)
    return request.app.state.repo.list_submissions(team_id)


@router.post("/batch-matches", response_model=BatchMatchResponse)
async def start_batch_matches(payload: BatchMatchRequest, request: Request):
    gm = request.app.state.game_manager
    try:
        batch = await gm.start_batch(
            team_id=payload.team_id,
            opponent_id=payload.opponent_id,
            map_id=payload.map_id,
            num_matches=payload.num_matches,
            seed_start=payload.seed_start,
            blue_astra=payload.blue_astra,
            red_astra=payload.red_astra,
            movement_rules=payload.movement_rules,
            files=payload.files,
            red_team_id=payload.red_team_id,
            red_files=payload.red_files,
            blue_submission_id=payload.blue_submission_id,
            red_submission_id=payload.red_submission_id,
        )
        return batch
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/batch-matches/{batch_id}", response_model=BatchMatchResponse)
def get_batch_matches(batch_id: str, request: Request):
    try:
        return request.app.state.game_manager.get_batch(batch_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/stats/{team_id}", response_model=TeamStats)
def get_team_stats(team_id: str, request: Request):
    return request.app.state.game_manager.get_team_stats(team_id)

