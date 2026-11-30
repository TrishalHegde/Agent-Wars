"""Tests for participant code isolation and starter SDK correctness.

Verifies:
- Starter workspace contains ONLY participant-allowed files.
- save_workspace() filters out engine/non-participant filenames.
- GET /workspace route never returns internal engine files.
- Starter agent.py executes successfully via the agent runtime.
- Starter agent returns valid action lists under various scenarios.
- Team workspace isolation (blue and red are independent).
- Submission snapshots contain only participant files.
"""

import sys
import os

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
RUNTIME_DIR = os.path.join(ROOT_DIR, "agent-runtime")
for _d in (BACKEND_DIR, RUNTIME_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import pytest
from pathlib import Path

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAMPLE_OBS_FULL = {
    "tick": 1,
    "max_ticks": 120,
    "team_id": "blue",
    "friendly_bots": [
        {
            "id": "blue_1",
            "variant": "bot_alpha",
            "position": [3, 4],
            "hp": 100,
            "max_hp": 100,
            "energy": 100,
            "max_energy": 100,
            "alive": True,
            "slowed_ticks": 0,
            "attack_cooldown": 0,
            "astra_available": True,
            "astra_used": None,
            "astra_cooldowns": {"agneyastra": 0, "varunastra": 0},
        },
        {
            "id": "blue_2",
            "variant": "bot_beta",
            "position": [3, 9],
            "hp": 100,
            "max_hp": 100,
            "energy": 100,
            "max_energy": 100,
            "alive": True,
            "slowed_ticks": 0,
            "attack_cooldown": 0,
            "astra_available": True,
            "astra_used": None,
            "astra_cooldowns": {"agneyastra": 0, "varunastra": 0},
        },
    ],
    "visible_enemies": [
        {
            "id": "red_1",
            "variant": "bot_gamma",
            "position": [5, 4],
            "hp": 100,
            "max_hp": 100,
            "defending": False,
        }
    ],
    "active_zones": [],
    "available_astras": [
        {
            "name": "agneyastra",
            "energy_cost": 35,
            "cooldown": 4,
            "range": 4,
            "radius": 1,
            "description": "Fire burst + burn",
        },
        {
            "name": "varunastra",
            "energy_cost": 30,
            "cooldown": 3,
            "range": 4,
            "radius": 1,
            "description": "Water burst + slow",
        },
    ],
    "map": {
        "id": "open_arena",
        "width": 20,
        "height": 14,
        "obstacles": [],
    },
    "rules": {
        "base_move_range": 2,
        "slowed_move_range": 1,
        "vision_radius": 5,
        "attack_range": 3,
        "attack_damage": 20,
        "attack_energy_cost": 10,
        "attack_cooldown": 1,
        "energy_regen_per_tick": 10,
    },
}

SAMPLE_OBS_NO_ENEMIES = {**SAMPLE_OBS_FULL, "visible_enemies": []}

# ---------------------------------------------------------------------------
# 1. Starter workspace file allowlist
# ---------------------------------------------------------------------------

class TestStarterWorkspaceFiles:
    def test_starter_contains_only_allowed_files(self):
        """get_starter_files() must return the official starter files (agent.py + strategy.py + INSTRUCTIONS.md)."""
        from app.agents.starter_agent import get_starter_files
        from app.config import STARTER_FILES

        files = get_starter_files()
        file_keys = set(files.keys())
        assert file_keys == {"agent.py", "strategy.py", "INSTRUCTIONS.md"}
        assert file_keys == STARTER_FILES, (
            f"Starter files mismatch. Got: {file_keys}, expected: {STARTER_FILES}"
        )
        assert "config.py" not in files

    def test_starter_has_instructions_md_not_readme(self):
        """INSTRUCTIONS.md must be present; legacy README.md must not be."""
        from app.agents.starter_agent import get_starter_files

        files = get_starter_files()
        assert "INSTRUCTIONS.md" in files, "INSTRUCTIONS.md missing from starter files"
        assert "README.md" not in files, "README.md must not appear in starter files"

    def test_instructions_md_non_empty(self):
        """INSTRUCTIONS.md content must be non-trivial."""
        from app.agents.starter_agent import get_starter_files

        files = get_starter_files()
        content = files["INSTRUCTIONS.md"]
        assert len(content) > 500, "INSTRUCTIONS.md is suspiciously short"
        assert "TeamAgent" in content
        assert "observe" in content.lower() or "observation" in content.lower()
        assert "ATTACK" in content
        assert "MOVE" in content
        assert "USE_ASTRA" in content

    def test_starter_has_no_engine_imports(self):
        """Starter agent.py must not import from internal engine modules."""
        from app.agents.starter_agent import get_starter_files

        agent_code = get_starter_files()["agent.py"]
        forbidden_patterns = [
            "from app.",
            "import app.",
            "from engine",
            "import engine",
            "from app.engine",
            "from app.agents",
        ]
        for pattern in forbidden_patterns:
            assert pattern not in agent_code, (
                f"Starter agent.py contains forbidden import pattern: '{pattern}'"
            )

    def test_starter_strategy_has_only_tunable_constants(self):
        """agent.py must expose only participant-tunable constants, not engine internals."""
        from app.agents.starter_agent import get_starter_files

        agent_code = get_starter_files()["agent.py"]
        # These are engine-internal constants participants must NOT be able to override
        engine_internals = ["MAX_TICKS", "BOT_MAX_HP", "ENERGY_REGEN_PER_TICK", "TICK_INTERVAL",
                            "BOT_MAX_ENERGY", "BASE_MOVE_RANGE", "VISION_RADIUS"]
        for name in engine_internals:
            import re
            assert not re.search(rf"^{name}\s*=", agent_code, re.MULTILINE), (
                f"agent.py defines engine constant '{name}' — participants should not set this"
            )
        # Must have the tunable ones
        assert "ENGAGE_RANGE" in agent_code
        assert "RETREAT_HP" in agent_code

# ---------------------------------------------------------------------------
# 2. save_workspace() allowlist enforcement
# ---------------------------------------------------------------------------

class TestSaveWorkspaceAllowlist:
    def test_save_workspace_rejects_engine_files(self, tmp_path):
        """Engine source filenames must be stripped when saving a workspace."""
        from app.storage.sqlite_repo import SQLiteRepository

        repo = SQLiteRepository(db_path=tmp_path / "test.db")
        malicious_files = {
            "agent.py": "class TeamAgent:\n    def decide(self, obs): return []",
            "app/engine/game_manager.py": "EVIL CODE",
            "app/agents/baseline_ai.py": "STEAL ENGINE",
            "../../secret.py": "PATH TRAVERSAL",
        }
        saved = repo.save_workspace("team_test_isolation", malicious_files)
        assert "app/engine/game_manager.py" not in saved
        assert "app/agents/baseline_ai.py" not in saved
        assert "../../secret.py" not in saved
        assert "agent.py" in saved  # legitimate file must survive

    def test_save_workspace_allows_only_participant_files(self, tmp_path):
        """Only ALLOWED_PARTICIPANT_FILES keys survive save_workspace."""
        from app.storage.sqlite_repo import SQLiteRepository
        from app.config import ALLOWED_PARTICIPANT_FILES

        repo = SQLiteRepository(db_path=tmp_path / "test2.db")
        all_files = {
            "agent.py": "code",
            "strategy.py": "code",
            "config.py": "legacy",
            "INSTRUCTIONS.md": "docs",
            "evil.py": "bad",
            "app/main.py": "bad",
        }
        saved = repo.save_workspace("team_filter_test", all_files)
        assert set(saved.keys()).issubset(ALLOWED_PARTICIPANT_FILES)
        assert "config.py" not in saved

    def test_get_workspace_returns_only_allowed_files(self, tmp_path):
        """Even if the DB somehow contains bad keys, get_workspace filters them."""
        import json, sqlite3
        from app.storage.sqlite_repo import SQLiteRepository
        from app.config import ALLOWED_PARTICIPANT_FILES

        db_path = tmp_path / "test3.db"
        repo = SQLiteRepository(db_path=db_path)
        # Manually inject a bad row bypassing save_workspace filtering
        bad_files = {
            "agent.py": "code",
            "app/engine/combat_system.py": "INTERNAL",
        }
        now = "2024-01-01T00:00:00+00:00"
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO workspaces (team_id, files_json, updated_at) VALUES (?, ?, ?)",
                ("team_bad_inject", json.dumps(bad_files), now),
            )

        # get_workspace must still filter the response
        result = repo.get_workspace("team_bad_inject")
        for key in result:
            assert key in ALLOWED_PARTICIPANT_FILES, (
                f"get_workspace returned non-participant file key: '{key}'"
            )

# ---------------------------------------------------------------------------
# 3. Starter agent runtime execution
# ---------------------------------------------------------------------------

class TestStarterAgentExecution:
    def test_starter_agent_executes_successfully(self):
        """Starter agent.py must execute without errors in the runtime sandbox."""
        from app.agents.starter_agent import get_starter_files
        from runner import execute_agent  # noqa: E402

        files = get_starter_files()
        actions, logs, errors = execute_agent(files, SAMPLE_OBS_FULL, timeout_seconds=3.0)
        assert not errors, f"Starter agent errored: {errors}"

    def test_starter_agent_returns_list(self):
        """decide() must return a list, not None or another type."""
        from app.agents.starter_agent import get_starter_files
        from runner import execute_agent

        files = get_starter_files()
        actions, _, errors = execute_agent(files, SAMPLE_OBS_FULL, timeout_seconds=3.0)
        assert not errors, f"Errors: {errors}"
        assert isinstance(actions, list), f"Expected list, got {type(actions)}"

    def test_starter_agent_returns_valid_actions(self):
        """Each returned action must be a dict with bot_id and type."""
        from app.agents.starter_agent import get_starter_files
        from runner import execute_agent

        files = get_starter_files()
        actions, _, errors = execute_agent(files, SAMPLE_OBS_FULL, timeout_seconds=3.0)
        assert not errors, f"Errors: {errors}"
        assert len(actions) > 0, "Starter agent returned no actions"
        for action in actions:
            assert isinstance(action, dict), f"Action is not a dict: {action}"
            assert "bot_id" in action, f"Action missing bot_id: {action}"
            assert "type" in action, f"Action missing type: {action}"
            assert action["type"] in {"MOVE", "ATTACK", "USE_ASTRA", "DEFEND", "WAIT"}, (
                f"Unknown action type: {action['type']}"
            )

    def test_starter_agent_handles_no_enemies(self):
        """Starter agent must not crash when no enemies are visible."""
        from app.agents.starter_agent import get_starter_files
        from runner import execute_agent

        files = get_starter_files()
        actions, _, errors = execute_agent(files, SAMPLE_OBS_NO_ENEMIES, timeout_seconds=3.0)
        assert not errors, f"Starter agent crashed with no enemies: {errors}"
        assert isinstance(actions, list)

    def test_starter_agent_handles_dead_bots(self):
        """Starter agent must skip dead bots and not error."""
        from app.agents.starter_agent import get_starter_files
        from runner import execute_agent

        obs = {
            **SAMPLE_OBS_NO_ENEMIES,
            "friendly_bots": [
                {**SAMPLE_OBS_FULL["friendly_bots"][0], "alive": False, "hp": 0},
                {**SAMPLE_OBS_FULL["friendly_bots"][1], "alive": True},
            ],
        }
        files = get_starter_files()
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors, f"Agent errored with dead bot: {errors}"
        # Should return 1 action for the alive bot
        assert len(actions) <= 1

    def test_starter_agent_astra_available_in_obs(self):
        """Starter agent must read astra_available without KeyError."""
        from app.agents.starter_agent import get_starter_files
        from runner import execute_agent

        obs = {
            **SAMPLE_OBS_FULL,
            "friendly_bots": [
                {**SAMPLE_OBS_FULL["friendly_bots"][0], "astra_available": False, "astra_used": "agneyastra"},
                {**SAMPLE_OBS_FULL["friendly_bots"][1], "astra_available": True, "astra_used": None},
            ],
        }
        files = get_starter_files()
        actions, _, errors = execute_agent(files, obs, timeout_seconds=3.0)
        assert not errors, f"Agent errored with mixed astra state: {errors}"

# ---------------------------------------------------------------------------
# 4. Workspace isolation between teams
# ---------------------------------------------------------------------------

class TestTeamWorkspaceIsolation:
    def test_blue_and_red_workspaces_are_independent(self, tmp_path):
        """Editing one team's workspace must not affect the other's."""
        from app.storage.sqlite_repo import SQLiteRepository

        repo = SQLiteRepository(db_path=tmp_path / "iso.db")

        # Initialize both workspaces
        blue = repo.get_workspace("team_blue")
        red = repo.get_workspace("team_red")

        # Modify blue
        modified_blue = {**blue, "agent.py": "# BLUE CUSTOM CODE\nclass TeamAgent:\n    def decide(self, obs): return []"}
        repo.save_workspace("team_blue", modified_blue)

        # Reload both
        blue2 = repo.get_workspace("team_blue")
        red2 = repo.get_workspace("team_red")

        assert "BLUE CUSTOM CODE" in blue2["agent.py"], "Blue workspace not updated"
        assert "BLUE CUSTOM CODE" not in red2["agent.py"], "Red workspace was contaminated"

    def test_red_workspace_reset_does_not_affect_blue(self, tmp_path):
        """Resetting Red workspace must not change Blue workspace."""
        from app.storage.sqlite_repo import SQLiteRepository

        repo = SQLiteRepository(db_path=tmp_path / "iso2.db")

        # Give Blue a unique agent
        repo.save_workspace("team_blue", {
            "agent.py": "# UNIQUE BLUE AGENT\nclass TeamAgent:\n    def decide(self, obs): return []",
            "strategy.py": "",
            "INSTRUCTIONS.md": "",
        })

        # Reset red
        repo.reset_workspace("team_red")

        # Blue must be unchanged
        blue = repo.get_workspace("team_blue")
        assert "UNIQUE BLUE AGENT" in blue["agent.py"], "Blue was affected by Red reset"

# ---------------------------------------------------------------------------
# 5. Submission snapshot isolation
# ---------------------------------------------------------------------------

class TestSubmissionIsolation:
    def test_submission_contains_only_participant_files(self, tmp_path):
        """A submitted snapshot must not include any engine source files."""
        from app.storage.sqlite_repo import SQLiteRepository
        from app.config import ALLOWED_PARTICIPANT_FILES

        repo = SQLiteRepository(db_path=tmp_path / "sub.db")
        snapshot = {
            "agent.py": "class TeamAgent:\n    def decide(self, obs): return []",
            "strategy.py": "# helpers",
            "INSTRUCTIONS.md": "# docs",
        }
        record = repo.create_submission(
            team_id="team_blue",
            code_snapshot=snapshot,
            validation_status="valid",
            validation_report="OK",
        )
        for key in record.code_snapshot:
            assert key in ALLOWED_PARTICIPANT_FILES, (
                f"Submission snapshot contains non-participant key: '{key}'"
            )

    def test_submission_snapshot_is_immutable_copy(self, tmp_path):
        """Modifying the workspace after submission must not alter snapshot."""
        from app.storage.sqlite_repo import SQLiteRepository

        repo = SQLiteRepository(db_path=tmp_path / "sub2.db")
        original = {
            "agent.py": "# VERSION 1\nclass TeamAgent:\n    def decide(self, obs): return []",
            "strategy.py": "",
            "INSTRUCTIONS.md": "",
        }
        record = repo.create_submission(
            team_id="team_blue",
            code_snapshot=original,
            validation_status="valid",
            validation_report="OK",
        )
        # Mutate original dict (simulating a later save)
        original["agent.py"] = "# VERSION 2"
        # Snapshot must be unchanged
        assert "VERSION 1" in record.code_snapshot["agent.py"]

# ---------------------------------------------------------------------------
# 6. Validate_agent smoke test uses full observation fields
# ---------------------------------------------------------------------------

class TestValidateAgentSmokeTest:
    def test_validate_starter_agent_passes(self):
        """validate_agent() must return True for the unmodified starter agent.py."""
        from app.agents.starter_agent import get_starter_files
        from runner import validate_agent

        files = get_starter_files()
        ok, errors = validate_agent(files)
        assert ok, f"validate_agent failed: {errors}"

    def test_validate_missing_agent_py_fails(self):
        """validate_agent() must fail when agent.py is missing."""
        from runner import validate_agent

        ok, errors = validate_agent({"strategy.py": "# just helpers"})
        assert not ok
        assert any("agent.py" in e for e in errors)

    def test_validate_syntax_error_fails(self):
        """validate_agent() must reject agent.py with a syntax error."""
        from runner import validate_agent

        files = {"agent.py": "def broken(\n    # unclosed paren"}
        ok, errors = validate_agent(files)
        assert not ok
        assert len(errors) > 0

    def test_runner_only_executes_approved_python_files(self):
        """_sanitize_files() must accept safe .py files and reject path-traversal/non-.py files."""
        from runner import _sanitize_files

        sanitized = _sanitize_files({
            "agent.py": "class TeamAgent: pass",
            "strategy.py": "X = 1",
            "utils.py": "Y = 2",
            "../../backend/app/main.py": "leak",
            "bad-name.py": "x = 1",
            "INSTRUCTIONS.md": "# docs",
        })
        assert set(sanitized.keys()) == {"agent.py", "strategy.py", "utils.py"}
