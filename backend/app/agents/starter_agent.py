"""Starter TeamAgent project files for the Agent Wars participant workspace.

Starter workspace contains TWO editable files:
  - agent.py    : Official TeamAgent entry point (required). Edit this.
  - strategy.py : Optional helper module with geometry/tactics helpers. Import from agent.py.
  - INSTRUCTIONS.md : Reference documentation (read-only).

Pressing the STARTER button restores BOTH agent.py AND strategy.py to clean starter code.
"""

from typing import Dict

# ---------------------------------------------------------------------------
# agent.py — self-contained participant entry point (no strategy.py dependency)
# ---------------------------------------------------------------------------

STARTER_AGENT_PY = '''"""Agent Wars — TeamAgent entry point.

Your TeamAgent controls BOTH friendly bots simultaneously each tick.

Customize the logic in this file. You may optionally create additional .py files
(e.g. strategy.py) and import them here — but this file alone is sufficient.

Allowed imports: math, random, collections, itertools, heapq, functools, and
any .py file you add to your workspace. Do NOT import internal engine modules.
"""

# ============================================================
# STRATEGY PARAMETERS — tune these to change bot behavior
# ============================================================

ENGAGE_RANGE        = 3     # Attack when enemy is within this many tiles
RETREAT_HP          = 25    # Defend when bot HP is at or below this
PREFER_FOCUS_FIRE   = True  # True = target lowest-HP enemy; False = nearest
ASTRA_CLUSTER_MIN   = 2     # Min nearby enemies to trigger area Astra
ASTRA_KILL_HP       = 25    # Use Astra as a finisher below this enemy HP


# ============================================================
# GEOMETRY HELPERS
# ============================================================

def chebyshev(a, b):
    """Chebyshev (8-directional) grid distance."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _obstacles(map_info):
    """Return set of impassable tiles from observation[\'map\']."""
    blocked = set()
    for obs in map_info.get("obstacles", []):
        if obs.get("blocks_movement", True):
            for dx in range(obs.get("width", 1)):
                for dy in range(obs.get("height", 1)):
                    blocked.add((obs["x"] + dx, obs["y"] + dy))
    return blocked


def _can_step(start, cand, max_step, width, height, impassable):
    """True if moving from start to cand is a valid engine-compatible move."""
    if cand == start:
        return False
    cx, cy = cand
    if not (0 <= cx < width and 0 <= cy < height):
        return False
    if cand in impassable:
        return False
    dx, dy = cx - start[0], cy - start[1]
    dist = max(abs(dx), abs(dy))
    if dist > max_step:
        return False
    if dist == 2:
        # Collinear 2-tile moves: intermediate tile must be clear
        if dx == 0 or dy == 0 or abs(dx) == abs(dy):
            mid = (start[0] + dx // 2, start[1] + dy // 2)
            if mid in impassable:
                return False
        else:
            # Non-collinear: need a clear 1-step bridge tile
            bridge = any(
                (start[0] + sx, start[1] + sy) not in impassable
                and max(abs(cx - (start[0] + sx)), abs(cy - (start[1] + sy))) <= 1
                for sx in (-1, 0, 1)
                for sy in (-1, 0, 1)
                if not (sx == 0 and sy == 0)
            )
            if not bridge:
                return False
    return True


def _move_toward(start, goal, max_step, map_info, occupied):
    """Return the best valid tile moving toward goal, or None if stuck."""
    if start == goal or max_step <= 0:
        return None
    w = map_info.get("width", 20)
    h = map_info.get("height", 14)
    impassable = _obstacles(map_info) | occupied

    best = None
    cur_dist = chebyshev(start, goal)
    for dx in range(-max_step, max_step + 1):
        for dy in range(-max_step, max_step + 1):
            cand = (start[0] + dx, start[1] + dy)
            if not _can_step(start, cand, max_step, w, h, impassable):
                continue
            d = chebyshev(cand, goal)
            if d < cur_dist:
                key = (d, abs(dx) + abs(dy))
                if best is None or key < best[0]:
                    best = (key, cand)

    if best:
        return best[1]

    # Sidestep: try any adjacent clear tile to get unstuck
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            cand = (start[0] + dx, start[1] + dy)
            if _can_step(start, cand, min(1, max_step), w, h, impassable):
                return cand
    return None


# ============================================================
# DECISION LOGIC
# ============================================================

def _select_target(pos, enemies):
    if not enemies:
        return None
    if PREFER_FOCUS_FIRE:
        return min(enemies, key=lambda e: (e["hp"], chebyshev(pos, tuple(e["position"]))))
    return min(enemies, key=lambda e: chebyshev(pos, tuple(e["position"])))


def _want_astra(bot, enemies, equipped=None):
    """Should this bot use its one-time Astra right now?"""
    if not bot.get("astra_available", False):
        return False
    min_energy = equipped.get("energy_cost", 30) if equipped else 30
    astra_range = equipped.get("range", 4) if equipped else 4
    target_type = equipped.get("target_type", "tile") if equipped else "tile"
    if bot.get("energy", 0) < min_energy or not enemies:
        return False
    pos = tuple(bot["position"])
    if target_type == "self":
        # Self-cast Astras (Mohanastra, Brahmadanda) trigger when enemies are nearby
        return any(chebyshev(pos, tuple(e["position"])) <= 4 for e in enemies)
    in_range = [e for e in enemies if chebyshev(pos, tuple(e["position"])) <= astra_range]
    if not in_range:
        return False
    target = min(in_range, key=lambda e: e["hp"])
    tpos = tuple(target["position"])
    nearby = sum(1 for e in enemies if chebyshev(tpos, tuple(e["position"])) <= 1)
    return nearby >= ASTRA_CLUSTER_MIN or target["hp"] <= ASTRA_KILL_HP


def _decide(bot, idx, enemies, map_info, occupied, equipped=None):
    """Choose one action for a single bot."""
    bot_id = bot["id"]
    pos    = tuple(bot["position"])
    step   = 1 if bot["slowed_ticks"] > 0 else 2

    if enemies:
        target = _select_target(pos, enemies)
        if target:
            tpos = tuple(target["position"])
            dist = chebyshev(pos, tpos)

            # 1. Normal attack — primary combat (use whenever ready and in range)
            if dist <= ENGAGE_RANGE and bot["attack_cooldown"] == 0 and bot["energy"] >= 10:
                return {"bot_id": bot_id, "type": "ATTACK", "target_id": target["id"]}

            # 2. One-time Astra — automatically uses the team's equipped Astra
            if _want_astra(bot, enemies, equipped):
                astra_id = equipped.get("id", "agneyastra") if equipped else "agneyastra"
                astra_range = equipped.get("range", 4) if equipped else 4
                target_type = equipped.get("target_type", "tile") if equipped else "tile"
                if target_type == "self":
                    return {"bot_id": bot_id, "type": "USE_ASTRA",
                            "astra": astra_id, "target": list(pos)}
                in_range = [e for e in enemies if chebyshev(pos, tuple(e["position"])) <= astra_range]
                pick = min(in_range, key=lambda e: e["hp"], default=None)
                if pick:
                    return {"bot_id": bot_id, "type": "USE_ASTRA",
                            "astra": astra_id, "target": list(pick["position"])}

            # 3. Defend when critically wounded
            if bot["hp"] <= RETREAT_HP:
                return {"bot_id": bot_id, "type": "DEFEND"}

            # 4. Advance toward target
            dest = _move_toward(pos, tpos, step, map_info, occupied)
            if dest:
                return {"bot_id": bot_id, "type": "MOVE", "target": list(dest)}

    # 5. No visible enemies: patrol staggered center lanes
    w, h = map_info.get("width", 20), map_info.get("height", 14)
    offset = -2 if idx == 0 else 2
    patrol = (w // 2, max(1, min(h - 2, h // 2 + offset)))
    dest = _move_toward(pos, patrol, step, map_info, occupied)
    if dest:
        return {"bot_id": bot_id, "type": "MOVE", "target": list(dest)}
    return {"bot_id": bot_id, "type": "WAIT"}


# ============================================================
# TEAM AGENT ENTRY POINT
# ============================================================

class TeamAgent:
    """Official entry point. The match runner calls decide() every tick."""

    def decide(self, observation: dict) -> list:
        """Return one action dict per alive friendly bot.

        Args:
            observation: Filtered game state. See INSTRUCTIONS.md for schema.

        Returns:
            list[dict]: Actions for alive bots. Omitted bots automatically WAIT.
        """
        actions    = []
        enemies    = observation.get("visible_enemies", [])
        map_info   = observation.get("map", {})
        equipped   = observation.get("equipped_astra")
        alive_bots = [b for b in observation.get("friendly_bots", []) if b["alive"]]

        friendly_pos      = {tuple(b["position"]) for b in alive_bots}
        enemy_pos         = {tuple(e["position"]) for e in enemies}
        claimed           = set()

        for idx, bot in enumerate(alive_bots):
            pos      = tuple(bot["position"])
            occupied = (friendly_pos - {pos}) | enemy_pos | claimed
            action   = _decide(bot, idx, enemies, map_info, occupied, equipped)
            if action.get("type") == "MOVE" and action.get("target"):
                claimed.add(tuple(action["target"]))
            actions.append(action)

        return actions
'''


# ---------------------------------------------------------------------------
# INSTRUCTIONS.md — comprehensive participant documentation
# ---------------------------------------------------------------------------

INSTRUCTIONS_MD = '''# Agent Wars — Participant Instructions

## 1. Game Overview

Agent Wars is a turn-based tactical grid competition. Each team writes a single
`TeamAgent` that controls **two bots** simultaneously on a 2D tile arena.

- **Objective**: Eliminate both enemy bots, or finish tick `120` with higher
  combined team HP than your opponent.
- **Tick Execution**: Every tick (`1` to `120`), the engine sends your `TeamAgent`
  a filtered `observation` and collects one action per alive friendly bot.
- **Authoritative Engine**: All movement, line-of-sight, combat damage, energy,
  cooldowns, and one-time Astra limits are enforced by the backend engine.

---

## 2. Workspace Files

Your workspace contains:

| File | Purpose |
|------|---------|
| `agent.py` | Official `TeamAgent` entry point — edit this to program your strategy. |
| `INSTRUCTIONS.md` | Competition rules and API documentation (read-only reference). |

You may also create additional `.py` files (e.g. `strategy.py`, `utils.py`) and
import them from `agent.py`. Only `agent.py` is required.

---

## 3. Programming Interface

### Entry Point (`agent.py`)

```python
class TeamAgent:
    def decide(self, observation: dict) -> list:
        ...
```

- **Input**: `observation` (`dict`) — current visible state for your team.
- **Return**: `list[dict]` — one action dict per alive friendly bot. Alive bots
  omitted from the returned list automatically `WAIT`.
- **Allowed Imports**: `math`, `random`, `collections`, `itertools`, `heapq`,
  `functools`, and any `.py` file you add to your workspace.
- **Blocked Imports & Builtins**: `os`, `sys`, `subprocess`, `socket`,
  `pathlib`, `shutil`, `urllib`, `http`, `ctypes`, `multiprocessing`,
  `threading`, `pickle`, `tempfile`, `glob`, `pty`, `fcntl`, `signal`,
  `importlib`, `builtins`, `inspect`, `gc` and unsafe builtins (`open`,
  `exec`, `eval`, `compile`, `__import__`, `input`, `breakpoint`) are blocked.
- **Timeout**: `0.75` seconds per tick.

---

## 4. Observation Schema

Every field below matches the exact dictionary passed to `TeamAgent.decide(observation)`:

```python
{
    "tick": int,          # Current tick (1..120)
    "max_ticks": int,     # Maximum ticks in the match (120)
    "team_id": str,       # "blue" or "red"
    "friendly_bots": [
        {
            "id": str,                # e.g. "blue_1", "blue_2"
            "variant": str,           # Bot visual variant
            "position": [int, int],   # [x, y] grid tile
            "hp": int,                # Current HP (0..100)
            "max_hp": int,            # 100
            "energy": int,            # Current energy (0..100)
            "max_energy": int,        # 100
            "alive": bool,            # False if eliminated
            "slowed_ticks": int,      # Remaining slow duration (0 = normal)
            "attack_cooldown": int,   # Ticks until next ATTACK (0 = ready)
            "astra_available": bool,  # True if one-time Astra is unused
            "astra_used": str | None, # Name of Astra used, or None
            "astra_cooldowns": {      # Remaining cooldown ticks per Astra
                "agneyastra": int,
                "varunastra": int,
            },
        }
    ],
    "visible_enemies": [
        {
            "id": str,              # e.g. "red_1", "red_2"
            "variant": str,         # Bot visual variant
            "position": [int, int], # [x, y] grid tile
            "hp": int,              # Current HP
            "max_hp": int,          # 100
            "defending": bool,      # True if target is defending
        }
    ],
    "active_zones": [
        {
            "kind": str,            # "fire" or "water"
            "tiles": [[int, int]],  # Affected grid coordinates
            "remaining_ticks": int, # Ticks before zone expires
        }
    ],
    "available_astras": [
        {
            "name": str,            # "agneyastra" or "varunastra"
            "energy_cost": int,
            "cooldown": int,
            "range": int,
            "radius": int,
            "description": str,
        }
    ],
    "map": {
        "id": str,
        "width": int,
        "height": int,
        "obstacles": [
            {
                "id": str,
                "type": str,
                "x": int,
                "y": int,
                "width": int,
                "height": int,
                "blocks_movement": bool,
                "blocks_vision": bool,
            }
        ],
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
```

> **Visibility**: `visible_enemies` includes only living enemy bots within
> `vision_radius` (`5` tiles) that have unobstructed line of sight from at least
> one living friendly bot.

---

## 5. Action Documentation

Return a list of action dicts using one of the five supported types:

| Action | Format | Rules & Restrictions |
|--------|--------|----------------------|
| `MOVE` | `{"bot_id": "blue_1", "type": "MOVE", "target": [x, y]}` | Moves up to `2` tiles (`1` if `slowed_ticks > 0`). Must stay in bounds, avoid obstacles, avoid occupied/claimed tiles, and not jump across blocked intermediate tiles. |
| `ATTACK` | `{"bot_id": "blue_1", "type": "ATTACK", "target_id": "red_1"}` | Range `3` tiles, costs `10` energy, `1`-tick cooldown, requires line of sight, deals `20` damage (`10` if target is defending). |
| `USE_ASTRA` | `{"bot_id": "blue_1", "type": "USE_ASTRA", "astra": "agneyastra" or "varunastra", "target": [x, y]}` | **One use per bot per match.** Range `4` tiles, `3x3` area (`radius=1`). Once used, `astra_available` stays `False` permanently. |
| `DEFEND` | `{"bot_id": "blue_1", "type": "DEFEND"}` | Halves incoming attack and burn damage for the current tick. Costs `0` energy. |
| `WAIT` | `{"bot_id": "blue_1", "type": "WAIT"}` | Bot holds position. Energy regenerates `+10` per tick (up to `100`). |

---

## 6. Movement Rules

- Coordinates are discrete `[x, y]` grid tiles (`0 <= x < width`, `0 <= y < height`).
- Distance is measured using **Chebyshev distance**: `max(|x1 - x2|, |y1 - y2|)`.
- Bots can move up to **2 tiles** per tick normally, or **1 tile** while slowed.
- Obstacles (`blocks_movement == True`) and tiles occupied by other living bots
  cannot be entered or crossed.
- Two friendly bots cannot claim the same destination tile in the same tick.
- Invalid `MOVE` actions are rejected by the backend and converted to `WAIT`.

---

## 7. Combat & Astras

- **Normal Attacks**: Primary damage source (`20` DMG, range `3`, `10` energy,
  `1`-tick cooldown, line-of-sight required). Target `DEFEND` halves damage to `10`.
- **Agneyastra** (`35` energy, range `4`, `3x3` area): Deals `25` burst damage
  and creates a `3`-tick fire zone dealing `8` burn damage per tick to enemies.
- **Varunastra** (`30` energy, range `4`, `3x3` area): Deals `15` burst damage,
  slows enemies for `2` ticks (`slowed_move_range = 1`), and extinguishes fire zones.
- **One-Time Limit**: Each bot can cast an Astra **only once per match**.

---

## 8. Strategy Tips

```python
# Focus-fire the lowest-HP visible enemy
target = min(enemies, key=lambda e: e["hp"])

# Attack whenever ready and in range (prioritize normal combat)
if dist <= 3 and bot["attack_cooldown"] == 0 and bot["energy"] >= 10:
    return {"bot_id": bot["id"], "type": "ATTACK", "target_id": target["id"]}

# Save the one-time Astra for clusters or finishers
nearby = sum(1 for e in enemies if max(abs(e["position"][0]-tx), abs(e["position"][1]-ty)) <= 1)
if bot.get("astra_available") and nearby >= 2 and bot["energy"] >= 35:
    return {"bot_id": bot["id"], "type": "USE_ASTRA",
            "astra": "agneyastra", "target": target["position"]}
```

---

## 9. Testing and Submission

1. Edit `agent.py` in Agent Studio (`Ctrl+S` saves).
2. Click **Validate** to run syntax, interface, and smoke-test checks.
3. Choose a map and opponent (`Sentinel AI`, `Vanguard AI`, or `Red Custom Agent`)
   and click **Run Test** to watch the live match and inspect the Console/Combat Feed.
4. Click **Submit** to create an immutable versioned snapshot of your workspace.
5. Any invalid action returned during a match is logged in the Combat Feed and
   replaced with `WAIT` by the engine.
'''



# ---------------------------------------------------------------------------
# strategy.py — optional helper module with geometry and tactics utilities
# ---------------------------------------------------------------------------

STARTER_STRATEGY_PY = '''"""Agent Wars — Optional Strategy Helper Module.

You can put shared utilities, constants, and helpers here and import them in agent.py.
This file is NOT required. You can delete it and write everything in agent.py instead.

Example import in agent.py:
    from strategy import chebyshev, move_toward, select_target, want_astra
"""

# ============================================================
# STRATEGY PARAMETERS — tune these to change bot behavior
# ============================================================

ENGAGE_RANGE        = 3     # Attack when enemy is within this many tiles
RETREAT_HP          = 25    # Defend when bot HP is at or below this
PREFER_FOCUS_FIRE   = True  # True = target lowest-HP enemy; False = nearest
ASTRA_CLUSTER_MIN   = 2     # Min nearby enemies to trigger area Astra
ASTRA_KILL_HP       = 25    # Use Astra as a finisher below this enemy HP


# ============================================================
# GEOMETRY HELPERS
# ============================================================

def chebyshev(a, b):
    """Chebyshev (8-directional) grid distance."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def obstacles(map_info):
    """Return set of impassable tiles from observation[\'map\']."""
    blocked = set()
    for obs in map_info.get("obstacles", []):
        if obs.get("blocks_movement", True):
            for dx in range(obs.get("width", 1)):
                for dy in range(obs.get("height", 1)):
                    blocked.add((obs["x"] + dx, obs["y"] + dy))
    return blocked


def can_step(start, cand, max_step, width, height, impassable):
    """True if moving from start to cand is a valid engine-compatible move."""
    if cand == start:
        return False
    cx, cy = cand
    if not (0 <= cx < width and 0 <= cy < height):
        return False
    if cand in impassable:
        return False
    dx, dy = cx - start[0], cy - start[1]
    dist = max(abs(dx), abs(dy))
    if dist > max_step:
        return False
    if dist == 2:
        if dx == 0 or dy == 0 or abs(dx) == abs(dy):
            mid = (start[0] + dx // 2, start[1] + dy // 2)
            if mid in impassable:
                return False
        else:
            bridge = any(
                (start[0] + sx, start[1] + sy) not in impassable
                and max(abs(cx - (start[0] + sx)), abs(cy - (start[1] + sy))) <= 1
                for sx in (-1, 0, 1)
                for sy in (-1, 0, 1)
                if not (sx == 0 and sy == 0)
            )
            if not bridge:
                return False
    return True


def move_toward(start, goal, max_step, map_info, occupied):
    """Return the best valid tile moving toward goal, or None if stuck."""
    if start == goal or max_step <= 0:
        return None
    w = map_info.get("width", 20)
    h = map_info.get("height", 14)
    impassable = obstacles(map_info) | occupied

    best = None
    cur_dist = chebyshev(start, goal)
    for dx in range(-max_step, max_step + 1):
        for dy in range(-max_step, max_step + 1):
            cand = (start[0] + dx, start[1] + dy)
            if not can_step(start, cand, max_step, w, h, impassable):
                continue
            d = chebyshev(cand, goal)
            if d < cur_dist:
                key = (d, abs(dx) + abs(dy))
                if best is None or key < best[0]:
                    best = (key, cand)

    if best:
        return best[1]

    # Sidestep: try any adjacent clear tile to get unstuck
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            cand = (start[0] + dx, start[1] + dy)
            if can_step(start, cand, min(1, max_step), w, h, impassable):
                return cand
    return None


# ============================================================
# TACTICS HELPERS
# ============================================================

def select_target(pos, enemies):
    """Pick the best enemy to attack or aim at."""
    if not enemies:
        return None
    if PREFER_FOCUS_FIRE:
        return min(enemies, key=lambda e: (e["hp"], chebyshev(pos, tuple(e["position"]))))
    return min(enemies, key=lambda e: chebyshev(pos, tuple(e["position"])))


def want_astra(bot, enemies, equipped=None):
    """Should this bot use its one-time Astra right now?"""
    if not bot.get("astra_available", False):
        return False
    min_energy = equipped.get("energy_cost", 30) if equipped else 30
    astra_range = equipped.get("range", 4) if equipped else 4
    target_type = equipped.get("target_type", "tile") if equipped else "tile"
    if bot.get("energy", 0) < min_energy or not enemies:
        return False
    pos = tuple(bot["position"])
    if target_type == "self":
        return any(chebyshev(pos, tuple(e["position"])) <= 4 for e in enemies)
    in_range = [e for e in enemies if chebyshev(pos, tuple(e["position"])) <= astra_range]
    if not in_range:
        return False
    target = min(in_range, key=lambda e: e["hp"])
    tpos = tuple(target["position"])
    nearby = sum(1 for e in enemies if chebyshev(tpos, tuple(e["position"])) <= 1)
    return nearby >= ASTRA_CLUSTER_MIN or target["hp"] <= ASTRA_KILL_HP
'''


def get_starter_files() -> Dict[str, str]:
    """Return the official starter participant workspace (agent.py + strategy.py + INSTRUCTIONS.md).

    Pressing the STARTER button restores all three files to their clean starter templates.
    Participants can edit both agent.py and strategy.py freely.
    """
    return {
        "agent.py": STARTER_AGENT_PY,
        "strategy.py": STARTER_STRATEGY_PY,
        "INSTRUCTIONS.md": INSTRUCTIONS_MD,
    }
