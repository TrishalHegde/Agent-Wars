"""MapLoader: loads, validates, and indexes JSON map definitions."""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.config import MAPS_DIR
from app.schemas.game import MapDefinition


class LoadedMap:
    """Indexed representation of a MapDefinition for fast O(1) tile queries."""

    def __init__(self, definition: MapDefinition) -> None:
        self.definition = definition
        self.id = definition.id
        self.width = definition.width
        self.height = definition.height
        self.movement_blocked: Set[Tuple[int, int]] = set()
        self.vision_blocked: Set[Tuple[int, int]] = set()

        for obs in definition.obstacles:
            for dx in range(obs.width):
                for dy in range(obs.height):
                    tile = (obs.x + dx, obs.y + dy)
                    if not self.in_bounds(tile[0], tile[1]):
                        raise ValueError(
                            f"Obstacle '{obs.id}' in map '{self.id}' extends out of bounds at {tile}"
                        )
                    if obs.blocks_movement:
                        self.movement_blocked.add(tile)
                    if obs.blocks_vision:
                        self.vision_blocked.add(tile)

        self._validate_spawns()

    def _validate_spawns(self) -> None:
        seen: Set[Tuple[int, int]] = set()
        for team_key in ("blue", "red"):
            spawns = self.definition.spawns.get(team_key, [])
            if len(spawns) < 2:
                raise ValueError(f"Map '{self.id}' must define at least 2 spawns for team '{team_key}'")
            for pos in spawns:
                if not self.in_bounds(pos[0], pos[1]):
                    raise ValueError(f"Spawn {pos} for '{team_key}' in map '{self.id}' is out of bounds")
                if pos in self.movement_blocked:
                    raise ValueError(f"Spawn {pos} for '{team_key}' in map '{self.id}' is on an obstacle")
                if pos in seen:
                    raise ValueError(f"Duplicate spawn {pos} in map '{self.id}'")
                seen.add(pos)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def is_passable(self, x: int, y: int) -> bool:
        return self.in_bounds(x, y) and (x, y) not in self.movement_blocked

    def blocks_sight(self, x: int, y: int) -> bool:
        return not self.in_bounds(x, y) or (x, y) in self.vision_blocked


class MapLoader:
    """Loads and caches JSON map definitions from disk."""

    def __init__(self, maps_dir: Path = MAPS_DIR) -> None:
        self.maps_dir = maps_dir
        self._cache: Dict[str, LoadedMap] = {}

    def list_maps(self) -> List[MapDefinition]:
        self._ensure_loaded()
        return [m.definition for m in self._cache.values()]

    def get_map(self, map_id: str) -> LoadedMap:
        self._ensure_loaded()
        if map_id not in self._cache:
            raise KeyError(f"Map '{map_id}' not found")
        return self._cache[map_id]

    def _ensure_loaded(self) -> None:
        if self._cache:
            return
        if not self.maps_dir.exists():
            raise FileNotFoundError(f"Maps directory not found: {self.maps_dir}")
        for path in sorted(self.maps_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            definition = MapDefinition.model_validate(data)
            self._cache[definition.id] = LoadedMap(definition)

    def reload(self) -> None:
        self._cache.clear()
        self._ensure_loaded()

