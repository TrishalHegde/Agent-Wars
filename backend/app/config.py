"""Backend configuration for Agent Wars."""

from pathlib import Path
import os

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MAPS_DIR = Path(os.getenv("AGENT_WARS_MAPS_DIR", ROOT_DIR / "maps"))
ASSETS_DIR = Path(os.getenv("AGENT_WARS_ASSETS_DIR", ROOT_DIR / "assets"))
DB_PATH = Path(os.getenv("AGENT_WARS_DB_PATH", ROOT_DIR / "backend" / "agent_wars.db"))
RUNTIME_URL = os.getenv("AGENT_WARS_RUNTIME_URL", "http://127.0.0.1:8001")

# Default game rules (authoritative, cannot be overridden by participant code)
MAX_TICKS = 120
TICK_INTERVAL_SECONDS = 0.8  # 1x = 800ms, 2x = 400ms, 4x = 200ms
BOT_MAX_HP = 100
BOT_MAX_ENERGY = 100
ENERGY_REGEN_PER_TICK = 10
BASE_MOVE_RANGE = 2
SLOWED_MOVE_RANGE = 1
VISION_RADIUS = 5
ATTACK_RANGE = 3
ATTACK_DAMAGE = 20
ATTACK_ENERGY_COST = 10
ATTACK_COOLDOWN = 1
DEFEND_DAMAGE_MULTIPLIER = 0.5
AGENT_TIMEOUT_SECONDS = 0.75

# Participant workspace isolation — only these filenames are allowed in workspaces.
# The backend enforces this allowlist when saving and returning workspace files.
# Internal engine files must NEVER appear in a participant workspace.
# Participants MUST have agent.py + INSTRUCTIONS.md. strategy.py is optional
# (participants may create it themselves), but no other .py filenames are accepted
# in the managed workspace. The runtime sandbox can still import any .py file the
# participant creates via the editor.
ALLOWED_PARTICIPANT_FILES: frozenset = frozenset({
    "agent.py",
    "strategy.py",    # optional — participants may add; not part of the default starter
    "INSTRUCTIONS.md",
})

# Files returned/reset by the official starter (Phase 1: agent.py + INSTRUCTIONS.md only)
STARTER_FILES: frozenset = frozenset({"agent.py", "strategy.py", "INSTRUCTIONS.md"})


