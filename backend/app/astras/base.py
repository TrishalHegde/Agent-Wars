"""Base interface and execution context for modular Astra abilities."""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from app.astras.registry import AstraDefinition, get_astra_definition
from app.maps.loader import LoadedMap
from app.schemas.agent import AstraCatalogEntry
from app.schemas.game import (
    ActiveZone,
    BotState,
    CombatEvent,
    EarthWall,
    IllusionDecoy,
    PendingExplosion,
)


@dataclass
class AstraWorldContext:
    """Mutable world-effect collections passed to Astra handlers during a match."""

    earth_walls: List[EarthWall] = field(default_factory=list)
    pending_explosions: List[PendingExplosion] = field(default_factory=list)
    decoys: List[IllusionDecoy] = field(default_factory=list)
    rng: random.Random = field(default_factory=lambda: random.Random(0))


class AstraAbility(ABC):
    """Abstract base class for all modular Astra abilities."""

    name: str

    @property
    def definition(self) -> AstraDefinition:
        defn = get_astra_definition(self.name)
        if defn is None:
            raise KeyError(f"Astra '{self.name}' is not registered in ASTRA_REGISTRY")
        return defn

    @property
    def energy_cost(self) -> int:
        return self.definition.energy_cost

    @property
    def cooldown(self) -> int:
        return self.definition.cooldown

    @property
    def range(self) -> int:
        return self.definition.range

    @property
    def radius(self) -> int:
        return self.definition.radius

    @property
    def description(self) -> str:
        return self.definition.description

    def catalog_entry(self) -> AstraCatalogEntry:
        d = self.definition
        return AstraCatalogEntry(
            id=d.id,
            name=d.name,
            display_name=d.display_name,
            energy_cost=d.energy_cost,
            cooldown=d.cooldown,
            range=d.range,
            radius=d.radius,
            target_type=d.target_type,
            area_of_effect=d.area_of_effect,
            duration_ticks=d.duration_ticks,
            status_effect=d.status_effect,
            description=d.description,
            icon=d.icon,
            vfx=d.vfx,
        )

    @abstractmethod
    def execute(
        self,
        tick: int,
        caster: BotState,
        target: Tuple[int, int],
        all_bots: List[BotState],
        active_zones: List[ActiveZone],
        game_map: LoadedMap,
        world: Optional[AstraWorldContext] = None,
    ) -> List[CombatEvent]:
        """Apply ability effects and return generated CombatEvents."""
        raise NotImplementedError
