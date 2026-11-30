"""VisionSystem: distance and Bresenham line-of-sight visibility checks."""

import math
from typing import List, Optional, Set, Tuple

from app.config import VISION_RADIUS
from app.maps.loader import LoadedMap
from app.schemas.game import BotState, TeamId


def tile_distance(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    """Chebyshev (grid) distance between two tiles."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def has_line_of_sight(
    start: Tuple[int, int],
    end: Tuple[int, int],
    game_map: LoadedMap,
    extra_vision_blocked: Optional[Set[Tuple[int, int]]] = None,
) -> bool:
    """Bresenham line-of-sight check; intermediate sight-blocking tiles occlude vision."""
    x0, y0 = start
    x1, y1 = end
    if (x0, y0) == (x1, y1):
        return True

    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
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
        if game_map.blocks_sight(cx, cy) or (
            extra_vision_blocked is not None and (cx, cy) in extra_vision_blocked
        ):
            return False
    return True


class VisionSystem:
    """Computes team-level visibility over enemy bots."""

    def __init__(self, vision_radius: int = VISION_RADIUS) -> None:
        self.vision_radius = vision_radius

    def can_bot_see(
        self,
        observer: BotState,
        target: BotState,
        game_map: LoadedMap,
        extra_vision_blocked: Optional[Set[Tuple[int, int]]] = None,
    ) -> bool:
        if not observer.alive or not target.alive:
            return False
        dist = tile_distance((observer.x, observer.y), (target.x, target.y))
        if dist > self.vision_radius:
            return False
        return has_line_of_sight(
            (observer.x, observer.y),
            (target.x, target.y),
            game_map,
            extra_vision_blocked=extra_vision_blocked,
        )

    def get_visible_enemies(
        self,
        team: TeamId,
        all_bots: List[BotState],
        game_map: LoadedMap,
        extra_vision_blocked: Optional[Set[Tuple[int, int]]] = None,
    ) -> List[BotState]:
        friendlies = [b for b in all_bots if b.team == team and b.alive]
        enemies = [b for b in all_bots if b.team != team and b.alive]
        visible: List[BotState] = []
        for enemy in enemies:
            if any(
                self.can_bot_see(ally, enemy, game_map, extra_vision_blocked=extra_vision_blocked)
                for ally in friendlies
            ):
                visible.append(enemy)
        return visible

