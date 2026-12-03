"""PostgreSQL (Neon) implementation of StorageRepository."""

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, cast

import psycopg
from psycopg.rows import DictRow, dict_row

from app.agents.starter_agent import get_starter_files
from app.auth.security import hash_password
from app.config import ALLOWED_PARTICIPANT_FILES
from app.schemas.api import SubmissionRecord
from app.storage.repository import StorageRepository


class PostgresRepository(StorageRepository):
    """PostgreSQL-backed storage (Neon / managed Postgres) with full feature parity."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._local = threading.local()
        self._init_db()

    def _connect(self) -> psycopg.Connection[DictRow]:
        conn: Optional[psycopg.Connection[DictRow]] = getattr(self._local, "conn", None)
        if conn is not None and not conn.closed and not conn.broken:
            return conn
        conn = cast(
            psycopg.Connection[DictRow],
            psycopg.connect(self.database_url, row_factory=cast(Any, dict_row), autocommit=True),
        )
        self._local.conn = conn
        return conn

    def _init_db(self) -> None:
        ddl_statements = [
            """
            CREATE TABLE IF NOT EXISTS workspaces (
                team_id TEXT PRIMARY KEY,
                files_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS submissions (
                submission_id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                code_snapshot_json TEXT NOT NULL,
                validation_status TEXT NOT NULL,
                validation_report TEXT NOT NULL,
                lifecycle_status TEXT NOT NULL DEFAULT 'APPROVED',
                is_locked INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS matches (
                match_id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL DEFAULT 'team_blue',
                map_id TEXT NOT NULL,
                opponent_id TEXT NOT NULL,
                winner TEXT NOT NULL,
                duration_ticks INTEGER NOT NULL,
                summary_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                team_name TEXT NOT NULL,
                callsign TEXT NOT NULL,
                avatar TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'player',
                status TEXT NOT NULL DEFAULT 'active',
                submission_locked INTEGER NOT NULL DEFAULT 0,
                locked_submission_id TEXT,
                allotted_astra TEXT NOT NULL DEFAULT 'agneyastra',
                allotment_method TEXT NOT NULL DEFAULT 'default',
                allotment_history_json TEXT NOT NULL DEFAULT '[]',
                wins INTEGER NOT NULL DEFAULT 0,
                losses INTEGER NOT NULL DEFAULT 0,
                draws INTEGER NOT NULL DEFAULT 0,
                rating INTEGER NOT NULL DEFAULT 1200,
                created_at TEXT NOT NULL,
                last_login_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                created_at TEXT NOT NULL
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS tournament_fixtures (
                fixture_id TEXT PRIMARY KEY,
                tournament_id TEXT NOT NULL REFERENCES tournaments(tournament_id) ON DELETE CASCADE,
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
                advanced INTEGER NOT NULL DEFAULT 0
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS notifications (
                notification_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """,
        ]

        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            for ddl in ddl_statements:
                conn.execute(cast(Any, ddl))

            # Indexes for multi-user query speed
            conn.execute("CREATE INDEX IF NOT EXISTS idx_submissions_team ON submissions(team_id, version DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_matches_team ON matches(team_id, created_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_match_records_status ON match_records(status, created_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, created_at DESC)")

            # Seed default event config
            conn.execute(
                """
                INSERT INTO event_config (
                    config_id, event_name, registration_open, submissions_locked,
                    match_creation_paused, tournament_format, max_players, announcement, updated_at
                ) VALUES (
                    1, 'Agent Wars V1 Championship', 1, 0, 0, 'single_elimination', 64,
                    'Welcome to Agent Wars V1! Complete your Astra allotment, test in Studio, and submit your final TeamAgent.', %s
                )
                ON CONFLICT (config_id) DO NOTHING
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
                    INSERT INTO users (
                        user_id, username, password_hash, team_name, callsign,
                        avatar, role, status, submission_locked, allotted_astra,
                        allotment_method, allotment_history_json,
                        wins, losses, draws, rating, created_at, last_login_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, 'admin', 'active', 0, 'aindrastra', 'default', '[]', 0, 0, 0, 1500, %s, %s)
                    ON CONFLICT (user_id) DO NOTHING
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

            # Mark stale running/queued matches as interrupted on startup
            conn.execute(
                "UPDATE match_records SET status = 'interrupted' WHERE status IN ('running', 'queued')"
            )

    def _migrate_legacy_files(self, team_id: str, files: Dict[str, str]) -> Dict[str, str]:
        needs_save = False
        starter = get_starter_files()

        filtered = {k: v for k, v in files.items() if k in ALLOWED_PARTICIPANT_FILES}
        if len(filtered) != len(files):
            files = filtered
            needs_save = True

        for req in ("INSTRUCTIONS.md", "agent.py", "strategy.py"):
            if req not in files:
                files[req] = starter[req]
                needs_save = True

        if needs_save:
            self.save_workspace(team_id, files)
        return files

    # -----------------------------------------------------------------------
    # Workspaces, Submissions, and Practice Stats
    # -----------------------------------------------------------------------

    def get_workspace(self, team_id: str) -> Dict[str, str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT files_json FROM workspaces WHERE team_id = %s", (team_id,)
            ).fetchone()
        if row:
            files = json.loads(row["files_json"])
            return self._migrate_legacy_files(team_id, files)
        starter = get_starter_files()
        self.save_workspace(team_id, starter)
        return starter

    def save_workspace(self, team_id: str, files: Dict[str, str]) -> Dict[str, str]:
        rejected = [k for k in files if k not in ALLOWED_PARTICIPANT_FILES]
        if rejected:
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
                VALUES (%s, %s, %s)
                ON CONFLICT (team_id) DO UPDATE SET
                    files_json = EXCLUDED.files_json,
                    updated_at = EXCLUDED.updated_at
                """,
                (team_id, payload, now),
            )
        return filtered

    def reset_workspace(self, team_id: str) -> Dict[str, str]:
        return self.save_workspace(team_id, get_starter_files())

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
        snapshot_copy = json.loads(json.dumps(code_snapshot))

        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS max_ver FROM submissions WHERE team_id = %s",
                (team_id,),
            ).fetchone()
            next_version = int(row["max_ver"]) + 1 if row else 1
            conn.execute(
                """
                INSERT INTO submissions (
                    submission_id, team_id, version, code_snapshot_json,
                    validation_status, validation_report, lifecycle_status, is_locked, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                WHERE team_id = %s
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
                lifecycle_status=r.get("lifecycle_status", "APPROVED"),
                is_locked=bool(r.get("is_locked", 0)),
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
            conn.execute(
                """
                INSERT INTO matches (
                    match_id, team_id, map_id, opponent_id, winner,
                    duration_ticks, summary_json, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (match_id) DO UPDATE SET
                    team_id = EXCLUDED.team_id,
                    map_id = EXCLUDED.map_id,
                    opponent_id = EXCLUDED.opponent_id,
                    winner = EXCLUDED.winner,
                    duration_ticks = EXCLUDED.duration_ticks,
                    summary_json = EXCLUDED.summary_json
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

    def get_team_stats(self, team_id: str = "team_blue") -> Dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT winner, duration_ticks, summary_json
                FROM matches
                WHERE team_id = %s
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
        total_dmg_dealt = total_dmg_recv = total_rem_hp = total_astras = total_elims = total_deaths = 0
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
    # Users & Sessions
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
                    avatar, role, status, submission_locked, allotted_astra,
                    allotment_method, allotment_history_json,
                    wins, losses, draws, rating, created_at, last_login_at
                ) VALUES (%s, %s, %s, %s, %s, %s, 'player', 'active', 0, %s, %s, '[]', 0, 0, 0, 1200, %s, %s)
                """,
                (user_id, username, password_hash, team_name, cs, avatar, allotted_astra, allotment_method, now, now),
            )
        created = self.get_user_by_id(user_id)
        assert created is not None
        return created

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(%s)", (username,)
            ).fetchone()

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute("SELECT * FROM users WHERE user_id = %s", (user_id,)).fetchone()

    def create_session(self, user_id: str, token: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (token, user_id, created_at) VALUES (%s, %s, %s)",
                (token, user_id, now),
            )
            conn.execute("UPDATE users SET last_login_at = %s WHERE user_id = %s", (now, user_id))

    def get_user_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT u.* FROM users u
                JOIN sessions s ON u.user_id = s.user_id
                WHERE s.token = %s
                """,
                (token,),
            ).fetchone()

    def delete_session(self, token: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = %s", (token,))

    def update_user_astra(self, user_id: str, astra: str, method: str) -> Optional[Dict[str, Any]]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT allotment_history_json FROM users WHERE user_id = %s", (user_id,)
            ).fetchone()
            if not row:
                return None
            history = json.loads(row["allotment_history_json"] or "[]")
            history.append({"astra": astra, "method": method, "timestamp": now})
            conn.execute(
                """
                UPDATE users
                SET allotted_astra = %s, allotment_method = %s, allotment_history_json = %s
                WHERE user_id = %s
                """,
                (astra, method, json.dumps(history), user_id),
            )
        created = self.get_user_by_id(user_id)
        assert created is not None
        return created

    def update_user_match_stats(self, user_id: str, won: bool, is_draw: bool = False) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT wins, losses, draws, rating FROM users WHERE user_id = %s", (user_id,)
            ).fetchone()
            if not row:
                return
            wins, losses, draws, rating = row["wins"], row["losses"], row["draws"], row["rating"]
            if is_draw:
                draws += 1
            elif won:
                wins += 1
                rating += 25
            else:
                losses += 1
                rating = max(100, rating - 20)
            conn.execute(
                "UPDATE users SET wins = %s, losses = %s, draws = %s, rating = %s WHERE user_id = %s",
                (wins, losses, draws, rating, user_id),
            )

    def list_users(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT user_id, username, team_name, callsign, avatar, role, status,
                       submission_locked, locked_submission_id,
                       allotted_astra, allotment_method, wins, losses, draws, rating, created_at
                FROM users
                ORDER BY rating DESC, wins DESC
                LIMIT %s
                """,
                (limit,),
            ).fetchall()

    # -----------------------------------------------------------------------
    # PvP Rooms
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
                ) VALUES (%s, %s, %s, %s, %s, %s, 'waiting', %s, %s, %s)
                """,
                (
                    room_code, host_user_id, host_username, host_team_name, host_astra,
                    map_id, json.dumps(host_files) if host_files else None, now, now,
                ),
            )
        room = self.get_pvp_room(room_code)
        assert room is not None
        return room

    def get_pvp_room(self, room_code: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute("SELECT * FROM pvp_rooms WHERE room_code = %s", (room_code,)).fetchone()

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
                SET guest_user_id = %s, guest_username = %s, guest_team_name = %s,
                    guest_astra = %s, guest_files_json = %s, status = 'ready', updated_at = %s
                WHERE room_code = %s AND status = 'waiting'
                """,
                (
                    guest_user_id, guest_username, guest_team_name, guest_astra,
                    json.dumps(guest_files) if guest_files else None, now, room_code,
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
        updates = ["updated_at = %s"]
        params: List[Any] = [now]
        if status is not None:
            updates.append("status = %s")
            params.append(status)
        if match_id is not None:
            updates.append("match_id = %s")
            params.append(match_id)
        if winner is not None:
            updates.append("winner = %s")
            params.append(winner)
        params.append(room_code)
        with self._connect() as conn:
            conn.execute(
                cast(Any, f"UPDATE pvp_rooms SET {', '.join(updates)} WHERE room_code = %s"),
                tuple(params),
            )
        room = self.get_pvp_room(room_code)
        assert room is not None
        return room

    def list_pvp_rooms(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT * FROM pvp_rooms
                WHERE status IN ('waiting', 'ready', 'running')
                ORDER BY created_at DESC LIMIT 20
                """
            ).fetchall()

    # -----------------------------------------------------------------------
    # Event Config, Admin Audit Logs, Submissions, Matches, Tournaments, Notifications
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
        row["registration_open"] = bool(row["registration_open"])
        row["submissions_locked"] = bool(row["submissions_locked"])
        row["match_creation_paused"] = bool(row["match_creation_paused"])
        return row

    def update_event_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        allowed = {
            "event_name", "registration_open", "submissions_locked",
            "match_creation_paused", "tournament_format", "max_players", "announcement",
        }
        clauses = ["updated_at = %s"]
        params: List[Any] = [now]
        for k, v in updates.items():
            if k in allowed and v is not None:
                clauses.append(f"{k} = %s")
                params.append((1 if v else 0) if isinstance(v, bool) else v)
        with self._connect() as conn:
            conn.execute(
                cast(Any, f"UPDATE event_config SET {', '.join(clauses)} WHERE config_id = 1"),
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
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (log_id, actor_user_id, actor_username, action, target_type, target_id, reason, outcome, json.dumps(details or {}), now),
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
                "SELECT * FROM admin_audit_logs ORDER BY created_at DESC LIMIT %s", (limit,)
            ).fetchall()
        for r in rows:
            r["details"] = json.loads(r.pop("details_json", "{}") or "{}")
        return rows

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
            clauses.append("status = %s")
            params.append(status)
        if role is not None:
            clauses.append("role = %s")
            params.append(role)
        if submission_locked is not None:
            clauses.append("submission_locked = %s")
            params.append(1 if submission_locked else 0)
        if locked_submission_id is not None:
            clauses.append("locked_submission_id = %s")
            params.append(locked_submission_id)
        if not clauses:
            return self.get_user_by_id(user_id)
        params.append(user_id)
        with self._connect() as conn:
            conn.execute(cast(Any, f"UPDATE users SET {', '.join(clauses)} WHERE user_id = %s"), tuple(params))
        created = self.get_user_by_id(user_id)
        assert created is not None
        return created

    def get_submission_by_id(self, submission_id: str) -> Optional[SubmissionRecord]:
        with self._connect() as conn:
            r = conn.execute(
                """
                SELECT submission_id, team_id, version, code_snapshot_json,
                       validation_status, validation_report, lifecycle_status, is_locked, created_at
                FROM submissions WHERE submission_id = %s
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
            lifecycle_status=r.get("lifecycle_status", "APPROVED"),
            is_locked=bool(r.get("is_locked", 0)),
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
                ORDER BY s.created_at DESC LIMIT %s
                """,
                (limit,),
            ).fetchall()
        for r in rows:
            r["is_locked"] = bool(r.get("is_locked", 0))
        return rows

    def review_submission(
        self, submission_id: str, lifecycle_status: str, notes: str = ""
    ) -> Optional[SubmissionRecord]:
        is_locked = 1 if lifecycle_status == "LOCKED" else 0
        with self._connect() as conn:
            sub = conn.execute(
                "SELECT team_id, validation_report FROM submissions WHERE submission_id = %s",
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
                SET lifecycle_status = %s, is_locked = %s, validation_report = %s
                WHERE submission_id = %s
                """,
                (lifecycle_status, is_locked, new_report, submission_id),
            )
            if lifecycle_status == "LOCKED":
                conn.execute(
                    "UPDATE users SET submission_locked = 1, locked_submission_id = %s WHERE user_id = %s",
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
                    WHERE team_id = %s AND validation_status = 'valid'
                    ORDER BY version DESC LIMIT 1
                    """,
                    (uid,),
                ).fetchone()
                if latest:
                    sid = latest["submission_id"]
                    conn.execute(
                        "UPDATE submissions SET lifecycle_status = 'LOCKED', is_locked = 1 WHERE submission_id = %s",
                        (sid,),
                    )
                    conn.execute(
                        "UPDATE users SET submission_locked = 1, locked_submission_id = %s WHERE user_id = %s",
                        (sid, uid),
                    )
                    count += 1
                else:
                    conn.execute("UPDATE users SET submission_locked = 1 WHERE user_id = %s", (uid,))
            conn.execute("UPDATE event_config SET submissions_locked = 1 WHERE config_id = 1")
        return count

    def get_player_match_code(self, user_id: str, prefer_locked: bool = True) -> Dict[str, str]:
        user = self.get_user_by_id(user_id)
        if prefer_locked and user and user.get("locked_submission_id"):
            sub = self.get_submission_by_id(user["locked_submission_id"])
            if sub:
                return sub.code_snapshot
        for s in self.list_submissions(user_id):
            if s.validation_status == "valid" and s.lifecycle_status in ("APPROVED", "LOCKED"):
                return s.code_snapshot
        return self.get_workspace(user_id)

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
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    match_id, match_type, status, blue_user_id, blue_username, blue_team_name,
                    red_user_id, red_username, red_team_name, map_id, blue_astra, red_astra,
                    tournament_id, fixture_id, now,
                ),
            )
        record = self.get_managed_match(match_id)
        assert record is not None
        return record

    def get_managed_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute("SELECT * FROM match_records WHERE match_id = %s", (match_id,)).fetchone()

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
            clauses.append("status = %s")
            params.append(status)
            if status in ("completed", "cancelled", "failed", "stopped"):
                clauses.append("completed_at = %s")
                params.append(datetime.now(timezone.utc).isoformat())
        if winner is not None:
            clauses.append("winner = %s")
            params.append(winner)
        if reason is not None:
            clauses.append("reason = %s")
            params.append(reason)
        if duration_ticks is not None:
            clauses.append("duration_ticks = %s")
            params.append(duration_ticks)
        if state_snapshot is not None:
            clauses.append("state_snapshot_json = %s")
            params.append(json.dumps(state_snapshot))
        if not clauses:
            return self.get_managed_match(match_id)
        params.append(match_id)
        with self._connect() as conn:
            conn.execute(cast(Any, f"UPDATE match_records SET {', '.join(clauses)} WHERE match_id = %s"), tuple(params))
        record = self.get_managed_match(match_id)
        assert record is not None
        return record

    def claim_match_stats_once(self, match_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE match_records SET stats_applied = 1 WHERE match_id = %s AND stats_applied = 0",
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
            where.append("status = %s")
            params.append(status)
        if user_id:
            where.append("(blue_user_id = %s OR red_user_id = %s)")
            params.extend([user_id, user_id])
        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        params.append(limit)
        with self._connect() as conn:
            return conn.execute(
                cast(Any, f"SELECT * FROM match_records {where_sql} ORDER BY created_at DESC LIMIT %s"),
                tuple(params),
            ).fetchall()

    def create_tournament(
        self,
        name: str,
        map_id: str,
        fmt: str,
        participants: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        tournament_id = f"trn_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc).isoformat()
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
                "INSERT INTO tournaments (tournament_id, name, map_id, format, status, created_at) VALUES (%s, %s, %s, %s, 'active', %s)",
                (tournament_id, name, map_id, fmt, now),
            )
            for idx in range(size // 2):
                p1, p2 = padded[idx * 2], padded[idx * 2 + 1]
                fid = f"fix_{tournament_id}_r1_{idx}"
                if p1 and p2:
                    conn.execute(
                        """
                        INSERT INTO tournament_fixtures (
                            fixture_id, tournament_id, round_number, match_index,
                            blue_user_id, blue_username, blue_team_name,
                            red_user_id, red_username, red_team_name, status
                        ) VALUES (%s, %s, 1, %s, %s, %s, %s, %s, %s, %s, 'ready')
                        """,
                        (fid, tournament_id, idx, p1["user_id"], p1["username"], p1["team_name"], p2["user_id"], p2["username"], p2["team_name"]),
                    )
                elif p1 and not p2:
                    conn.execute(
                        """
                        INSERT INTO tournament_fixtures (
                            fixture_id, tournament_id, round_number, match_index,
                            blue_user_id, blue_username, blue_team_name,
                            status, winner_user_id, winner_side, resolution_note
                        ) VALUES (%s, %s, 1, %s, %s, %s, %s, 'bye', %s, 'blue', 'Automatic Bye')
                        """,
                        (fid, tournament_id, idx, p1["user_id"], p1["username"], p1["team_name"], p1["user_id"]),
                    )
                else:
                    conn.execute(
                        "INSERT INTO tournament_fixtures (fixture_id, tournament_id, round_number, match_index, status) VALUES (%s, %s, 1, %s, 'pending')",
                        (fid, tournament_id, idx),
                    )
            for rnd in range(2, rounds + 1):
                for idx in range(size // (2 ** rnd)):
                    fid = f"fix_{tournament_id}_r{rnd}_{idx}"
                    conn.execute(
                        "INSERT INTO tournament_fixtures (fixture_id, tournament_id, round_number, match_index, status) VALUES (%s, %s, %s, %s, 'pending')",
                        (fid, tournament_id, rnd, idx),
                    )

        t_data = self.get_tournament(tournament_id)
        if t_data:
            for fx in t_data["fixtures"]:
                if fx["round_number"] == 1 and fx["status"] == "bye" and fx["winner_user_id"]:
                    self.advance_tournament_winner(
                        tournament_id, fx["fixture_id"], fx["winner_user_id"], "blue", "Automatic Bye"
                    )
        result = self.get_tournament(tournament_id)
        assert result is not None
        return result

    def get_tournament(self, tournament_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            t = conn.execute(
                "SELECT * FROM tournaments WHERE tournament_id = %s", (tournament_id,)
            ).fetchone()
            if not t:
                return None
            fixtures = conn.execute(
                "SELECT * FROM tournament_fixtures WHERE tournament_id = %s ORDER BY round_number ASC, match_index ASC",
                (tournament_id,),
            ).fetchall()
        t["fixtures"] = fixtures
        return t

    def list_tournaments(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT tournament_id FROM tournaments ORDER BY created_at DESC").fetchall()
        return [t for r in rows if (t := self.get_tournament(r["tournament_id"]))]

    def set_fixture_match(self, fixture_id: str, match_id: str, status: str = "running") -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE tournament_fixtures SET match_id = %s, status = %s WHERE fixture_id = %s",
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
        with self._connect() as conn:
            fx = conn.execute(
                "SELECT * FROM tournament_fixtures WHERE fixture_id = %s AND tournament_id = %s",
                (fixture_id, tournament_id),
            ).fetchone()
            if not fx:
                return None
            cur = conn.execute(
                """
                UPDATE tournament_fixtures
                SET status = CASE WHEN status = 'bye' THEN 'bye' ELSE 'completed' END,
                    winner_user_id = %s, winner_side = %s, resolution_note = %s, advanced = 1
                WHERE fixture_id = %s AND advanced = 0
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
                "SELECT * FROM tournament_fixtures WHERE tournament_id = %s AND round_number = %s AND match_index = %s",
                (tournament_id, next_round, next_idx),
            ).fetchone()
            if not next_fx:
                conn.execute(
                    "UPDATE tournaments SET status = 'completed', champion_user_id = %s, champion_username = %s, champion_team_name = %s WHERE tournament_id = %s",
                    (winner_user_id, w_name, w_team, tournament_id),
                )
            else:
                if slot_is_blue:
                    conn.execute(
                        "UPDATE tournament_fixtures SET blue_user_id = %s, blue_username = %s, blue_team_name = %s WHERE fixture_id = %s",
                        (winner_user_id, w_name, w_team, next_fx["fixture_id"]),
                    )
                else:
                    conn.execute(
                        "UPDATE tournament_fixtures SET red_user_id = %s, red_username = %s, red_team_name = %s WHERE fixture_id = %s",
                        (winner_user_id, w_name, w_team, next_fx["fixture_id"]),
                    )
                updated_next = conn.execute(
                    "SELECT * FROM tournament_fixtures WHERE fixture_id = %s", (next_fx["fixture_id"],)
                ).fetchone()
                if updated_next and updated_next["blue_user_id"] and updated_next["red_user_id"]:
                    conn.execute(
                        "UPDATE tournament_fixtures SET status = 'ready' WHERE fixture_id = %s",
                        (next_fx["fixture_id"],),
                    )
        result = self.get_tournament(tournament_id)
        assert result is not None
        return result

    def add_notification(self, user_id: str, category: str, title: str, message: str) -> Dict[str, Any]:
        nid = f"ntf_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO notifications (notification_id, user_id, category, title, message, is_read, created_at) VALUES (%s, %s, %s, %s, %s, 0, %s)",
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
                "SELECT * FROM notifications WHERE user_id = %s OR user_id = 'ALL' ORDER BY created_at DESC LIMIT %s",
                (user_id, limit),
            ).fetchall()
        for r in rows:
            r["is_read"] = bool(r["is_read"])
        return rows
