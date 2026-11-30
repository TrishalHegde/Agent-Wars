"""BotController: initializes bots from map spawns and ticks status/cooldowns."""

import random
from typing import List, Optional

from app.config import BOT_MAX_ENERGY, BOT_MAX_HP, ENERGY_REGEN_PER_TICK
from app.maps.loader import LoadedMap
from app.schemas.game import BotState, BotVariant, TeamId


class BotController:
    """Manages bot spawning and per-tick resource/cooldown updates."""

    def spawn_teams(
        self, game_map: LoadedMap, seed: Optional[int] = None
    ) -> List[BotState]:
        blue_spawns = list(game_map.definition.spawns["blue"])
        red_spawns = list(game_map.definition.spawns["red"])

        # Seed-based spawn variation when map defines >2 spawn candidates.
        # Pairwise selection preserves mirrored symmetry between Blue and Red.
        if seed is not None and len(blue_spawns) >= 4 and len(red_spawns) >= 4:
            rng = random.Random(seed)
            n_pairs = min(len(blue_spawns), len(red_spawns))
            indices = rng.sample(range(n_pairs), 2)
            blue_pick = [blue_spawns[i] for i in indices]
            red_pick = [red_spawns[i] for i in indices]
        else:
            blue_pick = blue_spawns[:2]
            red_pick = red_spawns[:2]

        return [
            BotState(
                id="blue_1",
                name="Alpha-1",
                team=TeamId.BLUE,
                variant=BotVariant.ALPHA,
                x=blue_pick[0][0],
                y=blue_pick[0][1],
                facing=0.0,
                hp=BOT_MAX_HP,
                max_hp=BOT_MAX_HP,
                energy=BOT_MAX_ENERGY,
                max_energy=BOT_MAX_ENERGY,
                astra_cooldowns={"agneyastra": 0, "varunastra": 0},
            ),
            BotState(
                id="blue_2",
                name="Beta-2",
                team=TeamId.BLUE,
                variant=BotVariant.BETA,
                x=blue_pick[1][0],
                y=blue_pick[1][1],
                facing=0.0,
                hp=BOT_MAX_HP,
                max_hp=BOT_MAX_HP,
                energy=BOT_MAX_ENERGY,
                max_energy=BOT_MAX_ENERGY,
                astra_cooldowns={"agneyastra": 0, "varunastra": 0},
            ),
            BotState(
                id="red_1",
                name="Gamma-1",
                team=TeamId.RED,
                variant=BotVariant.GAMMA,
                x=red_pick[0][0],
                y=red_pick[0][1],
                facing=3.14159,
                hp=BOT_MAX_HP,
                max_hp=BOT_MAX_HP,
                energy=BOT_MAX_ENERGY,
                max_energy=BOT_MAX_ENERGY,
                astra_cooldowns={"agneyastra": 0, "varunastra": 0},
            ),
            BotState(
                id="red_2",
                name="Delta-2",
                team=TeamId.RED,
                variant=BotVariant.DELTA,
                x=red_pick[1][0],
                y=red_pick[1][1],
                facing=3.14159,
                hp=BOT_MAX_HP,
                max_hp=BOT_MAX_HP,
                energy=BOT_MAX_ENERGY,
                max_energy=BOT_MAX_ENERGY,
                astra_cooldowns={"agneyastra": 0, "varunastra": 0},
            ),
        ]

    def begin_tick(self, bots: List[BotState], tick: int = 0) -> None:
        for bot in bots:
            if not bot.alive:
                continue
            bot.defending = False
            bot.energy = min(bot.max_energy, bot.energy + ENERGY_REGEN_PER_TICK)
            if bot.attack_cooldown > 0:
                bot.attack_cooldown -= 1
            if bot.slowed_ticks > 0:
                bot.slowed_ticks -= 1
            if bot.immobilized_ticks > 0:
                bot.immobilized_ticks -= 1
            if bot.sleep_ticks > 0:
                bot.sleep_ticks -= 1
            if bot.shield_ticks > 0:
                bot.shield_ticks -= 1
                if bot.shield_ticks == 0:
                    bot.shield_hp = 0
            if tick > 0 and bot.status_effects:
                bot.status_effects = [
                    se for se in bot.status_effects if se.expiration_tick > tick
                ]
            for name, cd in list(bot.astra_cooldowns.items()):
                if cd > 0:
                    bot.astra_cooldowns[name] = cd - 1

