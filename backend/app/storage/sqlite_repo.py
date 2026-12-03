"""SQLite implementation of StorageRepository."""

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.agents.starter_agent import get_starter_files
from app.auth.security import hash_password
from app.config import ALLOWED_PARTICIPANT_FILES, DB_PATH
from app.schemas.api import SubmissionRecord
from app.storage.repository import StorageRepository


class SQLiteRepository(StorageRepository):
    """SQLite-backed storage with WAL concurrency, auth, submissions, matches, and tournaments."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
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
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    team_name TEXT NOT NULL,
                    callsign TEXT NOT NULL,
                    avatar TEXT NOT NULL,
                    allotted_astra TEXT NOT NULL DEFAULT 'agneyastra',
                    allotment_method TEXT NOT NULL DEFAULT 'default',
                    allotment_history_json TEXT NOT NULL DEFAULT '[]',
                    wins INTEGER NOT NULL DEFAULT 0,
                    losses INTEGER NOT NULL DEFAULT 0,
                    draws INTEGER NOT NULL DEFAULT 0,
                    rating INTEGER NOT NULL DEFAULT 1200,
                    created_at TEXT NOT NULL,
                    last_login_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );
                CREATE TABLE IF NOT EXISTS pvp_rooms (
                    room_code TEXT PRIMARY KEY,
                    host_user_id TEXT NOT NULL,
                    host_username TEXT NOT NULL,
                    host_team_name TEXT NOT NULL,
                    host_astra TEXT NOT NULL,
                    guest_user_id TEXT,
                    guest_username TEXT,
                    guest_team_name TEXT,
                    guest_astra TEXT,
                    map_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'waiting',
                    match_id TEXT,
                    winner TEXT,
                    host_files_json TEXT,
                    guest_files_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS event_config (
                    config_id INTEGER PRIMARY KEY CHECK (config_id = 1),
                    event_name TEXT NOT NULL,
                    registration_open INTEGER NOT NULL DEFAULT 1,
                    submissions_locked INTEGER NOT NULL DEFAULT 0,
                    match_creation_paused INTEGER NOT NULL DEFAULT 0,
                    tournament_format TEXT NOT NULL DEFAULT 'single_elimination',
                    max_players INTEGER NOT NULL DEFAULT 64,
                    announcement TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS admin_audit_logs (
                    log_id TEXT PRIMARY KEY,
                    actor_user_id TEXT NOT NULL,
                    actor_username TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS match_records (
                    match_id TEXT PRIMARY KEY,
                    match_type TEXT NOT NULL DEFAULT 'practice',
                    status TEXT NOT NULL DEFAULT 'created',
                    blue_user_id TEXT NOT NULL,
                    blue_username TEXT NOT NULL,
                    blue_team_name TEXT NOT NULL,
                    red_user_id TEXT NOT NULL,
                    red_username TEXT NOT NULL,
                    red_team_name TEXT NOT NULL,
                    map_id TEXT NOT NULL,
                    blue_astra TEXT NOT NULL,
                    red_astra TEXT NOT NULL,
                    winner TEXT,
                    reason TEXT,
                    duration_ticks INTEGER NOT NULL DEFAULT 0,
                    state_snapshot_json TEXT,
                    tournament_id TEXT,
                    fixture_id TEXT,
                    stats_applied INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS tournaments (
                    tournament_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    map_id TEXT NOT NULL,
                    format TEXT NOT NULL DEFAULT 'single_elimination',
                    status TEXT NOT NULL DEFAULT 'active',
                    champion_user_id TEXT,
                    champion_username TEXT,
                    champion_team_name TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tournament_fixtures (
                    fixture_id TEXT PRIMARY KEY,
                    tournament_id TEXT NOT NULL,
                    round_number INTEGER NOT NULL,
                    match_index INTEGER NOT NULL,
                    blue_user_id TEXT,
                    blue_username TEXT,
                    blue_team_name TEXT,
                    red_user_id TEXT,
                    red_username TEXT,
                    red_team_name TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    match_id TEXT,
                    winner_user_id TEXT,
                    winner_side TEXT,
                    resolution_note TEXT,
                    advanced INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (tournament_id) REFERENCES tournaments(tournament_id)
                );
                CREATE TABLE IF NOT EXISTS notifications (
                    notification_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )
            # Safe schema migrations for existing SQLite databases
            migrations = [
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'player'",
                "ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'active'",
                "ALTER TABLE users ADD COLUMN submission_locked INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE users ADD COLUMN locked_submission_id TEXT",
                "ALTER TABLE submissions ADD COLUMN lifecycle_status TEXT NOT NULL DEFAULT 'APPROVED'",
                "ALTER TABLE submissions ADD COLUMN is_locked INTEGER NOT NULL DEFAULT 0",
            ]
            for stmt in migrations:
                try:
                    conn.execute(stmt)
                except Exception:
                    pass

            # Seed default event config
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                INSERT OR IGNORE INTO event_config (
                    config_id, event_name, registration_open, submissions_locked,
                    match_creation_paused, tournament_format, max_players, announcement, updated_at
                ) VALUES (1, 'Agent Wars V1 Championship', 1, 0, 0, 'single_elimination', 64,
                          'Welcome to Agent Wars V1! Complete your Astra allotment, test in Studio, and submit your final TeamAgent.', ?)
                """,
                (now,),
            )

            # Seed default organizer/admin account if none exists
            admin_exists = conn.execute(
                "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
            ).fetchone()
            if not admin_exists:
                admin_pwd = os.getenv("AGENT_WARS_ADMIN_PASSWORD", "admin123")
                conn.execute(
                    """
                    INSERT OR IGNORE INTO users (
                        user_id, username, password_hash, team_name, callsign,
                        avatar, role, status, submission_locked, allotted_astra,
                        allotment_method, allotment_history_json,
                        wins, losses, draws, rating, created_at, last_login_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'admin', 'active', 0, 'aindrastra', 'default', '[]', 0, 0, 0, 1500, ?, ?)
                    """,
                    (
                        "usr_admin_01",
                        "admin",
                        hash_password(admin_pwd),
                        "Organizer Command",
                        "ADMIN-HQ",
                        "avatar_1",
                        now,
                        now,
                    ),
                )

            # Recovery (WS-03): mark any stale 'running' matches from prior crash as 'interrupted'
            conn.execute(
                "UPDATE match_records SET status = 'interrupted' WHERE status IN ('running', 'queued')"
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
        lifecycle_status: str = "APPROVED",
        is_locked: bool = False,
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
                    validation_status, validation_report, lifecycle_status, is_locked, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    submission_id,
                    team_id,
                    next_version,
                    json.dumps(snapshot_copy),
                    validation_status,
                    validation_report,
                    lifecycle_status,
                    1 if is_locked else 0,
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
            lifecycle_status=lifecycle_status,
            is_locked=is_locked,
            created_at=now,
        )

    def list_submissions(self, team_id: str) -> List[SubmissionRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT submission_id, team_id, version, code_snapshot_json,
                       validation_status, validation_report, lifecycle_status, is_locked, created_at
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
                lifecycle_status=r["lifecycle_status"] if "lifecycle_status" in r.keys() else "APPROVED",
                is_locked=bool(r["is_locked"]) if "is_locked" in r.keys() else False,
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

    # -----------------------------------------------------------------------
    # User Registration, Authentication & Profile Storage
    # -----------------------------------------------------------------------

    def create_user(
        self,
        username: str,
        password_hash: str,
        team_name: str,
        callsign: Optional[str] = None,
        allotted_astra: str = "agneyastra",
        allotment_method: str = "default",
    ) -> Dict[str, Any]:
        user_id = f"usr_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        cs = callsign or f"CMD-{username[:6].upper()}"
        avatar = f"avatar_{(abs(hash(username)) % 6) + 1}"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    user_id, username, password_hash, team_name, callsign,
                    avatar, allotted_astra, allotment_method, allotment_history_json,
                    wins, losses, draws, rating, created_at, last_login_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '[]', 0, 0, 0, 1200, ?, ?)
                """,
                (
                    user_id,
                    username,
                    password_hash,
                    team_name,
                    cs,
                    avatar,
                    allotted_astra,
                    allotment_method,
                    now,
                    now,
                ),
            )
        created = self.get_user_by_id(user_id)
        assert created is not None
        return created

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username,)
            ).fetchone()
            if not row:
                return None
            return dict(row)

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
            if not row:
                return None
            return dict(row)

    def create_session(self, user_id: str, token: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
                (token, user_id, now),
            )
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE user_id = ?",
                (now, user_id),
            )

    def get_user_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM users u
                JOIN sessions s ON u.user_id = s.user_id
                WHERE s.token = ?
                """,
                (token,),
            ).fetchone()
            if not row:
                return None
            return dict(row)

    def delete_session(self, token: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))

    def update_user_astra(
        self, user_id: str, astra: str, method: str
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT allotment_history_json FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row:
                return None
            history = json.loads(row["allotment_history_json"] or "[]")
            history.append({"astra": astra, "method": method, "timestamp": now})
            conn.execute(
                """
                UPDATE users
                SET allotted_astra = ?, allotment_method = ?, allotment_history_json = ?
                WHERE user_id = ?
                """,
                (astra, method, json.dumps(history), user_id),
            )
        return self.get_user_by_id(user_id)

    def update_user_match_stats(
        self, user_id: str, won: bool, is_draw: bool = False
    ) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT wins, losses, draws, rating FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row:
                return
            wins = row["wins"]
            losses = row["losses"]
            draws = row["draws"]
            rating = row["rating"]
            if is_draw:
                draws += 1
            elif won:
                wins += 1
                rating += 25
            else:
                losses += 1
                rating = max(100, rating - 20)
            conn.execute(
                """
                UPDATE users
                SET wins = ?, losses = ?, draws = ?, rating = ?
                WHERE user_id = ?
                """,
                (wins, losses, draws, rating, user_id),
            )

    def list_users(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT user_id, username, team_name, callsign, avatar, role, status,
                       submission_locked, locked_submission_id,
                       allotted_astra, allotment_method, wins, losses, draws, rating, created_at
                FROM users
                ORDER BY rating DESC, wins DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # -----------------------------------------------------------------------
    # Player-to-Player (PvP) Room Storage
    # -----------------------------------------------------------------------

    def create_pvp_room(
        self,
        room_code: str,
        host_user_id: str,
        host_username: str,
        host_team_name: str,
        host_astra: str,
        map_id: str,
        host_files: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pvp_rooms (
                    room_code, host_user_id, host_username, host_team_name, host_astra,
                    map_id, status, host_files_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'waiting', ?, ?, ?)
                """,
                (
                    room_code,
                    host_user_id,
                    host_username,
                    host_team_name,
                    host_astra,
                    map_id,
                    json.dumps(host_files) if host_files else None,
                    now,
                    now,
                ),
            )
        room = self.get_pvp_room(room_code)
        assert room is not None
        return room

    def get_pvp_room(self, room_code: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pvp_rooms WHERE room_code = ?", (room_code,)
            ).fetchone()
            if not row:
                return None
            return dict(row)

    def join_pvp_room(
        self,
        room_code: str,
        guest_user_id: str,
        guest_username: str,
        guest_team_name: str,
        guest_astra: str,
        guest_files: Optional[Dict[str, str]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE pvp_rooms
                SET guest_user_id = ?, guest_username = ?, guest_team_name = ?,
                    guest_astra = ?, guest_files_json = ?, status = 'ready', updated_at = ?
                WHERE room_code = ? AND status = 'waiting'
                """,
                (
                    guest_user_id,
                    guest_username,
                    guest_team_name,
                    guest_astra,
                    json.dumps(guest_files) if guest_files else None,
                    now,
                    room_code,
                ),
            )
        room = self.get_pvp_room(room_code)
        assert room is not None
        return room

    def update_pvp_room(
        self,
        room_code: str,
        status: Optional[str] = None,
        match_id: Optional[str] = None,
        winner: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now(timezone.utc).isoformat()
        updates = ["updated_at = ?"]
        params: List[Any] = [now]
        if status is not None:
            updates.append("status = ?")
            params.append(status)
        if match_id is not None:
            updates.append("match_id = ?")
            params.append(match_id)
        if winner is not None:
            updates.append("winner = ?")
            params.append(winner)
        params.append(room_code)
        query = f"UPDATE pvp_rooms SET {', '.join(updates)} WHERE room_code = ?"
        with self._connect() as conn:
            conn.execute(query, tuple(params))
        room = self.get_pvp_room(room_code)
        assert room is not None
        return room

    def list_pvp_rooms(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM pvp_rooms
                WHERE status IN ('waiting', 'ready', 'running')
                ORDER BY created_at DESC
                LIMIT 20
                """
            ).fetchall()
            return [dict(r) for r in rows]

    # -----------------------------------------------------------------------
    # Event Config, Admin Audit Logs & Submission Lifecycle (WS-02, WS-04)
    # -----------------------------------------------------------------------

    def get_event_config(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM event_config WHERE config_id = 1").fetchone()
            if not row:
                return {
                    "event_name": "Agent Wars V1 Championship",
                    "registration_open": True,
                    "submissions_locked": False,
                    "match_creation_paused": False,
                    "tournament_format": "single_elimination",
                    "max_players": 64,
                    "announcement": "",
                    "updated_at": "",
                }
            d = dict(row)
            d["registration_open"] = bool(d["registration_open"])
            d["submissions_locked"] = bool(d["submissions_locked"])
            d["match_creation_paused"] = bool(d["match_creation_paused"])
            return d

    def update_event_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        allowed = {
            "event_name",
            "registration_open",
            "submissions_locked",
            "match_creation_paused",
            "tournament_format",
            "max_players",
            "announcement",
        }
        clauses = ["updated_at = ?"]
        params: List[Any] = [now]
        for k, v in updates.items():
            if k in allowed and v is not None:
                clauses.append(f"{k} = ?")
                if isinstance(v, bool):
                    params.append(1 if v else 0)
                else:
                    params.append(v)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE event_config SET {', '.join(clauses)} WHERE config_id = 1",
                tuple(params),
            )
        return self.get_event_config()

    def add_audit_log(
        self,
        actor_user_id: str,
        actor_username: str,
        action: str,
        target_type: str,
        target_id: str,
        reason: str,
        outcome: str = "success",
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        log_id = f"aud_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO admin_audit_logs (
                    log_id, actor_user_id, actor_username, action,
                    target_type, target_id, reason, outcome, details_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log_id,
                    actor_user_id,
                    actor_username,
                    action,
                    target_type,
                    target_id,
                    reason,
                    outcome,
                    json.dumps(details or {}),
                    now,
                ),
            )
        return {
            "log_id": log_id,
            "actor_user_id": actor_user_id,
            "actor_username": actor_username,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "reason": reason,
            "outcome": outcome,
            "details": details or {},
            "created_at": now,
        }

    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM admin_audit_logs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["details"] = json.loads(d.pop("details_json", "{}") or "{}")
            out.append(d)
        return out

    def update_user_admin_fields(
        self,
        user_id: str,
        status: Optional[str] = None,
        role: Optional[str] = None,
        submission_locked: Optional[bool] = None,
        locked_submission_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if role is not None:
            clauses.append("role = ?")
            params.append(role)
        if submission_locked is not None:
            clauses.append("submission_locked = ?")
            params.append(1 if submission_locked else 0)
        if locked_submission_id is not None:
            clauses.append("locked_submission_id = ?")
            params.append(locked_submission_id)
        if not clauses:
            return self.get_user_by_id(user_id)
        params.append(user_id)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE users SET {', '.join(clauses)} WHERE user_id = ?",
                tuple(params),
            )
        return self.get_user_by_id(user_id)

    def get_submission_by_id(self, submission_id: str) -> Optional[SubmissionRecord]:
        with self._connect() as conn:
            r = conn.execute(
                """
                SELECT submission_id, team_id, version, code_snapshot_json,
                       validation_status, validation_report, lifecycle_status, is_locked, created_at
                FROM submissions WHERE submission_id = ?
                """,
                (submission_id,),
            ).fetchone()
        if not r:
            return None
        return SubmissionRecord(
            submission_id=r["submission_id"],
            team_id=r["team_id"],
            version=int(r["version"]),
            code_snapshot=json.loads(r["code_snapshot_json"]),
            validation_status=r["validation_status"],
            validation_report=r["validation_report"],
            lifecycle_status=r["lifecycle_status"] if "lifecycle_status" in r.keys() else "APPROVED",
            is_locked=bool(r["is_locked"]) if "is_locked" in r.keys() else False,
            created_at=r["created_at"],
        )

    def list_all_submissions(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.submission_id, s.team_id, s.version, s.validation_status,
                       s.validation_report, s.lifecycle_status, s.is_locked, s.created_at,
                       u.username, u.team_name
                FROM submissions s
                LEFT JOIN users u ON s.team_id = u.user_id
                ORDER BY s.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_locked"] = bool(d.get("is_locked", 0))
            out.append(d)
        return out

    def review_submission(
        self, submission_id: str, lifecycle_status: str, notes: str = ""
    ) -> Optional[SubmissionRecord]:
        is_locked = 1 if lifecycle_status == "LOCKED" else 0
        with self._connect() as conn:
            sub = conn.execute(
                "SELECT team_id, validation_report FROM submissions WHERE submission_id = ?",
                (submission_id,),
            ).fetchone()
            if not sub:
                return None
            new_report = sub["validation_report"]
            if notes:
                new_report = f"{new_report} | Organizer note: {notes}"
            conn.execute(
                """
                UPDATE submissions
                SET lifecycle_status = ?, is_locked = ?, validation_report = ?
                WHERE submission_id = ?
                """,
                (lifecycle_status, is_locked, new_report, submission_id),
            )
            if lifecycle_status == "LOCKED":
                conn.execute(
                    "UPDATE users SET submission_locked = 1, locked_submission_id = ? WHERE user_id = ?",
                    (submission_id, sub["team_id"]),
                )
        return self.get_submission_by_id(submission_id)

    def lock_all_latest_submissions(self) -> int:
        count = 0
        with self._connect() as conn:
            users = conn.execute(
                "SELECT user_id FROM users WHERE role = 'player' AND status = 'active'"
            ).fetchall()
            for u in users:
                uid = u["user_id"]
                latest = conn.execute(
                    """
                    SELECT submission_id FROM submissions
                    WHERE team_id = ? AND validation_status = 'valid'
                    ORDER BY version DESC LIMIT 1
                    """,
                    (uid,),
                ).fetchone()
                if latest:
                    sid = latest["submission_id"]
                    conn.execute(
                        "UPDATE submissions SET lifecycle_status = 'LOCKED', is_locked = 1 WHERE submission_id = ?",
                        (sid,),
                    )
                    conn.execute(
                        "UPDATE users SET submission_locked = 1, locked_submission_id = ? WHERE user_id = ?",
                        (sid, uid),
                    )
                    count += 1
                else:
                    conn.execute(
                        "UPDATE users SET submission_locked = 1 WHERE user_id = ?",
                        (uid,),
                    )
            conn.execute("UPDATE event_config SET submissions_locked = 1 WHERE config_id = 1")
        return count

    def get_player_match_code(
        self, user_id: str, prefer_locked: bool = True
    ) -> Dict[str, str]:
        """Resolve official code for a player: locked submission -> latest valid submission -> workspace."""
        user = self.get_user_by_id(user_id)
        if prefer_locked and user and user.get("locked_submission_id"):
            sub = self.get_submission_by_id(user["locked_submission_id"])
            if sub:
                return sub.code_snapshot
        subs = self.list_submissions(user_id)
        for s in subs:
            if s.validation_status == "valid" and s.lifecycle_status in ("APPROVED", "LOCKED"):
                return s.code_snapshot
        return self.get_workspace(user_id)

    # -----------------------------------------------------------------------
    # Persistent Match Records (WS-03, WS-04, WS-07)
    # -----------------------------------------------------------------------

    def create_managed_match(
        self,
        match_id: str,
        match_type: str,
        blue_user_id: str,
        blue_username: str,
        blue_team_name: str,
        red_user_id: str,
        red_username: str,
        red_team_name: str,
        map_id: str,
        blue_astra: str,
        red_astra: str,
        status: str = "running",
        tournament_id: Optional[str] = None,
        fixture_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO match_records (
                    match_id, match_type, status, blue_user_id, blue_username, blue_team_name,
                    red_user_id, red_username, red_team_name, map_id, blue_astra, red_astra,
                    tournament_id, fixture_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    match_id,
                    match_type,
                    status,
                    blue_user_id,
                    blue_username,
                    blue_team_name,
                    red_user_id,
                    red_username,
                    red_team_name,
                    map_id,
                    blue_astra,
                    red_astra,
                    tournament_id,
                    fixture_id,
                    now,
                ),
            )
        m_record = self.get_managed_match(match_id)
        assert m_record is not None
        return m_record

    def get_managed_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM match_records WHERE match_id = ?", (match_id,)
            ).fetchone()
            return dict(row) if row else None

    def update_managed_match(
        self,
        match_id: str,
        status: Optional[str] = None,
        winner: Optional[str] = None,
        reason: Optional[str] = None,
        duration_ticks: Optional[int] = None,
        state_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
            if status in ("completed", "cancelled", "failed", "stopped"):
                clauses.append("completed_at = ?")
                params.append(datetime.now(timezone.utc).isoformat())
        if winner is not None:
            clauses.append("winner = ?")
            params.append(winner)
        if reason is not None:
            clauses.append("reason = ?")
            params.append(reason)
        if duration_ticks is not None:
            clauses.append("duration_ticks = ?")
            params.append(duration_ticks)
        if state_snapshot is not None:
            clauses.append("state_snapshot_json = ?")
            params.append(json.dumps(state_snapshot))
        if not clauses:
            return self.get_managed_match(match_id)
        params.append(match_id)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE match_records SET {', '.join(clauses)} WHERE match_id = ?",
                tuple(params),
            )
        m_record = self.get_managed_match(match_id)
        assert m_record is not None
        return m_record

    def claim_match_stats_once(self, match_id: str) -> bool:
        """Atomically claim stats_applied=1 so duplicate completions cannot double-count ratings."""
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE match_records SET stats_applied = 1 WHERE match_id = ? AND stats_applied = 0",
                (match_id,),
            )
            return cur.rowcount == 1

    def list_managed_matches(
        self,
        status: Optional[str] = None,
        user_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        where = []
        params: List[Any] = []
        if status:
            where.append("status = ?")
            params.append(status)
        if user_id:
            where.append("(blue_user_id = ? OR red_user_id = ?)")
            params.extend([user_id, user_id])
        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM match_records {where_sql} ORDER BY created_at DESC LIMIT ?",
                tuple(params),
            ).fetchall()
            return [dict(r) for r in rows]

    # -----------------------------------------------------------------------
    # Tournament & Bracket Storage (WS-05)
    # -----------------------------------------------------------------------

    def create_tournament(
        self,
        name: str,
        map_id: str,
        fmt: str,
        participants: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        tournament_id = f"trn_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc).isoformat()

        # Pad participants to next power of 2 for single-elimination
        n = len(participants)
        size = 2
        while size < n:
            size *= 2
        rounds = 1
        tmp = size
        while tmp > 2:
            tmp //= 2
            rounds += 1

        padded: List[Optional[Dict[str, Any]]] = list(participants) + [None] * (size - n)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tournaments (tournament_id, name, map_id, format, status, created_at)
                VALUES (?, ?, ?, ?, 'active', ?)
                """,
                (tournament_id, name, map_id, fmt, now),
            )

            # Round 1 fixtures
            r1_count = size // 2
            for idx in range(r1_count):
                p1 = padded[idx * 2]
                p2 = padded[idx * 2 + 1]
                fid = f"fix_{tournament_id}_r1_{idx}"
                if p1 and p2:
                    conn.execute(
                        """
                        INSERT INTO tournament_fixtures (
                            fixture_id, tournament_id, round_number, match_index,
                            blue_user_id, blue_username, blue_team_name,
                            red_user_id, red_username, red_team_name, status
                        ) VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?, 'ready')
                        """,
                        (
                            fid,
                            tournament_id,
                            idx,
                            p1["user_id"],
                            p1["username"],
                            p1["team_name"],
                            p2["user_id"],
                            p2["username"],
                            p2["team_name"],
                        ),
                    )
                elif p1 and not p2:
                    # Bye — p1 auto-wins round 1
                    conn.execute(
                        """
                        INSERT INTO tournament_fixtures (
                            fixture_id, tournament_id, round_number, match_index,
                            blue_user_id, blue_username, blue_team_name,
                            status, winner_user_id, winner_side, resolution_note
                        ) VALUES (?, ?, 1, ?, ?, ?, ?, 'bye', ?, 'blue', 'Automatic Bye')
                        """,
                        (
                            fid,
                            tournament_id,
                            idx,
                            p1["user_id"],
                            p1["username"],
                            p1["team_name"],
                            p1["user_id"],
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO tournament_fixtures (
                            fixture_id, tournament_id, round_number, match_index, status
                        ) VALUES (?, ?, 1, ?, 'pending')
                        """,
                        (fid, tournament_id, idx),
                    )

            # Subsequent empty round fixtures
            for rnd in range(2, rounds + 1):
                cnt = size // (2 ** rnd)
                for idx in range(cnt):
                    fid = f"fix_{tournament_id}_r{rnd}_{idx}"
                    conn.execute(
                        """
                        INSERT INTO tournament_fixtures (
                            fixture_id, tournament_id, round_number, match_index, status
                        ) VALUES (?, ?, ?, ?, 'pending')
                        """,
                        (fid, tournament_id, rnd, idx),
                    )

        # Auto-advance any Round 1 Byes cleanly
        t_data = self.get_tournament(tournament_id)
        if t_data:
            for fx in t_data["fixtures"]:
                if fx["round_number"] == 1 and fx["status"] == "bye" and fx["winner_user_id"]:
                    self.advance_tournament_winner(
                        tournament_id=tournament_id,
                        fixture_id=fx["fixture_id"],
                        winner_user_id=fx["winner_user_id"],
                        winner_side="blue",
                        resolution_note="Automatic Bye",
                    )
        t_result = self.get_tournament(tournament_id)
        assert t_result is not None
        return t_result

    def get_tournament(self, tournament_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            t = conn.execute(
                "SELECT * FROM tournaments WHERE tournament_id = ?", (tournament_id,)
            ).fetchone()
            if not t:
                return None
            fixtures = conn.execute(
                """
                SELECT * FROM tournament_fixtures
                WHERE tournament_id = ?
                ORDER BY round_number ASC, match_index ASC
                """,
                (tournament_id,),
            ).fetchall()
            data = dict(t)
            data["fixtures"] = [dict(f) for f in fixtures]
            return data

    def list_tournaments(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT tournament_id FROM tournaments ORDER BY created_at DESC"
            ).fetchall()
        return [t for r in rows if (t := self.get_tournament(r["tournament_id"]))]

    def set_fixture_match(
        self, fixture_id: str, match_id: str, status: str = "running"
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE tournament_fixtures SET match_id = ?, status = ? WHERE fixture_id = ?",
                (match_id, status, fixture_id),
            )

    def advance_tournament_winner(
        self,
        tournament_id: str,
        fixture_id: str,
        winner_user_id: str,
        winner_side: str,
        resolution_note: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Idempotently mark fixture completed and place winner in the next round."""
        with self._connect() as conn:
            fx = conn.execute(
                "SELECT * FROM tournament_fixtures WHERE fixture_id = ? AND tournament_id = ?",
                (fixture_id, tournament_id),
            ).fetchone()
            if not fx:
                return None
            # Idempotency guard (WS-05): prevent duplicate advancement!
            cur = conn.execute(
                """
                UPDATE tournament_fixtures
                SET status = CASE WHEN status = 'bye' THEN 'bye' ELSE 'completed' END,
                    winner_user_id = ?, winner_side = ?, resolution_note = ?, advanced = 1
                WHERE fixture_id = ? AND advanced = 0
                """,
                (winner_user_id, winner_side, resolution_note, fixture_id),
            )
            if cur.rowcount == 0:
                return self.get_tournament(tournament_id)

            winner_user = self.get_user_by_id(winner_user_id)
            w_name = winner_user["username"] if winner_user else winner_user_id
            w_team = winner_user["team_name"] if winner_user else "Team"

            next_round = int(fx["round_number"]) + 1
            next_idx = int(fx["match_index"]) // 2
            slot_is_blue = int(fx["match_index"]) % 2 == 0

            next_fx = conn.execute(
                """
                SELECT * FROM tournament_fixtures
                WHERE tournament_id = ? AND round_number = ? AND match_index = ?
                """,
                (tournament_id, next_round, next_idx),
            ).fetchone()

            if not next_fx:
                # This was the final match -> crown Champion!
                conn.execute(
                    """
                    UPDATE tournaments
                    SET status = 'completed', champion_user_id = ?,
                        champion_username = ?, champion_team_name = ?
                    WHERE tournament_id = ?
                    """,
                    (winner_user_id, w_name, w_team, tournament_id),
                )
            else:
                if slot_is_blue:
                    conn.execute(
                        """
                        UPDATE tournament_fixtures
                        SET blue_user_id = ?, blue_username = ?, blue_team_name = ?
                        WHERE fixture_id = ?
                        """,
                        (winner_user_id, w_name, w_team, next_fx["fixture_id"]),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE tournament_fixtures
                        SET red_user_id = ?, red_username = ?, red_team_name = ?
                        WHERE fixture_id = ?
                        """,
                        (winner_user_id, w_name, w_team, next_fx["fixture_id"]),
                    )
                # Check if both slots in next_fx are now filled
                updated_next = conn.execute(
                    "SELECT * FROM tournament_fixtures WHERE fixture_id = ?",
                    (next_fx["fixture_id"],),
                ).fetchone()
                if updated_next["blue_user_id"] and updated_next["red_user_id"]:
                    conn.execute(
                        "UPDATE tournament_fixtures SET status = 'ready' WHERE fixture_id = ?",
                        (next_fx["fixture_id"],),
                    )

        t_result = self.get_tournament(tournament_id)
        assert t_result is not None
        return t_result

    # -----------------------------------------------------------------------
    # Participant Notifications (WS-06)
    # -----------------------------------------------------------------------

    def add_notification(
        self, user_id: str, category: str, title: str, message: str
    ) -> Dict[str, Any]:
        nid = f"ntf_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications (notification_id, user_id, category, title, message, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (nid, user_id, category, title, message, now),
            )
        return {
            "notification_id": nid,
            "user_id": user_id,
            "category": category,
            "title": title,
            "message": message,
            "is_read": False,
            "created_at": now,
        }

    def list_notifications(self, user_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM notifications
                WHERE user_id = ? OR user_id = 'ALL'
                ORDER BY created_at DESC LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_read"] = bool(d["is_read"])
            out.append(d)
        return out



