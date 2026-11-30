"""ActionValidator: enforces all authoritative rules on TeamAgent actions."""

from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from app.astras.system import AstraSystem
from app.config import (
    ATTACK_ENERGY_COST,
    ATTACK_RANGE,
    BASE_MOVE_RANGE,
    SLOWED_MOVE_RANGE,
)
from app.engine.vision_system import has_line_of_sight, tile_distance
from app.maps.loader import LoadedMap
from app.schemas.agent import ActionType, BotAction
from app.schemas.game import BotState, IllusionDecoy, MovementRulesConfig, TeamId


def _move_distance(a: Tuple[int, int], b: Tuple[int, int], metric: str = "chebyshev") -> int:
    if metric == "manhattan":
        return abs(a[0] - b[0]) + abs(a[1] - b[1])
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def has_unobstructed_move_path(
    start: Tuple[int, int],
    target: Tuple[int, int],
    max_move: int,
    game_map: LoadedMap,
    blocked_bots: Set[Tuple[int, int]],
    extra_blocked: Optional[Set[Tuple[int, int]]] = None,
    distance_metric: str = "chebyshev",
) -> bool:
    """Verify a grid path of length <= max_move exists without crossing obstacles, earth walls, or bots."""
    if start == target:
        return True
    wall_set = extra_blocked or set()
    dx_total = target[0] - start[0]
    dy_total = target[1] - start[1]
    # Collinear 2-tile moves (horizontal, vertical, or diagonal) must not jump over a blocked midpoint
    if distance_metric == "chebyshev" and max(abs(dx_total), abs(dy_total)) == 2 and (
        dx_total == 0 or dy_total == 0 or abs(dx_total) == abs(dy_total)
    ):
        mid = (start[0] + dx_total // 2, start[1] + dy_total // 2)
        if not game_map.is_passable(mid[0], mid[1]) or mid in blocked_bots or mid in wall_set:
            return False

    steps_dirs = (
        ((-1, 0), (1, 0), (0, -1), (0, 1))
        if distance_metric == "manhattan"
        else tuple(
            (dx, dy)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if not (dx == 0 and dy == 0)
        )
    )

    queue = deque([(start, 0)])
    visited = {start}
    while queue:
        (cx, cy), steps = queue.popleft()
        if steps >= max_move:
            continue
        for dx, dy in steps_dirs:
            nxt = (cx + dx, cy + dy)
            if nxt in visited:
                continue
            if not game_map.is_passable(nxt[0], nxt[1]) or nxt in wall_set:
                continue
            if nxt in blocked_bots:
                continue
            if nxt == target:
                return True
            visited.add(nxt)
            queue.append((nxt, steps + 1))
    return False


@dataclass
class ValidatedAction:
    action: BotAction
    valid: bool
    reason: Optional[str] = None
    reason_code: Optional[str] = None
    requested_target: Optional[Tuple[int, int]] = None


class ActionValidator:
    """Validates raw agent actions and falls back to WAIT on invalid inputs."""

    def __init__(self, astra_system: AstraSystem) -> None:
        self.astra_system = astra_system

    def validate_team_actions(
        self,
        team: TeamId,
        raw_actions: object,
        all_bots: List[BotState],
        game_map: LoadedMap,
        equipped_astras: Optional[Dict[str, str]] = None,
        extra_blocked_tiles: Optional[Set[Tuple[int, int]]] = None,
        decoys: Optional[List[IllusionDecoy]] = None,
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> List[ValidatedAction]:
        rules = movement_rules or MovementRulesConfig()
        team_bots = {b.id: b for b in all_bots if b.team == team and b.alive}
        all_team_bots = {b.id: b for b in all_bots if b.team == team}
        if not team_bots:
            return []

        if not isinstance(raw_actions, list):
            return [
                ValidatedAction(
                    action=BotAction(bot_id=bot_id, type=ActionType.WAIT),
                    valid=False,
                    reason=f"Agent must return a list of actions, got {type(raw_actions).__name__}",
                    reason_code="INVALID_ACTION",
                )
                for bot_id in team_bots
            ]

        parsed_by_bot: Dict[str, BotAction] = {}
        results: List[ValidatedAction] = []
        reserved_destinations: Set[Tuple[int, int]] = set()
        bot_by_id = {b.id: b for b in all_bots}

        for item in raw_actions:
            if not isinstance(item, dict):
                continue
            bot_id = item.get("bot_id")
            if not isinstance(bot_id, str) or bot_id not in all_team_bots:
                # Unauthorized bot_id (unknown or belongs to enemy team)
                if isinstance(bot_id, str):
                    results.append(
                        ValidatedAction(
                            action=BotAction(bot_id=bot_id, type=ActionType.WAIT),
                            valid=False,
                            reason=f"Bot '{bot_id}' is not authorized for team '{team.value}'.",
                            reason_code="BOT_NOT_AUTHORIZED",
                        )
                    )
                continue
            if bot_id not in team_bots:
                # Bot belongs to team but is dead
                results.append(
                    ValidatedAction(
                        action=BotAction(bot_id=bot_id, type=ActionType.WAIT),
                        valid=False,
                        reason=f"Bot '{bot_id}' is not alive.",
                        reason_code="BOT_NOT_ALIVE",
                    )
                )
                continue
            if bot_id in parsed_by_bot:
                continue

            # Pre-check malformed MOVE target before Pydantic validation drops/coerces
            raw_type = item.get("type")
            raw_target = item.get("target")
            if raw_type == "MOVE":
                if (
                    not isinstance(raw_target, (list, tuple))
                    or len(raw_target) != 2
                    or not all(isinstance(v, int) and not isinstance(v, bool) for v in raw_target)
                ):
                    verdict = self._reject(
                        bot_id,
                        f"Movement rejected: malformed MOVE target {raw_target!r}.",
                        reason_code="INVALID_TARGET",
                    )
                    results.append(verdict)
                    parsed_by_bot[bot_id] = verdict.action
                    continue

            try:
                parsed = BotAction.model_validate(item)
            except Exception as exc:
                results.append(
                    ValidatedAction(
                        action=BotAction(bot_id=bot_id, type=ActionType.WAIT),
                        valid=False,
                        reason=f"Malformed action for {bot_id}: {exc}",
                        reason_code="INVALID_ACTION",
                    )
                )
                parsed_by_bot[bot_id] = BotAction(bot_id=bot_id, type=ActionType.WAIT)
                continue

            verdict = self._validate_single(
                parsed,
                team_bots[bot_id],
                bot_by_id,
                game_map,
                reserved_destinations,
                equipped_astras=equipped_astras,
                extra_blocked_tiles=extra_blocked_tiles,
                decoys=decoys,
                movement_rules=rules,
            )
            if verdict.valid and verdict.action.type == ActionType.MOVE and verdict.action.target:
                reserved_destinations.add(verdict.action.target)
            parsed_by_bot[bot_id] = verdict.action
            results.append(verdict)

        # Ensure every alive bot on the team has a deterministic action
        for bot_id in team_bots:
            if bot_id not in parsed_by_bot:
                results.append(
                    ValidatedAction(
                        action=BotAction(bot_id=bot_id, type=ActionType.WAIT),
                        valid=True,
                    )
                )
        return results

    def _validate_single(
        self,
        action: BotAction,
        bot: BotState,
        bot_by_id: Dict[str, BotState],
        game_map: LoadedMap,
        reserved_destinations: Set[Tuple[int, int]],
        equipped_astras: Optional[Dict[str, str]] = None,
        extra_blocked_tiles: Optional[Set[Tuple[int, int]]] = None,
        decoys: Optional[List[IllusionDecoy]] = None,
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> ValidatedAction:
        rules = movement_rules or MovementRulesConfig()
        # Praswapastra sleep restriction: sleeping bots cannot act (only WAIT)
        if rules.enforce_status_restrictions and bot.sleep_ticks > 0:
            if action.type == ActionType.WAIT:
                return ValidatedAction(action=action, valid=True)
            return self._reject(
                bot.id,
                f"{bot.id} is asleep ({bot.sleep_ticks} ticks remaining) and cannot act.",
                reason_code="ASLEEP",
                requested_target=action.target,
            )

        # Nagapasha immobilization restriction: cannot MOVE only.
        # ATTACK and USE_ASTRA remain allowed while immobilized.
        if rules.enforce_status_restrictions and bot.immobilized_ticks > 0 and action.type == ActionType.MOVE:
            return self._reject(
                bot.id,
                f"{bot.id} is immobilized by Nagapasha ({bot.immobilized_ticks} ticks remaining) — MOVE blocked.",
                reason_code="IMMOBILIZED",
                requested_target=action.target,
            )

        if action.type in (ActionType.WAIT, ActionType.DEFEND):
            return ValidatedAction(action=action, valid=True)

        wall_set = extra_blocked_tiles or set()

        if action.type == ActionType.MOVE:
            if action.target is None:
                return self._reject(
                    bot.id,
                    "Movement rejected: MOVE requires a [x, y] target.",
                    reason_code="INVALID_TARGET",
                )
            tx, ty = action.target
            if not game_map.in_bounds(tx, ty):
                return self._reject(
                    bot.id,
                    f"Movement rejected: destination {(tx, ty)} outside map bounds.",
                    reason_code="OUT_OF_BOUNDS",
                    requested_target=(tx, ty),
                )
            if not game_map.is_passable(tx, ty) or (tx, ty) in wall_set:
                return self._reject(
                    bot.id,
                    f"Movement rejected: obstacle at {(tx, ty)}.",
                    reason_code="OBSTACLE",
                    requested_target=(tx, ty),
                )
            max_move = (
                rules.slowed_move_range
                if (rules.enforce_status_restrictions and bot.slowed_ticks > 0)
                else rules.base_move_range
            )
            dist = _move_distance((bot.x, bot.y), (tx, ty), rules.distance_metric)
            if dist > max_move:
                return self._reject(
                    bot.id,
                    f"Movement rejected: movement distance {dist} exceeds limit {max_move}.",
                    reason_code="EXCEEDS_MOVEMENT_RANGE",
                    requested_target=(tx, ty),
                )
            occupants = {
                (other.x, other.y): other.id
                for other in bot_by_id.values()
                if other.alive and other.id != bot.id
            }
            if not rules.allow_occupied_tile:
                if (tx, ty) in occupants:
                    return self._reject(
                        bot.id,
                        f"Movement rejected: destination {(tx, ty)} occupied by {occupants[(tx, ty)]}.",
                        reason_code="OCCUPIED",
                        requested_target=(tx, ty),
                    )
                if (tx, ty) in reserved_destinations:
                    return self._reject(
                        bot.id,
                        f"Movement rejected: destination {(tx, ty)} already claimed by teammate.",
                        reason_code="OCCUPIED",
                        requested_target=(tx, ty),
                    )
            blocked_bots = set() if rules.allow_occupied_tile else set(occupants.keys())
            if not has_unobstructed_move_path(
                (bot.x, bot.y),
                (tx, ty),
                max_move,
                game_map,
                blocked_bots,
                extra_blocked=wall_set,
                distance_metric=rules.distance_metric,
            ):
                return self._reject(
                    bot.id,
                    f"Movement rejected: intermediate tile blocked along path to {(tx, ty)}.",
                    reason_code="OBSTACLE",
                    requested_target=(tx, ty),
                )
            return ValidatedAction(action=action, valid=True, reason_code="OK", requested_target=(tx, ty))

        if action.type == ActionType.ATTACK:
            if bot.attack_cooldown > 0:
                return self._reject(bot.id, f"{bot.id} attack is on cooldown ({bot.attack_cooldown})")
            if bot.energy < ATTACK_ENERGY_COST:
                return self._reject(bot.id, f"{bot.id} lacks energy for ATTACK")
            if not action.target_id:
                return self._reject(bot.id, "ATTACK requires a valid enemy target_id")

            # Allow attacking an enemy Mohanastra IllusionDecoy
            decoy_match = next(
                (d for d in (decoys or []) if d.id == action.target_id and d.owner_team != bot.team),
                None,
            )
            if decoy_match is not None:
                dist = tile_distance((bot.x, bot.y), (decoy_match.x, decoy_match.y))
                if dist > ATTACK_RANGE:
                    return self._reject(
                        bot.id, f"ATTACK target {decoy_match.id} out of range ({dist} > {ATTACK_RANGE})"
                    )
                if not has_line_of_sight(
                    (bot.x, bot.y), (decoy_match.x, decoy_match.y), game_map, extra_vision_blocked=wall_set
                ):
                    return self._reject(bot.id, f"No line of sight to {decoy_match.id}")
                return ValidatedAction(action=action, valid=True)

            if action.target_id not in bot_by_id:
                return self._reject(bot.id, "ATTACK requires a valid enemy target_id")
            target_bot = bot_by_id[action.target_id]
            if not target_bot.alive or target_bot.team == bot.team:
                return self._reject(bot.id, f"Invalid ATTACK target {action.target_id}")
            dist = tile_distance((bot.x, bot.y), (target_bot.x, target_bot.y))
            if dist > ATTACK_RANGE:
                return self._reject(
                    bot.id, f"ATTACK target {target_bot.id} out of range ({dist} > {ATTACK_RANGE})"
                )
            if not has_line_of_sight(
                (bot.x, bot.y), (target_bot.x, target_bot.y), game_map, extra_vision_blocked=wall_set
            ):
                return self._reject(bot.id, f"No line of sight to {target_bot.id}")
            return ValidatedAction(action=action, valid=True)

        if action.type == ActionType.USE_ASTRA:
            if not bot.astra_available:
                return self._reject(
                    bot.id,
                    f"{bot.id} has already consumed its Astra ({bot.astra_used}) for this match",
                )

            # Resolve equipped Astra if match enforces pre-match Astra selection
            equipped_id = (
                equipped_astras.get(bot.team.value)
                if equipped_astras is not None
                else None
            )
            requested_name = action.astra or equipped_id
            if not requested_name:
                return self._reject(bot.id, "USE_ASTRA requires an 'astra' name")
            if equipped_id is not None and requested_name.lower() != equipped_id.lower():
                return self._reject(
                    bot.id,
                    f"{bot.id} cannot use '{requested_name}': team equipped '{equipped_id}'.",
                )

            ability = self.astra_system.get(requested_name)
            if not ability:
                return self._reject(bot.id, f"Unknown Astra '{requested_name}'")
            cd = bot.astra_cooldowns.get(ability.name, 0)
            if cd > 0:
                return self._reject(bot.id, f"{ability.name} is on cooldown ({cd} ticks)")
            if bot.energy < ability.energy_cost:
                return self._reject(bot.id, f"{bot.id} lacks energy for {ability.name}")

            defn = ability.definition
            if defn.target_type == "self":
                resolved_target = (bot.x, bot.y)
            else:
                if action.target is None:
                    return self._reject(bot.id, f"{ability.name} requires a [x, y] target")
                tx, ty = action.target
                if not game_map.in_bounds(tx, ty):
                    return self._reject(bot.id, f"Astra target {(tx, ty)} is out of bounds")
                dist = tile_distance((bot.x, bot.y), (tx, ty))
                if dist > ability.range:
                    return self._reject(
                        bot.id, f"Astra target {(tx, ty)} out of range ({dist} > {ability.range})"
                    )
                resolved_target = (tx, ty)

            normalized = BotAction(
                bot_id=action.bot_id,
                type=ActionType.USE_ASTRA,
                astra=ability.name,
                target=resolved_target,
            )
            return ValidatedAction(action=normalized, valid=True)

        return self._reject(bot.id, f"Unsupported action type {action.type}")

    @staticmethod
    def _reject(
        bot_id: str,
        reason: str,
        reason_code: str = "INVALID_ACTION",
        requested_target: Optional[Tuple[int, int]] = None,
    ) -> ValidatedAction:
        return ValidatedAction(
            action=BotAction(bot_id=bot_id, type=ActionType.WAIT),
            valid=False,
            reason=reason,
            reason_code=reason_code,
            requested_target=requested_target,
        )

