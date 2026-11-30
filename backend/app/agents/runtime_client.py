"""HTTP client for communicating with the isolated agent-runtime service."""

from typing import Any, Dict, List, Tuple
import httpx

from app.config import AGENT_TIMEOUT_SECONDS, RUNTIME_URL


class AgentRuntimeClient:
    """Calls the external agent-runtime service over HTTP."""

    def __init__(self, base_url: str = RUNTIME_URL) -> None:
        self.base_url = base_url.rstrip("/")

    async def decide(
        self,
        files: Dict[str, str],
        observation: Dict[str, Any],
        timeout_seconds: float = AGENT_TIMEOUT_SECONDS,
    ) -> Tuple[Any, List[str], List[str]]:
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds + 1.5) as client:
                resp = await client.post(
                    f"{self.base_url}/execute",
                    json={
                        "files": files,
                        "observation": observation,
                        "timeout_seconds": timeout_seconds,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return (
                    data.get("actions", []),
                    data.get("logs", []),
                    data.get("errors", []),
                )
        except httpx.HTTPError as exc:
            return (
                [],
                [],
                [f"Agent Runtime service unavailable at {self.base_url}: {exc}"],
            )

    async def validate(self, files: Dict[str, str]) -> Tuple[bool, List[str]]:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.base_url}/validate",
                    json={"files": files},
                )
                resp.raise_for_status()
                data = resp.json()
                return bool(data.get("valid", False)), list(data.get("errors", []))
        except httpx.HTTPError as exc:
            return False, [f"Agent Runtime service unavailable at {self.base_url}: {exc}"]

