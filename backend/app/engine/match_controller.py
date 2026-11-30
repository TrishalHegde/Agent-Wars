"""MatchController: orchestrates a single match's deterministic tick loop."""

import random
from typing import Awaitable, Callable, Dict, List, Optional, Set, Tuple

from app.astras.base import AstraWorldContext
from app.astras.system import AstraSystem
from app.config import MAX_TICKS
from app.engine.action_validator import ActionValidator, ValidatedAction
from app.engine.bot_controller import BotController
from app.engine.combat_system import CombatSystem
from app.engine.movement_system import MovementSystem
from app.engine.observation_generator import ObservationGenerator
from app.engine.vision_system import VisionSystem
from app.engine.match_result_processor import MatchResultProcessor
from app.maps.loader import LoadedMap
from app.schemas.agent import ActionType, BotAction, Observation
from app.schemas.game import CombatEvent, MatchState, MovementRulesConfig, TeamId

# AgentDecisionFn receives (team_id, observation) -> (raw_actions, logs, errors)
AgentDecisionFn = Callable[
    [TeamId, Observation],
    Awaitable[Tuple[object, List[str], List[str]]],
]


class MatchController:
    """Authoritative controller for a single match instance."""

    def __init__(
        self,
        match_id: str,
        game_map: LoadedMap,
        opponent_id: str,
        blue_agent_fn: AgentDecisionFn,
        red_agent_fn: AgentDecisionFn,
        astra_system: Optional[AstraSystem] = None,
        speed: float = 1.0,
        max_ticks: int = MAX_TICKS,
        seed: Optional[int] = None,
        blue_astra: str = "agneyastra",
        red_astra: str = "agneyastra",
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> None:
        self.game_map = game_map
        self.astra_system = astra_system or AstraSystem()
        if not self.astra_system.is_valid_astra(blue_astra):
            raise ValueError(f"Unknown Blue Astra '{blue_astra}'")
        if not self.astra_system.is_valid_astra(red_astra):
            raise ValueError(f"Unknown Red Astra '{red_astra}'")

        self.bot_controller = BotController()
        self.vision_system = VisionSystem()
        self.observation_gen = ObservationGenerator(self.vision_system, self.astra_system)
        self.validator = ActionValidator(self.astra_system)
        self.movement_system = MovementSystem()
        self.combat_system = CombatSystem()
        self.result_processor = MatchResultProcessor()

        self.blue_agent_fn = blue_agent_fn
        self.red_agent_fn = red_agent_fn

        # Deterministic seeding — seed all random sources for reproducibility
        effective_seed = seed if seed is not None else random.randint(0, 2**31 - 1)
        random.seed(effective_seed)
        self.rng = random.Random(effective_seed)

        equipped = {"blue": blue_astra.lower(), "red": red_astra.lower()}
        rules_cfg = movement_rules or MovementRulesConfig()
        bots = self.bot_controller.spawn_teams(game_map, seed=effective_seed)
        initial_visible = [
            e.id for e in self.vision_system.get_visible_enemies(TeamId.BLUE, bots, game_map)
        ]
        self.state = MatchState(
            match_id=match_id,
            map_id=game_map.id,
            opponent_id=opponent_id,
            seed=effective_seed,
            equipped_astras=equipped,
            movement_rules=rules_cfg,
            status="running",
            tick=0,
            max_ticks=max_ticks,
            speed=speed,
            bots=bots,
            visible_enemy_ids=initial_visible,
        )

    async def step(self) -> MatchState:
        """Advance the simulation by exactly one deterministic tick."""
        if self.state.status in ("completed", "stopped", "error"):
            return self.state

        self.state.tick += 1
        tick = self.state.tick
        tick_events: List[CombatEvent] = []

        # 1. Regenerate energy & tick status/cooldowns
        self.bot_controller.begin_tick(self.state.bots, tick=tick)

        # 2. Tick active hazard/Astra world effects (fire zones, earth walls, Brahmastra, Mohanastra decoys)
        tick_events.extend(
            self.astra_system.tick_world_effects(
                tick,
                self.state.bots,
                self.state.active_zones,
                self.state.earth_walls,
                self.state.pending_explosions,
                self.state.decoys,
            )
        )

        # Eliminate any bot killed by burn or Brahmastra detonation before agent decisions
        tick_events.extend(self.combat_system.process_eliminations(tick, self.state.bots))

        # 3. Generate per-team observations
        blue_obs = self.observation_gen.generate(
            tick,
            TeamId.BLUE,
            self.state.bots,
            self.state.active_zones,
            self.game_map,
            equipped_astras=self.state.equipped_astras,
            earth_walls=self.state.earth_walls,
            pending_explosions=self.state.pending_explosions,
            decoys=self.state.decoys,
            movement_rules=self.state.movement_rules,
        )
        red_obs = self.observation_gen.generate(
            tick,
            TeamId.RED,
            self.state.bots,
            self.state.active_zones,
            self.game_map,
            equipped_astras=self.state.equipped_astras,
            earth_walls=self.state.earth_walls,
            pending_explosions=self.state.pending_explosions,
            decoys=self.state.decoys,
            movement_rules=self.state.movement_rules,
        )

        # 4. Execute both TeamAgents
        blue_raw, blue_logs, blue_errs = await self.blue_agent_fn(TeamId.BLUE, blue_obs)
        red_raw, red_logs, red_errs = await self.red_agent_fn(TeamId.RED, red_obs)

        for line in blue_logs:
            self.state.logs.append(f"[T{tick} BLUE] {line}")
        for err in blue_errs:
            self.state.errors.append(f"[T{tick} BLUE] {err}")
        for line in red_logs:
            self.state.logs.append(f"[T{tick} RED] {line}")
        for err in red_errs:
            self.state.errors.append(f"[T{tick} RED] {err}")

        # 5. Validate actions (with equipped Astras, EarthWall blocking, and decoys)
        wall_tiles: Set[Tuple[int, int]] = set()
        for ew in self.state.earth_walls:
            if ew.remaining_ticks > 0:
                wall_tiles.update(ew.tiles)

        blue_verdicts = self.validator.validate_team_actions(
            TeamId.BLUE,
            blue_raw,
            self.state.bots,
            self.game_map,
            equipped_astras=self.state.equipped_astras,
            extra_blocked_tiles=wall_tiles,
            decoys=self.state.decoys,
            movement_rules=self.state.movement_rules,
        )
        red_verdicts = self.validator.validate_team_actions(
            TeamId.RED,
            red_raw,
            self.state.bots,
            self.game_map,
            equipped_astras=self.state.equipped_astras,
            extra_blocked_tiles=wall_tiles,
            decoys=self.state.decoys,
            movement_rules=self.state.movement_rules,
        )
        all_verdicts: List[ValidatedAction] = blue_verdicts + red_verdicts
        bots_by_id: Dict[str, object] = {b.id: b for b in self.state.bots}

        valid_actions: List[BotAction] = []
        for v in all_verdicts:
            bot = bots_by_id.get(v.action.bot_id)
            if not v.valid and v.reason:
                if bot is not None:
                    bot.invalid_actions += 1
                    bot.last_action = "WAIT (INVALID)"
                    if v.reason_code in (
                        "OUT_OF_BOUNDS",
                        "EXCEEDS_MOVEMENT_RANGE",
                        "OCCUPIED",
                        "OBSTACLE",
                        "INVALID_TARGET",
                        "INVALID_ACTION",
                        "IMMOBILIZED",
                        "ASLEEP",
                        "BOT_NOT_ALIVE",
                        "BOT_NOT_AUTHORIZED",
                    ):
                        bot.last_move_result = {
                            "success": False,
                            "reason_code": v.reason_code,
                            "message": v.reason,
                            "requested_target": list(v.requested_target) if v.requested_target else None,
                            "tick": tick,
                        }
                team_label = bot.team.value.upper() if bot is not None else "AGENT"
                self.state.errors.append(f"[T{tick} {team_label}] {v.reason}")
                tick_events.append(
                    CombatEvent(
                        tick=tick,
                        type="error",
                        event_code=v.reason_code,
                        actor_id=v.action.bot_id,
                        message=v.reason,
                    )
                )
            valid_actions.append(v.action)

        # 6. Resolve DEFEND stances
        tick_events.extend(
            self.combat_system.apply_defends(tick, valid_actions, self._bots_map())
        )

        # 7. Resolve MOVE actions atomically with defense-in-depth
        tick_events.extend(
            self.movement_system.execute_moves(
                tick,
                valid_actions,
                self._bots_map(),
                game_map=self.game_map,
                extra_blocked_tiles=wall_tiles,
                allow_occupied_tile=self.state.movement_rules.allow_occupied_tile,
            )
        )

        # 8. Resolve ATTACK actions (supports shields, sleep wake, and Mohanastra decoys)
        tick_events.extend(
            self.combat_system.execute_attacks(
                tick, valid_actions, self._bots_map(), decoys=self.state.decoys
            )
        )

        # 9. Resolve USE_ASTRA actions
        bmap = self._bots_map()
        world_ctx = AstraWorldContext(
            earth_walls=self.state.earth_walls,
            pending_explosions=self.state.pending_explosions,
            decoys=self.state.decoys,
            rng=self.rng,
        )
        for action in valid_actions:
            if action.type == ActionType.USE_ASTRA and action.astra and action.target:
                caster = bmap.get(action.bot_id)
                if caster and caster.alive:
                    tick_events.extend(
                        self.astra_system.cast(
                            tick,
                            caster,
                            action.astra,
                            action.target,
                            self.state.bots,
                            self.state.active_zones,
                            self.game_map,
                            world=world_ctx,
                        )
                    )
            elif action.type == ActionType.WAIT:
                bot = bmap.get(action.bot_id)
                if bot and bot.alive and bot.last_action != "WAIT (INVALID)":
                    bot.last_action = "WAIT"

        # 10. Process eliminations
        tick_events.extend(self.combat_system.process_eliminations(tick, self.state.bots))

        # Keep recent event history bounded while preserving full tick events
        self.state.events.extend(tick_events)
        if len(self.state.events) > 300:
            self.state.events = self.state.events[-300:]
        if len(self.state.logs) > 400:
            self.state.logs = self.state.logs[-400:]
        if len(self.state.errors) > 200:
            self.state.errors = self.state.errors[-200:]

        # Update authoritative Blue-team visible enemy IDs for spectator Minimap
        wall_tiles_after: Set[Tuple[int, int]] = set()
        for ew in self.state.earth_walls:
            if ew.remaining_ticks > 0:
                wall_tiles_after.update(ew.tiles)
        self.state.visible_enemy_ids = [
            e.id
            for e in self.vision_system.get_visible_enemies(
                TeamId.BLUE, self.state.bots, self.game_map, extra_vision_blocked=wall_tiles_after
            )
        ]

        # 11. Evaluate victory conditions
        results = self.result_processor.evaluate(
            tick, self.state.max_ticks, self.state.bots
        )
        if results is not None:
            self.state.results = results
            self.state.status = "completed"
            self.state.events.append(
                CombatEvent(
                    tick=tick,
                    type="match_end",
                    event_code="MATCH_FINISHED",
                    severity="critical",
                    message=f"Match finished: {results.winner.upper() if results.winner else 'DRAW'} ({results.reason})",
                )
            )

        return self.state

    def _bots_map(self):
        return {b.id: b for b in self.state.bots}

