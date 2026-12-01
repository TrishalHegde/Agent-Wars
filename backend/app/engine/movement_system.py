"""MovementSystem: resolves validated MOVE actions atomically with defense-in-depth."""

import math
from typing import Dict, List, Optional, Set, Tuple

from app.maps.loader import LoadedMap
from app.schemas.agent import ActionType, BotAction
from app.schemas.game import BotState, CombatEvent


class MovementSystem:
    """Applies validated movement actions and updates bot orientation atomically."""

    @staticmethod
    def _find_fallback_tile(
        bot: BotState,
        tx: int,
        ty: int,
        game_map: Optional[LoadedMap],
        wall_set: Set[Tuple[int, int]],
        occupied: Dict[Tuple[int, int], str],
        allow_occupied_tile: bool,
    ) -> Optional[Tuple[int, int]]:
        """Find a valid adjacent tile when a move hits a border or obstacle."""
        candidates: List[Tuple[int, int]] = []
        if tx != bot.x:
            candidates.append((bot.x + (1 if tx > bot.x else -1), bot.y))
        if ty != bot.y:
            candidates.append((bot.x, bot.y + (1 if ty > bot.y else -1)))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            cand = (bot.x + dx, bot.y + dy)
            if cand not in candidates:
                candidates.append(cand)

        for nx, ny in candidates:
            if (nx, ny) == (bot.x, bot.y):
                continue
            if game_map is not None and (not game_map.in_bounds(nx, ny) or not game_map.is_passable(nx, ny)):
                continue
            if (nx, ny) in wall_set:
                continue
            occ = occupied.get((nx, ny))
            if not allow_occupied_tile and occ is not None and occ != bot.id:
                continue
            return (nx, ny)
        return None

    def execute_moves(
        self,
        tick: int,
        actions: List[BotAction],
        bots_by_id: Dict[str, BotState],
        game_map: Optional[LoadedMap] = None,
        extra_blocked_tiles: Optional[Set[Tuple[int, int]]] = None,
        allow_occupied_tile: bool = False,
    ) -> List[CombatEvent]:
        events: List[CombatEvent] = []
        wall_set = extra_blocked_tiles or set()
        occupied = {
            (b.x, b.y): b.id for b in bots_by_id.values() if b.alive
        }
        for action in actions:
            if action.type != ActionType.MOVE or action.target is None:
                continue
            bot = bots_by_id.get(action.bot_id)
            if not bot or not bot.alive:
                continue
            tx, ty = action.target
            out_of_bounds = game_map is not None and not game_map.in_bounds(tx, ty)
            if out_of_bounds:
                fallback = self._find_fallback_tile(
                    bot, tx, ty, game_map, wall_set, occupied, allow_occupied_tile
                )
                if fallback is not None:
                    tx, ty = fallback
                else:
                    bot.invalid_actions += 1
                    bot.last_action = "WAIT (INVALID)"
                    bot.last_move_result = {
                        "success": False,
                        "reason_code": "OUT_OF_BOUNDS",
                        "message": f"Movement rejected: destination {(tx, ty)} outside map bounds.",
                        "requested_target": [tx, ty],
                        "tick": tick,
                    }
                    continue
            if (game_map is not None and not game_map.is_passable(tx, ty)) or (tx, ty) in wall_set:
                bot.invalid_actions += 1
                bot.last_action = "WAIT (INVALID)"
                bot.last_move_result = {
                    "success": False,
                    "reason_code": "OBSTACLE",
                    "message": f"Movement rejected: obstacle at {(tx, ty)}.",
                    "requested_target": [tx, ty],
                    "tick": tick,
                }
                continue
            if (tx, ty) == (bot.x, bot.y):
                bot.actions_executed += 1
                bot.last_action = "MOVE"
                bot.last_move_result = {
                    "success": True,
                    "reason_code": "OK",
                    "message": f"{bot.id} held position at {[tx, ty]}.",
                    "requested_target": [tx, ty],
                    "tick": tick,
                }
                continue
            occupant_id = occupied.get((tx, ty))
            if not allow_occupied_tile and occupant_id is not None and occupant_id != bot.id:
                bot.invalid_actions += 1
                bot.last_action = "WAIT (CONFLICT)"
                msg = f"Movement rejected: destination {(tx, ty)} occupied by {occupant_id}."
                bot.last_move_result = {
                    "success": False,
                    "reason_code": "OCCUPIED",
                    "message": msg,
                    "requested_target": [tx, ty],
                    "tick": tick,
                }
                events.append(
                    CombatEvent(
                        tick=tick,
                        type="error",
                        actor_id=bot.id,
                        message=msg,
                    )
                )
                continue
            from_pos = (bot.x, bot.y)
            occupied.pop(from_pos, None)
            bot.facing = math.atan2(ty - bot.y, tx - bot.x)
            bot.x = tx
            bot.y = ty
            occupied[(tx, ty)] = bot.id
            bot.actions_executed += 1
            bot.last_action = "MOVE"
            bot.last_move_result = {
                "success": True,
                "reason_code": "OK",
                "message": f"{bot.id} moved {list(from_pos)} -> {[tx, ty]}",
                "requested_target": [tx, ty],
                "tick": tick,
            }
            events.append(
                CombatEvent(
                    tick=tick,
                    type="move",
                    event_code="MOVE_RESOLVED",
                    actor_id=bot.id,
                    from_pos=from_pos,
                    to_pos=(tx, ty),
                    message=f"{bot.id} moved {list(from_pos)} -> {list((tx, ty))}",
                )
            )
        return events

