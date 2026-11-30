"""Tests for isolated agent-runtime execution, timeouts, and security restrictions."""

import sys
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parent.parent / "agent-runtime"
if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))

from runner import execute_agent, validate_agent


SAMPLE_OBS = {
    "tick": 1,
    "max_ticks": 120,
    "team_id": "blue",
    "friendly_bots": [
        {
            "id": "blue_1",
            "variant": "bot_alpha",
            "position": [2, 4],
            "hp": 100,
            "max_hp": 100,
            "energy": 100,
            "max_energy": 100,
            "alive": True,
            "slowed_ticks": 0,
            "attack_cooldown": 0,
            "astra_cooldowns": {"agneyastra": 0, "varunastra": 0},
        }
    ],
    "visible_enemies": [],
    "active_zones": [],
    "available_astras": [],
    "map": {"id": "open_arena", "width": 20, "height": 14, "obstacles": []},
    "rules": {},
}


def test_runtime_executes_valid_agent_and_captures_logs():
    files = {
        "agent.py": (
            "class TeamAgent:\n"
            "    def decide(self, obs):\n"
            "        print('hello from bot')\n"
            "        return [{'bot_id': 'blue_1', 'type': 'WAIT'}]\n"
        )
    }
    actions, logs, errors = execute_agent(files, SAMPLE_OBS)
    assert errors == []
    assert logs == ["hello from bot"]
    assert actions == [{"bot_id": "blue_1", "type": "WAIT"}]


def test_runtime_enforces_timeout():
    files = {
        "agent.py": (
            "def decide(obs):\n"
            "    while True:\n"
            "        pass\n"
        )
    }
    actions, _, errors = execute_agent(files, SAMPLE_OBS, timeout_seconds=0.35)
    assert actions == []
    assert any("timed out" in e.lower() for e in errors)


def test_runtime_blocks_os_and_network_imports():
    files = {
        "agent.py": (
            "import os\n"
            "def decide(obs):\n"
            "    return []\n"
        )
    }
    _, _, errors = execute_agent(files, SAMPLE_OBS)
    assert any("blocked" in e.lower() for e in errors)


def test_validate_agent_catches_syntax_errors():
    valid, errors = validate_agent({"agent.py": "def decide(obs)\n  return []"})
    assert valid is False
    assert any("SyntaxError" in e for e in errors)

