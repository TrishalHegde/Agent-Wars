"""Abstract StorageRepository interface for workspaces, submissions, and matches."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List

from app.schemas.api import SubmissionRecord


class StorageRepository(ABC):
    """Repository abstraction so SQLite can be swapped for PostgreSQL later."""

    @abstractmethod
    def get_workspace(self, team_id: str) -> Dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def save_workspace(self, team_id: str, files: Dict[str, str]) -> Dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def reset_workspace(self, team_id: str) -> Dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def create_submission(
        self,
        team_id: str,
        code_snapshot: Dict[str, str],
        validation_status: str,
        validation_report: str,
    ) -> SubmissionRecord:
        raise NotImplementedError

    @abstractmethod
    def list_submissions(self, team_id: str) -> List[SubmissionRecord]:
        raise NotImplementedError

    @abstractmethod
    def save_match_result(
        self,
        match_id: str,
        map_id: str,
        opponent_id: str,
        winner: str,
        duration_ticks: int,
        summary: Dict[str, Any],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_team_stats(self, team_id: str) -> Dict[str, Any]:
        raise NotImplementedError

