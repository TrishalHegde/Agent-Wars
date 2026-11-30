"""FastAPI HTTP server for the isolated Agent Runtime service."""

from typing import Any, Dict, List
from fastapi import FastAPI
from pydantic import BaseModel

from runner import execute_agent, validate_agent

app = FastAPI(title="Agent Wars Isolated Runtime", version="0.1.0")


class ExecuteRequest(BaseModel):
    files: Dict[str, str]
    observation: Dict[str, Any]
    timeout_seconds: float = 0.75


class ExecuteResponse(BaseModel):
    actions: Any
    logs: List[str]
    errors: List[str]


class ValidateRequest(BaseModel):
    files: Dict[str, str]


class ValidateResponse(BaseModel):
    valid: bool
    errors: List[str]


@app.get("/health")
def health():
    return {"status": "ok", "service": "agent-runtime"}


@app.post("/execute", response_model=ExecuteResponse)
def execute(req: ExecuteRequest):
    actions, logs, errors = execute_agent(
        req.files, req.observation, timeout_seconds=req.timeout_seconds
    )
    return ExecuteResponse(actions=actions, logs=logs, errors=errors)


@app.post("/validate", response_model=ValidateResponse)
def validate(req: ValidateRequest):
    valid, errors = validate_agent(req.files)
    return ValidateResponse(valid=valid, errors=errors)

