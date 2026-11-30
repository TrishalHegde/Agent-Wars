"""SQLite implementation of StorageRepository."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from app.agents.starter_agent import get_starter_files
from app.config import ALLOWED_PARTICIPANT_FILES, DB_PATH
from app.schemas.api import SubmissionRecord
from app.storage.repository import StorageRepository


class SQLiteRepository(StorageRepository):
    """SQLite-backed storage for MVP."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workspaces (
                    team_id TEXT PRIMARY KEY,
                    files_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS submissions (
                    submission_id TEXT PRIMARY KEY,
                    team_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    code_snapshot_json TEXT NOT NULL,
                    validation_status TEXT NOT NULL,
                    validation_report TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS matches (
                    match_id TEXT PRIMARY KEY,
                    team_id TEXT NOT NULL DEFAULT 'team_blue',
                    map_id TEXT NOT NULL,
                    opponent_id TEXT NOT NULL,
                    winner TEXT NOT NULL,
                    duration_ticks INTEGER NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _migrate_legacy_files(self, team_id: str, files: Dict[str, str]) -> Dict[str, str]:
        """Migrate legacy workspaces to current 3-file starter and enforce allowlist.

        Handles:
        - Old 4-file workspace (README.md / config.py present)
        - Any workspace with files outside ALLOWED_PARTICIPANT_FILES
        - Any workspace missing INSTRUCTIONS.md or strategy.py
        """
        needs_save = False
        starter = get_starter_files()

        # --- Legacy migration: config.py / README.md era ---
        has_legacy = "README.md" in files or "config.py" in files
        if has_legacy:
            cfg = files.get("config.py", "")
            agent_code = files.get("agent.py", "")
            is_unmodified = (
                ("PATROL_OFFSET = 2" in cfg and "PREFER_ASTRA = True" in cfg and "choose_bot_action" in agent_code)
                or ("ENGAGE_RANGE: int = 3" in cfg and "ASTRA_CLUSTER_MIN: int = 2" in cfg and "_decide_for_bot" in agent_code)
            )
            if is_unmodified:
                # Completely unmodified old starter → replace with new starter
                files = dict(starter)
            else:
                # Participant has custom code → preserve agent.py and optional strategy.py;
                # strip legacy files but keep anything in the allowlist.
                files = {k: v for k, v in files.items() if k in ALLOWED_PARTICIPANT_FILES}
                if "INSTRUCTIONS.md" not in files:
                    files["INSTRUCTIONS.md"] = starter["INSTRUCTIONS.md"]
                if "agent.py" not in files:
                    files["agent.py"] = starter["agent.py"]
                # Add starter strategy.py only if not present (don't overwrite participant code)
                if "strategy.py" not in files:
                    files["strategy.py"] = starter["strategy.py"]
            needs_save = True

        # --- Enforce allowlist (strip any unauthorized filenames) ---
        filtered = {k: v for k, v in files.items() if k in ALLOWED_PARTICIPANT_FILES}
        if len(filtered) != len(files):
            files = filtered
            needs_save = True

        # --- Upgrade unmodified old starter that hardcoded agneyastra/varunastra ---
        if (
            "agent.py" in files
            and "if _want_astra(bot, enemies):" in files["agent.py"]
            and '"astra": "agneyastra"' in files["agent.py"]
        ):
            files["agent.py"] = starter["agent.py"]
            needs_save = True

        # --- Ensure required files are always present ---
        if "INSTRUCTIONS.md" not in files:
            files["INSTRUCTIONS.md"] = starter["INSTRUCTIONS.md"]
            needs_save = True
        if "agent.py" not in files:
            files["agent.py"] = starter["agent.py"]
            needs_save = True
        # Add starter strategy.py if missing (do not overwrite if participant has custom one)
        if "strategy.py" not in files:
            files["strategy.py"] = starter["strategy.py"]
            needs_save = True

        if needs_save:
            self.save_workspace(team_id, files)
        return files

    def get_workspace(self, team_id: str) -> Dict[str, str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT files_json FROM workspaces WHERE team_id = ?", (team_id,)
            ).fetchone()
            if not row and team_id == "team_blue":
                legacy = conn.execute(
                    "SELECT files_json FROM workspaces WHERE team_id = ?", ("team_alpha",)
                ).fetchone()
                if legacy:
                    files = json.loads(legacy["files_json"])
                    migrated = self._migrate_legacy_files(team_id, files)
                    self.save_workspace(team_id, migrated)
                    return migrated
        if row:
            files = json.loads(row["files_json"])
            return self._migrate_legacy_files(team_id, files)
        starter = get_starter_files()
        self.save_workspace(team_id, starter)
        return starter

    def save_workspace(self, team_id: str, files: Dict[str, str]) -> Dict[str, str]:
        # Enforce allowlist: reject any filename not in ALLOWED_PARTICIPANT_FILES.
        # This prevents injection of engine source filenames into the workspace DB,
        # even if someone crafts a malicious PUT request.
        rejected = [k for k in files if k not in ALLOWED_PARTICIPANT_FILES]
        if rejected:
            import logging
            logging.getLogger(__name__).warning(
                "save_workspace(%s): rejected non-participant file(s): %s", team_id, rejected
            )
        filtered = {k: v for k, v in files.items() if k in ALLOWED_PARTICIPANT_FILES}

        now = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(filtered)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workspaces (team_id, files_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(team_id) DO UPDATE SET
                    files_json = excluded.files_json,
                    updated_at = excluded.updated_at
                """,
                (team_id, payload, now),
            )
        return filtered

    def reset_workspace(self, team_id: str) -> Dict[str, str]:
        starter = get_starter_files()
        return self.save_workspace(team_id, starter)

    def create_submission(
        self,
        team_id: str,
        code_snapshot: Dict[str, str],
        validation_status: str,
        validation_report: str,
    ) -> SubmissionRecord:
        now = datetime.now(timezone.utc).isoformat()
        submission_id = f"sub_{uuid.uuid4().hex[:10]}"
        # Deep copy via JSON roundtrip to guarantee immutability
        snapshot_copy = json.loads(json.dumps(code_snapshot))

        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS max_ver FROM submissions WHERE team_id = ?",
                (team_id,),
            ).fetchone()
            next_version = int(row["max_ver"]) + 1
            conn.execute(
                """
                INSERT INTO submissions (
                    submission_id, team_id, version, code_snapshot_json,
                    validation_status, validation_report, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    submission_id,
                    team_id,
                    next_version,
                    json.dumps(snapshot_copy),
                    validation_status,
                    validation_report,
                    now,
                ),
            )

        return SubmissionRecord(
            submission_id=submission_id,
            team_id=team_id,
            version=next_version,
            code_snapshot=snapshot_copy,
            validation_status=validation_status,
            validation_report=validation_report,
            created_at=now,
        )

    def list_submissions(self, team_id: str) -> List[SubmissionRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT submission_id, team_id, version, code_snapshot_json,
                       validation_status, validation_report, created_at
                FROM submissions
                WHERE team_id = ?
                ORDER BY version DESC
                """,
                (team_id,),
            ).fetchall()

        return [
            SubmissionRecord(
                submission_id=r["submission_id"],
                team_id=r["team_id"],
                version=int(r["version"]),
                code_snapshot=json.loads(r["code_snapshot_json"]),
                validation_status=r["validation_status"],
                validation_report=r["validation_report"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def save_match_result(
        self,
        match_id: str,
        map_id: str,
        opponent_id: str,
        winner: str,
        duration_ticks: int,
        summary: Dict[str, Any],
        team_id: str = "team_blue",
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            # Add team_id column if it doesn't exist (migration for existing DBs)
            try:
                conn.execute("ALTER TABLE matches ADD COLUMN team_id TEXT NOT NULL DEFAULT 'team_blue'")
            except Exception:
                pass  # Column already exists
            conn.execute(
                """
                INSERT OR REPLACE INTO matches (
                    match_id, team_id, map_id, opponent_id, winner,
                    duration_ticks, summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    match_id,
                    team_id,
                    map_id,
                    opponent_id,
                    winner,
                    duration_ticks,
                    json.dumps(summary),
                    now,
                ),
            )

    def get_team_stats(self, team_id: str) -> Dict[str, Any]:
        """Return aggregated match statistics for a team from match history."""
        with self._connect() as conn:
            # Ensure column exists for older DBs
            try:
                conn.execute("ALTER TABLE matches ADD COLUMN team_id TEXT NOT NULL DEFAULT 'team_blue'")
            except Exception:
                pass

            rows = conn.execute(
                """
                SELECT winner, duration_ticks, summary_json
                FROM matches
                WHERE team_id = ?
                ORDER BY created_at DESC
                """,
                (team_id,),
            ).fetchall()

        total = len(rows)
        if total == 0:
            return {
                "team_id": team_id,
                "total_matches": 0,
                "wins": 0,
                "losses": 0,
                "draws": 0,
                "win_rate": 0.0,
                "avg_duration_ticks": 0.0,
                "avg_remaining_hp": 0.0,
                "total_damage_dealt": 0,
                "total_damage_received": 0,
                "total_astras_used": 0,
                "total_eliminations": 0,
                "total_deaths": 0,
            }

        wins = sum(1 for r in rows if r["winner"] == "blue")
        losses = sum(1 for r in rows if r["winner"] == "red")
        draws = total - wins - losses
        avg_duration = sum(r["duration_ticks"] for r in rows) / total

        total_dmg_dealt = 0
        total_dmg_recv = 0
        total_rem_hp = 0
        total_astras = 0
        total_elims = 0
        total_deaths = 0
        for r in rows:
            try:
                s = json.loads(r["summary_json"])
                total_dmg_dealt += s.get("blue_damage_dealt", 0)
                total_dmg_recv += s.get("red_damage_dealt", 0)
                total_rem_hp += s.get("blue_remaining_hp", 0)
                for b in s.get("bots", []):
                    if b.get("team") == "blue":
                        total_astras += b.get("astras_used", 0)
                        if not b.get("alive", True):
                            total_deaths += 1
                    elif b.get("team") == "red" and not b.get("alive", True):
                        total_elims += 1
            except Exception:
                pass

        return {
            "team_id": team_id,
            "total_matches": total,
            "wins": wins,
            "losses": losses,
            "draws": draws,
            "win_rate": round(wins / total, 3),
            "avg_duration_ticks": round(avg_duration, 1),
            "avg_remaining_hp": round(total_rem_hp / total, 1),
            "total_damage_dealt": total_dmg_dealt,
            "total_damage_received": total_dmg_recv,
            "total_astras_used": total_astras,
            "total_eliminations": total_elims,
            "total_deaths": total_deaths,
        }

