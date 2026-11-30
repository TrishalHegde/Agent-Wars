"""Built-in baseline opponent AIs with normal-combat priority and configurable AstraPolicy."""

from collections import deque
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

from app.schemas.api import OpponentInfo


@dataclass
class AstraPolicy:
    """Configurable policy governing when an AI considers spending its one-time Astra."""

    enabled: bool = True
    min_enemies_in_area: int = 2
    kill_shot_hp_threshold: int = 25
    extinguish_fire_on_self: bool = True


def _chebyshev(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _blocked_tiles(obs: Dict[str, Any]) -> Set[Tuple[int, int]]:
    blocked: Set[Tuple[int, int]] = set()
    for o in obs["map"]["obstacles"]:
        if o.get("blocks_movement", True):
            for dx in range(o.get("width", 1)):
                for dy in range(o.get("height", 1)):
                    blocked.add((o["x"] + dx, o["y"] + dy))
    return blocked


def _fire_tiles(obs: Dict[str, Any]) -> Set[Tuple[int, int]]:
    tiles: Set[Tuple[int, int]] = set()
    for z in obs.get("active_zones", []):
        if z.get("kind") == "fire":
            for t in z.get("tiles", []):
                tiles.add((t[0], t[1]))
    return tiles


def _has_los(a: Tuple[int, int], b: Tuple[int, int], obs: Dict[str, Any]) -> bool:
    vision_blocked: Set[Tuple[int, int]] = set()
    for o in obs["map"]["obstacles"]:
        if o.get("blocks_vision", True):
            for dx in range(o.get("width", 1)):
                for dy in range(o.get("height", 1)):
                    vision_blocked.add((o["x"] + dx, o["y"] + dy))
    x0, y0 = a
    x1, y1 = b
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    cx, cy = x0, y0
    while (cx, cy) != (x1, y1):
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            cx += sx
        if e2 < dx:
            err += dx
            cy += sy
        if (cx, cy) == (x1, y1):
            break
        if (cx, cy) in vision_blocked:
            return False
    return True


def _bfs_next_step(
    start: Tuple[int, int],
    goal: Tuple[int, int],
    max_step: int,
    width: int,
    height: int,
    blocked: Set[Tuple[int, int]],
    occupied: Set[Tuple[int, int]],
    avoid: Set[Tuple[int, int]],
) -> Optional[Tuple[int, int]]:
    """Find a valid move within max_step tiles that makes progress toward goal."""
    if start == goal:
        return None
    queue = deque([(start, [start])])
    visited = {start}
    best_path: Optional[List[Tuple[int, int]]] = None

    while queue:
        curr, path = queue.popleft()
        if curr == goal:
            best_path = path
            break
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = curr[0] + dx, curr[1] + dy
                nxt = (nx, ny)
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if nxt in blocked or nxt in visited:
                    continue
                if nxt != goal and nxt in occupied:
                    continue
                visited.add(nxt)
                queue.append((nxt, path + [nxt]))

    if best_path and len(best_path) > 1:
        idx = min(max_step, len(best_path) - 1)
        while idx >= 1:
            cand = best_path[idx]
            if cand not in occupied and cand not in avoid:
                return cand
            idx -= 1
        cand = best_path[1]
        if cand not in occupied:
            return cand

    best_cand: Optional[Tuple[int, int]] = None
    best_dist = _chebyshev(start, goal)
    for dx in range(-max_step, max_step + 1):
        for dy in range(-max_step, max_step + 1):
            nx, ny = start[0] + dx, start[1] + dy
            cand = (nx, ny)
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if cand in blocked or cand in occupied:
                continue
            d = _chebyshev(cand, goal)
            if d < best_dist:
                best_dist = d
                best_cand = cand
    return best_cand


def evaluate_astra_opportunity(
    bot: Dict[str, Any],
    enemies: List[Dict[str, Any]],
    fire: Set[Tuple[int, int]],
    policy: AstraPolicy,
    equipped: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Decide if spending the bot's one-time Astra provides a high-value tactical advantage."""
    if not policy.enabled or not bot.get("astra_available", False):
        return None

    pos = tuple(bot["position"])
    cds = bot.get("astra_cooldowns", {})

    if equipped is not None:
        astra_id = equipped.get("id") or equipped.get("name", "agneyastra")
        cost = equipped.get("energy_cost", 35)
        astra_range = equipped.get("range", 4)
        target_type = equipped.get("target_type", "tile")
        if cds.get(astra_id, 0) > 0 or bot["energy"] < cost:
            return None
        if target_type == "self":
            if enemies and any(_chebyshev(pos, tuple(e["position"])) <= 4 for e in enemies):
                return {"bot_id": bot["id"], "type": "USE_ASTRA", "astra": astra_id, "target": list(pos)}
            return None
        if astra_id == "varunastra" and policy.extinguish_fire_on_self and pos in fire and bot["hp"] <= 70:
            return {"bot_id": bot["id"], "type": "USE_ASTRA", "astra": astra_id, "target": list(pos)}
        if not enemies:
            return None
        for enemy in enemies:
            epos = tuple(enemy["position"])
            if _chebyshev(pos, epos) > astra_range:
                continue
            clustered = sum(1 for other in enemies if _chebyshev(epos, tuple(other["position"])) <= 1)
            if clustered >= policy.min_enemies_in_area or enemy["hp"] <= policy.kill_shot_hp_threshold:
                return {"bot_id": bot["id"], "type": "USE_ASTRA", "astra": astra_id, "target": list(epos)}
        return None

    # 1. Tactical Varunastra to extinguish fire on self when hurt
    if (
        policy.extinguish_fire_on_self
        and pos in fire
        and bot["hp"] <= 70
        and cds.get("varunastra", 0) == 0
        and bot["energy"] >= 30
    ):
        return {
            "bot_id": bot["id"],
            "type": "USE_ASTRA",
            "astra": "varunastra",
            "target": list(pos),
        }

    if not enemies:
        return None

    # 2. Multi-target Agneyastra when >= min_enemies_in_area enemies cluster in 3x3 AOE
    if cds.get("agneyastra", 0) == 0 and bot["energy"] >= 35:
        for enemy in enemies:
            epos = tuple(enemy["position"])
            if _chebyshev(pos, epos) > 4:
                continue
            clustered = sum(
                1 for other in enemies if _chebyshev(epos, tuple(other["position"])) <= 1
            )
            if clustered >= policy.min_enemies_in_area:
                return {
                    "bot_id": bot["id"],
                    "type": "USE_ASTRA",
                    "astra": "agneyastra",
                    "target": list(epos),
                }

        # 3. Kill-shot Agneyastra when enemy is low HP and out of normal attack or attack is on CD
        normal_attack_ready = bot["attack_cooldown"] == 0 and bot["energy"] >= 10
        for enemy in enemies:
            epos = tuple(enemy["position"])
            dist = _chebyshev(pos, epos)
            if dist <= 4 and enemy["hp"] <= policy.kill_shot_hp_threshold:
                if not normal_attack_ready or dist == 4:
                    return {
                        "bot_id": bot["id"],
                        "type": "USE_ASTRA",
                        "astra": "agneyastra",
                        "target": list(epos),
                    }

    return None


class BaselineTacticalAI:
    """Coordinated tactical baseline opponent with normal-attack priority."""

    def __init__(self, astra_policy: Optional[AstraPolicy] = None) -> None:
        self.astra_policy = astra_policy or AstraPolicy()

    def decide(self, obs: Dict[str, Any]) -> List[Dict[str, Any]]:
        actions: List[Dict[str, Any]] = []
        width = obs["map"]["width"]
        height = obs["map"]["height"]
        blocked = _blocked_tiles(obs)
        fire = _fire_tiles(obs)
        enemies = obs.get("visible_enemies", [])
        friendlies = [b for b in obs["friendly_bots"] if b["alive"]]

        occupied: Set[Tuple[int, int]] = {
            tuple(b["position"]) for b in friendlies
        } | {tuple(e["position"]) for e in enemies}

        center = (width // 2, height // 2)

        for idx, bot in enumerate(friendlies):
            pos = tuple(bot["position"])
            max_step = 1 if bot["slowed_ticks"] > 0 else 2

            # 1. Strategic one-time Astra check (only if policy conditions are met)
            astra_action = evaluate_astra_opportunity(
                bot, enemies, fire, self.astra_policy, equipped=obs.get("equipped_astra")
            )
            if astra_action is not None:
                actions.append(astra_action)
                continue

            # 2. Primary Combat Mechanic: Normal ATTACK when any visible enemy is in range + LOS
            attackable = [
                e
                for e in enemies
                if _chebyshev(pos, tuple(e["position"])) <= 3
                and _has_los(pos, tuple(e["position"]), obs)
            ]
            if attackable and bot["attack_cooldown"] == 0 and bot["energy"] >= 10:
                target = min(attackable, key=lambda e: (e["hp"], _chebyshev(pos, tuple(e["position"]))))
                actions.append(
                    {
                        "bot_id": bot["id"],
                        "type": "ATTACK",
                        "target_id": target["id"],
                    }
                )
                continue

            # 3. Defend if low HP and attack is on cooldown
            if enemies and bot["hp"] <= 35 and bot["attack_cooldown"] > 0:
                actions.append({"bot_id": bot["id"], "type": "DEFEND"})
                continue

            # 4. Movement & Coordination
            if enemies:
                sorted_enemies = sorted(
                    enemies, key=lambda e: (e["hp"], _chebyshev(pos, tuple(e["position"])))
                )
                chosen = (
                    sorted_enemies[1]
                    if idx == 1 and len(sorted_enemies) > 1
                    else sorted_enemies[0]
                )
                epos = tuple(chosen["position"])
                occupied.discard(pos)
                nxt = _bfs_next_step(pos, epos, max_step, width, height, blocked, occupied, fire)
                if nxt:
                    occupied.add(nxt)
                    actions.append({"bot_id": bot["id"], "type": "MOVE", "target": list(nxt)})
                else:
                    occupied.add(pos)
                    actions.append({"bot_id": bot["id"], "type": "DEFEND"})
            else:
                patrol_goal = (
                    center[0],
                    max(1, min(height - 2, center[1] + (-2 if idx == 0 else 2))),
                )
                if _chebyshev(pos, patrol_goal) <= 1:
                    actions.append({"bot_id": bot["id"], "type": "WAIT"})
                    continue
                occupied.discard(pos)
                nxt = _bfs_next_step(
                    pos, patrol_goal, max_step, width, height, blocked, occupied, fire
                )
                if nxt:
                    occupied.add(nxt)
                    actions.append({"bot_id": bot["id"], "type": "MOVE", "target": list(nxt)})
                else:
                    occupied.add(pos)
                    actions.append({"bot_id": bot["id"], "type": "WAIT"})

        return actions


def list_opponents() -> List[OpponentInfo]:
    return [
        OpponentInfo(
            id="custom_red",
            name="Red Custom Agent (Dual Studio)",
            difficulty="Custom",
            description="Blue Custom Agent vs Red Custom Agent: executes both teams' independently edited Python TeamAgents.",
        ),
        OpponentInfo(
            id="baseline_tactical",
            name="Sentinel AI (Tactical)",
            difficulty="Standard",
            description="Prioritizes normal attacks, coordinates flanks, and reserves its one-time Astra for high-value opportunities.",
        ),
        OpponentInfo(
            id="baseline_aggressive",
            name="Vanguard AI (Aggressive)",
            difficulty="Beginner",
            description="Advances aggressively and fights with normal weapons; conserves Astra.",
        ),
    ]


def get_baseline_ai(opponent_id: str) -> BaselineTacticalAI:
    if opponent_id == "baseline_aggressive":
        return BaselineTacticalAI(astra_policy=AstraPolicy(enabled=False))
    return BaselineTacticalAI(astra_policy=AstraPolicy(enabled=True))
