"""MovementSystem: resolves validated MOVE actions atomically with defense-in-depth."""

import math
from typing import Dict, List, Optional, Set, Tuple

from app.maps.loader import LoadedMap
from app.schemas.agent import ActionType, BotAction
from app.schemas.game import BotState, CombatEvent


class MovementSystem:
    """Applies validated movement actions and updates bot orientation atomically."""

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
            if game_map is not None and not game_map.in_bounds(tx, ty):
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

