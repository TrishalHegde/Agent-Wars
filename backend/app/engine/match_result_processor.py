"""MatchResultProcessor: evaluates victory conditions and summarizes match stats."""

from typing import List, Optional

from app.schemas.game import BotState, MatchStats, TeamId


class MatchResultProcessor:
    """Checks match end conditions and compiles final statistics."""

    def evaluate(
        self, tick: int, max_ticks: int, bots: List[BotState]
    ) -> Optional[MatchStats]:
        blue_alive = [b for b in bots if b.team == TeamId.BLUE and b.alive]
        red_alive = [b for b in bots if b.team == TeamId.RED and b.alive]

        winner: Optional[str] = None
        loser: Optional[str] = None
        reason = ""

        if not blue_alive and not red_alive:
            winner = "draw"
            loser = None
            reason = "Mutual elimination"
        elif not red_alive:
            winner = "blue"
            loser = "red"
            reason = "Red team eliminated"
        elif not blue_alive:
            winner = "red"
            loser = "blue"
            reason = "Blue team eliminated"
        elif tick >= max_ticks:
            blue_hp = sum(b.hp for b in bots if b.team == TeamId.BLUE)
            red_hp = sum(b.hp for b in bots if b.team == TeamId.RED)
            if blue_hp > red_hp:
                winner, loser = "blue", "red"
                reason = f"Time limit reached ({blue_hp} vs {red_hp} HP)"
            elif red_hp > blue_hp:
                winner, loser = "red", "blue"
                reason = f"Time limit reached ({red_hp} vs {blue_hp} HP)"
            else:
                blue_dmg = sum(b.damage_dealt for b in bots if b.team == TeamId.BLUE)
                red_dmg = sum(b.damage_dealt for b in bots if b.team == TeamId.RED)
                if blue_dmg > red_dmg:
                    winner, loser = "blue", "red"
                    reason = f"Time limit tiebreak by damage ({blue_dmg} vs {red_dmg})"
                elif red_dmg > blue_dmg:
                    winner, loser = "red", "blue"
                    reason = f"Time limit tiebreak by damage ({red_dmg} vs {blue_dmg})"
                else:
                    winner, loser = "draw", None
                    reason = "Time limit draw (equal HP and damage)"

        if winner is None:
            return None

        return MatchStats(
            winner=winner,
            loser=loser,
            reason=reason,
            duration_ticks=tick,
            blue_remaining_hp=sum(b.hp for b in bots if b.team == TeamId.BLUE),
            red_remaining_hp=sum(b.hp for b in bots if b.team == TeamId.RED),
            blue_damage_dealt=sum(b.damage_dealt for b in bots if b.team == TeamId.BLUE),
            red_damage_dealt=sum(b.damage_dealt for b in bots if b.team == TeamId.RED),
            bots=[b.model_copy(deep=True) for b in bots],
        )

