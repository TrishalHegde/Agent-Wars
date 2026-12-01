"""GameManager: coordinates active matches, map loading, and agent dispatch."""

import asyncio
import random
import uuid
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket

from app.agents.baseline_ai import get_baseline_ai, list_opponents
from app.agents.runtime_client import AgentRuntimeClient
from app.astras.system import AstraSystem
from app.config import TICK_INTERVAL_SECONDS
from app.engine.match_controller import AgentDecisionFn, MatchController
from app.maps.loader import MapLoader
from app.schemas.agent import Observation
from app.schemas.game import MatchState, MovementRulesConfig, TeamId
from app.storage.repository import StorageRepository


class GameManager:
    """Top-level orchestrator for maps, matches, and live WebSocket broadcasts."""

    def __init__(self, repo: StorageRepository) -> None:
        self.repo = repo
        self.map_loader = MapLoader()
        self.astra_system = AstraSystem()
        self.runtime_client = AgentRuntimeClient()
        self.matches: Dict[str, MatchController] = {}
        self.tasks: Dict[str, asyncio.Task] = {}
        self.match_locks: Dict[str, asyncio.Lock] = {}
        self.subscribers: Dict[str, Set[WebSocket]] = {}
        self.match_team_ids: Dict[str, str] = {}  # match_id -> blue team_id
        self.batches: Dict[str, Dict[str, Any]] = {}  # batch_id -> batch state

    def list_maps(self):
        return self.map_loader.list_maps()

    def list_opponents(self):
        return list_opponents()

    async def start_match(
        self,
        team_id: str,
        map_id: str,
        opponent_id: str,
        speed: float = 1.0,
        files: Optional[Dict[str, str]] = None,
        red_team_id: str = "team_red",
        red_files: Optional[Dict[str, str]] = None,
        seed: Optional[int] = None,
        blue_astra: str = "agneyastra",
        red_astra: str = "agneyastra",
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> MatchState:
        if not self.astra_system.is_valid_astra(blue_astra):
            raise ValueError(f"Invalid Blue Astra selection: '{blue_astra}'")
        if not self.astra_system.is_valid_astra(red_astra):
            raise ValueError(f"Invalid Red Astra selection: '{red_astra}'")
        game_map = self.map_loader.get_map(map_id)
        blue_code = files if files is not None else self.repo.get_workspace(team_id)

        blue_valid, blue_errs = await self.runtime_client.validate(blue_code)
        if not blue_valid:
            raise ValueError(f"Blue Team Agent validation failed: {'; '.join(blue_errs)}")

        async def blue_fn(team: TeamId, obs: Observation):
            return await self.runtime_client.decide(blue_code, obs.model_dump())

        if opponent_id == "custom_red":
            red_code = (
                red_files if red_files is not None else self.repo.get_workspace(red_team_id)
            )
            red_valid, red_errs = await self.runtime_client.validate(red_code)
            if not red_valid:
                raise ValueError(f"Red Team Agent validation failed: {'; '.join(red_errs)}")

            async def red_fn(team: TeamId, obs: Observation):
                return await self.runtime_client.decide(red_code, obs.model_dump())
        else:
            opponent_ai = get_baseline_ai(opponent_id)

            async def red_fn(team: TeamId, obs: Observation):
                actions = opponent_ai.decide(obs.model_dump())
                return actions, [], []

        match_id = f"match_{uuid.uuid4().hex[:10]}"

        controller = MatchController(
            match_id=match_id,
            game_map=game_map,
            opponent_id=opponent_id,
            blue_agent_fn=blue_fn,
            red_agent_fn=red_fn,
            astra_system=self.astra_system,
            speed=max(0.25, min(4.0, speed)),
            seed=seed,
            blue_astra=blue_astra,
            red_astra=red_astra,
            movement_rules=movement_rules,
        )
        self.matches[match_id] = controller
        self.match_locks[match_id] = asyncio.Lock()
        self.subscribers[match_id] = set()
        self.match_team_ids[match_id] = team_id
        self.tasks[match_id] = asyncio.create_task(self._run_loop(match_id))
        return controller.state

    async def _finalize_managed_match(self, match_id: str, controller: MatchController) -> None:
        """Persist completion state, update player ratings once, and advance tournament brackets."""
        if not hasattr(self.repo, "get_managed_match"):
            return
        managed = self.repo.get_managed_match(match_id)
        if not managed:
            return
        res = controller.state.results
        winner = (res.winner or "draw") if res else None
        reason = res.reason if res else "Match ended"
        duration = res.duration_ticks if res else controller.state.tick
        final_status = "completed" if controller.state.status == "completed" else controller.state.status

        self.repo.update_managed_match(
            match_id=match_id,
            status=final_status,
            winner=winner,
            reason=reason,
            duration_ticks=duration,
            state_snapshot=controller.state.model_dump(),
        )

        if res and self.repo.claim_match_stats_once(match_id):
            is_draw = winner == "draw"
            blue_uid = managed["blue_user_id"]
            red_uid = managed["red_user_id"]
            if blue_uid and not blue_uid.startswith("team_"):
                self.repo.update_user_match_stats(
                    blue_uid, won=(winner == "blue"), is_draw=is_draw
                )
                self.repo.add_notification(
                    blue_uid,
                    "match",
                    f"Match Result: {winner.upper() if winner else 'ENDED'}",
                    f"Your match vs {managed['red_username']} on {managed['map_id']} ended ({reason}).",
                )
            if red_uid and not red_uid.startswith("team_"):
                self.repo.update_user_match_stats(
                    red_uid, won=(winner == "red"), is_draw=is_draw
                )
                self.repo.add_notification(
                    red_uid,
                    "match",
                    f"Match Result: {winner.upper() if winner else 'ENDED'}",
                    f"Your match vs {managed['blue_username']} on {managed['map_id']} ended ({reason}).",
                )

            # Advance tournament fixture if part of a bracket (handle draw by higher damage or blue seed)
            if managed.get("tournament_id") and managed.get("fixture_id"):
                win_side = winner
                if win_side not in ("blue", "red"):
                    win_side = (
                        "blue"
                        if res.blue_damage_dealt >= res.red_damage_dealt
                        else "red"
                    )
                win_uid = blue_uid if win_side == "blue" else red_uid
                self.repo.advance_tournament_winner(
                    tournament_id=managed["tournament_id"],
                    fixture_id=managed["fixture_id"],
                    winner_user_id=win_uid,
                    winner_side=win_side,
                    resolution_note=f"Completed in {duration} ticks ({reason})",
                )

    async def _run_loop(self, match_id: str) -> None:
        controller = self.matches.get(match_id)
        if not controller:
            return
        lock = self.match_locks.setdefault(match_id, asyncio.Lock())
        try:
            await self._broadcast(match_id, controller.state)
            while controller.state.status in ("running", "paused"):
                if controller.state.status == "paused":
                    await asyncio.sleep(0.1)
                    continue
                async with lock:
                    if controller.state.status != "running":
                        continue
                    await controller.step()
                await self._broadcast(match_id, controller.state)
                if controller.state.status != "running":
                    break
                delay = TICK_INTERVAL_SECONDS / max(0.25, controller.state.speed)
                await asyncio.sleep(delay)

            if controller.state.results is not None:
                self.repo.save_match_result(
                    match_id=match_id,
                    map_id=controller.state.map_id,
                    opponent_id=controller.state.opponent_id,
                    winner=controller.state.results.winner or "draw",
                    duration_ticks=controller.state.results.duration_ticks,
                    summary=controller.state.results.model_dump(),
                    team_id=self.match_team_ids.get(match_id, "team_blue"),
                )
            await self._finalize_managed_match(match_id, controller)
        except asyncio.CancelledError:
            if hasattr(self.repo, "get_managed_match") and self.repo.get_managed_match(match_id):
                self.repo.update_managed_match(
                    match_id=match_id,
                    status=controller.state.status,
                    duration_ticks=controller.state.tick,
                    state_snapshot=controller.state.model_dump(),
                )
        except Exception as exc:
            controller.state.status = "error"
            controller.state.errors.append(f"Engine error: {exc}")
            await self._broadcast(match_id, controller.state)
            if hasattr(self.repo, "get_managed_match") and self.repo.get_managed_match(match_id):
                self.repo.update_managed_match(
                    match_id=match_id,
                    status="failed",
                    reason=str(exc),
                    duration_ticks=controller.state.tick,
                    state_snapshot=controller.state.model_dump(),
                )

    async def control_match(
        self, match_id: str, action: str, speed: Optional[float] = None
    ) -> MatchState:
        controller = self.matches.get(match_id)
        if not controller:
            raise KeyError(f"Match '{match_id}' not found")

        if action == "pause" and controller.state.status == "running":
            controller.state.status = "paused"
            if hasattr(self.repo, "get_managed_match") and self.repo.get_managed_match(match_id):
                self.repo.update_managed_match(match_id, status="paused")
        elif action == "resume" and controller.state.status == "paused":
            controller.state.status = "running"
            if hasattr(self.repo, "get_managed_match") and self.repo.get_managed_match(match_id):
                self.repo.update_managed_match(match_id, status="running")
        elif action == "stop" and controller.state.status in ("running", "paused"):
            controller.state.status = "stopped"
            task = self.tasks.get(match_id)
            if task and not task.done():
                task.cancel()
            if hasattr(self.repo, "get_managed_match") and self.repo.get_managed_match(match_id):
                self.repo.update_managed_match(match_id, status="cancelled", reason="Stopped by operator")
        elif action == "speed" and speed is not None:
            controller.state.speed = max(0.25, min(4.0, speed))

        await self._broadcast(match_id, controller.state)
        return controller.state

    def get_match(self, match_id: str) -> MatchState:
        controller = self.matches.get(match_id)
        if controller:
            return controller.state
        # Fallback to persisted state snapshot in DB if server restarted
        if hasattr(self.repo, "get_managed_match"):
            rec = self.repo.get_managed_match(match_id)
            if rec and rec.get("state_snapshot_json"):
                import json
                return MatchState(**json.loads(rec["state_snapshot_json"]))
        raise KeyError(f"Match '{match_id}' not found")

    async def subscribe(self, match_id: str, ws: WebSocket) -> None:
        self.subscribers.setdefault(match_id, set()).add(ws)
        controller = self.matches.get(match_id)
        if controller:
            await ws.send_json(controller.state.model_dump())

    def unsubscribe(self, match_id: str, ws: WebSocket) -> None:
        if match_id in self.subscribers:
            self.subscribers[match_id].discard(ws)

    async def _broadcast(self, match_id: str, state: MatchState) -> None:
        sockets = list(self.subscribers.get(match_id, set()))
        if not sockets:
            return
        payload = state.model_dump()
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                self.unsubscribe(match_id, ws)

    # ------------------------------------------------------------------
    # Phase 6: Batch match runner (non-blocking + sync helper)
    # ------------------------------------------------------------------

    def _resolve_agent_code(
        self,
        team_id: str,
        files: Optional[Dict[str, str]] = None,
        submission_id: Optional[str] = None,
    ) -> Dict[str, str]:
        if files is not None:
            return files
        if submission_id:
            subs = self.repo.list_submissions(team_id)
            for s in subs:
                if s.submission_id == submission_id:
                    return s.code_snapshot
            raise KeyError(f"Submission '{submission_id}' not found for team '{team_id}'")
        return self.repo.get_workspace(team_id)

    async def start_batch(
        self,
        team_id: str,
        opponent_id: str,
        map_id: str,
        num_matches: int,
        seed_start: Optional[int] = None,
        files: Optional[Dict[str, str]] = None,
        red_team_id: str = "team_red",
        red_files: Optional[Dict[str, str]] = None,
        blue_submission_id: Optional[str] = None,
        red_submission_id: Optional[str] = None,
        blue_astra: str = "agneyastra",
        red_astra: str = "agneyastra",
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> Dict[str, Any]:
        """Validate agents, register a batch job, and run it in the background."""
        if not self.astra_system.is_valid_astra(blue_astra):
            raise ValueError(f"Invalid Blue Astra selection: '{blue_astra}'")
        if not self.astra_system.is_valid_astra(red_astra):
            raise ValueError(f"Invalid Red Astra selection: '{red_astra}'")
        # Verify map exists
        self.map_loader.get_map(map_id)

        blue_code = self._resolve_agent_code(team_id, files, blue_submission_id)
        blue_valid, blue_errs = await self.runtime_client.validate(blue_code)
        if not blue_valid:
            raise ValueError(f"Blue Team validation failed: {'; '.join(blue_errs)}")

        red_code: Optional[Dict[str, str]] = None
        if opponent_id == "custom_red":
            red_code = self._resolve_agent_code(red_team_id, red_files, red_submission_id)
            red_valid, red_errs = await self.runtime_client.validate(red_code)
            if not red_valid:
                raise ValueError(f"Red Team validation failed: {'; '.join(red_errs)}")

        effective_seed_start = (
            seed_start if seed_start is not None else random.randint(0, 2**31 - 1)
        )
        batch_id = f"batch_{uuid.uuid4().hex[:10]}"
        batch_record: Dict[str, Any] = {
            "batch_id": batch_id,
            "team_id": team_id,
            "opponent_id": opponent_id,
            "map_id": map_id,
            "num_matches": num_matches,
            "status": "running",
            "completed": 0,
            "results": [],
            "summary": {
                "total": num_matches,
                "wins": 0,
                "losses": 0,
                "draws": 0,
                "win_rate": 0.0,
                "avg_duration_ticks": 0.0,
                "avg_blue_hp": 0.0,
                "avg_red_hp": 0.0,
                "total_blue_damage": 0,
                "total_red_damage": 0,
                "total_blue_astras": 0,
                "total_red_astras": 0,
                "blue_survival_rate": 0.0,
            },
        }
        self.batches[batch_id] = batch_record
        asyncio.create_task(
            self._execute_batch_task(
                batch_id=batch_id,
                team_id=team_id,
                opponent_id=opponent_id,
                map_id=map_id,
                num_matches=num_matches,
                seed_start=effective_seed_start,
                blue_code=blue_code,
                red_code=red_code,
                blue_astra=blue_astra,
                red_astra=red_astra,
                movement_rules=movement_rules,
            )
        )
        return batch_record

    def get_batch(self, batch_id: str) -> Dict[str, Any]:
        batch = self.batches.get(batch_id)
        if not batch:
            raise KeyError(f"Batch '{batch_id}' not found")
        return batch

    async def _execute_batch_task(
        self,
        batch_id: str,
        team_id: str,
        opponent_id: str,
        map_id: str,
        num_matches: int,
        seed_start: int,
        blue_code: Dict[str, str],
        red_code: Optional[Dict[str, str]],
        blue_astra: str = "agneyastra",
        red_astra: str = "agneyastra",
        movement_rules: Optional[MovementRulesConfig] = None,
    ) -> None:
        batch = self.batches[batch_id]
        try:
            await self.run_batch(
                team_id=team_id,
                opponent_id=opponent_id,
                map_id=map_id,
                num_matches=num_matches,
                seed_start=seed_start,
                files=blue_code,
                red_files=red_code,
                blue_astra=blue_astra,
                red_astra=red_astra,
                movement_rules=movement_rules,
                _progress_target=batch,
            )
            batch["status"] = "completed"
        except Exception as exc:
            batch["status"] = "error"
            batch["summary"]["error"] = str(exc)

    async def run_batch(
        self,
        team_id: str,
        opponent_id: str,
        map_id: str,
        num_matches: int,
        seed_start: Optional[int],
        files: Optional[Dict[str, str]] = None,
        red_team_id: str = "team_red",
        red_files: Optional[Dict[str, str]] = None,
        blue_astra: str = "agneyastra",
        red_astra: str = "agneyastra",
        movement_rules: Optional[MovementRulesConfig] = None,
        _progress_target: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Run num_matches sequentially and return aggregated results."""
        from app.agents.baseline_ai import get_baseline_ai
        from app.schemas.agent import Observation
        from app.engine.match_controller import MatchController

        effective_seed_start = seed_start if seed_start is not None else random.randint(0, 2**31 - 1)

        blue_code = files if files is not None else self.repo.get_workspace(team_id)
        blue_valid, blue_errs = await self.runtime_client.validate(blue_code)
        if not blue_valid:
            raise ValueError(f"Blue Team validation failed: {'; '.join(blue_errs)}")

        red_code: Optional[Dict[str, str]] = None
        if opponent_id == "custom_red":
            red_code = red_files if red_files is not None else self.repo.get_workspace(red_team_id)
            red_valid, red_errs = await self.runtime_client.validate(red_code)
            if not red_valid:
                raise ValueError(f"Red Team validation failed: {'; '.join(red_errs)}")

        results: List[Dict[str, Any]] = []
        wins = draws = losses = 0
        total_blue_dmg = total_red_dmg = 0
        total_blue_astras = total_red_astras = 0
        total_blue_alive = total_blue_bots = 0

        for i in range(num_matches):
            match_seed = effective_seed_start + i
            game_map = self.map_loader.get_map(map_id)

            async def blue_fn(team: TeamId, obs: Observation, _c=blue_code):
                return await self.runtime_client.decide(_c, obs.model_dump())

            if opponent_id == "custom_red" and red_code is not None:
                async def red_fn(team: TeamId, obs: Observation, _c=red_code):
                    return await self.runtime_client.decide(_c, obs.model_dump())
            else:
                opponent_ai = get_baseline_ai(opponent_id)
                async def red_fn(team: TeamId, obs: Observation, _ai=opponent_ai):
                    return _ai.decide(obs.model_dump()), [], []

            match_id = f"batch_{uuid.uuid4().hex[:8]}"
            controller = MatchController(
                match_id=match_id,
                game_map=game_map,
                opponent_id=opponent_id,
                blue_agent_fn=blue_fn,
                red_agent_fn=red_fn,
                astra_system=self.astra_system,
                speed=4.0,
                seed=match_seed,
                blue_astra=blue_astra,
                red_astra=red_astra,
                movement_rules=movement_rules,
            )

            try:
                while controller.state.status == "running":
                    await controller.step()
            except Exception as exc:
                entry = {
                    "match_index": i,
                    "seed": match_seed,
                    "winner": None,
                    "duration_ticks": controller.state.tick,
                    "blue_hp": 0,
                    "red_hp": 0,
                    "blue_damage_dealt": 0,
                    "red_damage_dealt": 0,
                    "blue_astras_used": 0,
                    "red_astras_used": 0,
                    "bots": [],
                    "error": str(exc),
                }
                results.append(entry)
                if _progress_target is not None:
                    _progress_target["results"] = list(results)
                    _progress_target["completed"] = len(results)
                continue

            r = controller.state.results
            winner = r.winner if r else None
            blue_hp = r.blue_remaining_hp if r else 0
            red_hp = r.red_remaining_hp if r else 0
            blue_dmg = r.blue_damage_dealt if r else 0
            red_dmg = r.red_damage_dealt if r else 0
            duration = r.duration_ticks if r else controller.state.tick
            bots_list = r.bots if r else controller.state.bots

            b_astras = sum(b.astras_used for b in bots_list if b.team == TeamId.BLUE)
            r_astras = sum(b.astras_used for b in bots_list if b.team == TeamId.RED)
            b_alive = sum(1 for b in bots_list if b.team == TeamId.BLUE and b.alive)
            b_total = sum(1 for b in bots_list if b.team == TeamId.BLUE)

            total_blue_dmg += blue_dmg
            total_red_dmg += red_dmg
            total_blue_astras += b_astras
            total_red_astras += r_astras
            total_blue_alive += b_alive
            total_blue_bots += b_total

            if winner == "blue":
                wins += 1
            elif winner == "red":
                losses += 1
            else:
                draws += 1

            bot_dicts = [
                {
                    "id": b.id,
                    "team": b.team.value,
                    "hp": b.hp,
                    "alive": b.alive,
                    "damage_dealt": b.damage_dealt,
                    "damage_received": b.damage_received,
                    "actions_executed": b.actions_executed,
                    "invalid_actions": b.invalid_actions,
                    "astras_used": b.astras_used,
                    "astra_used": b.astra_used,
                    "last_action": b.last_action,
                }
                for b in bots_list
            ]

            entry = {
                "match_index": i,
                "seed": match_seed,
                "winner": winner,
                "duration_ticks": duration,
                "blue_hp": blue_hp,
                "red_hp": red_hp,
                "blue_damage_dealt": blue_dmg,
                "red_damage_dealt": red_dmg,
                "blue_astras_used": b_astras,
                "red_astras_used": r_astras,
                "bots": bot_dicts,
                "error": None,
            }
            results.append(entry)

            # Save to match history so TeamStats reflects batch runs too
            if r is not None:
                self.repo.save_match_result(
                    match_id=match_id,
                    map_id=map_id,
                    opponent_id=opponent_id,
                    winner=winner or "draw",
                    duration_ticks=duration,
                    summary=r.model_dump(),
                    team_id=team_id,
                )

            n_done = len(results)
            summary = {
                "total": num_matches,
                "wins": wins,
                "losses": losses,
                "draws": draws,
                "win_rate": round(wins / n_done, 3) if n_done else 0.0,
                "avg_duration_ticks": round(sum(x["duration_ticks"] for x in results) / n_done, 1) if n_done else 0.0,
                "avg_blue_hp": round(sum(x["blue_hp"] for x in results) / n_done, 1) if n_done else 0.0,
                "avg_red_hp": round(sum(x["red_hp"] for x in results) / n_done, 1) if n_done else 0.0,
                "total_blue_damage": total_blue_dmg,
                "total_red_damage": total_red_dmg,
                "total_blue_astras": total_blue_astras,
                "total_red_astras": total_red_astras,
                "blue_survival_rate": round(total_blue_alive / total_blue_bots, 3) if total_blue_bots else 0.0,
            }
            if _progress_target is not None:
                _progress_target["results"] = list(results)
                _progress_target["completed"] = n_done
                _progress_target["summary"] = summary

        n_done = len(results)
        final_summary = {
            "total": num_matches,
            "wins": wins,
            "losses": losses,
            "draws": draws,
            "win_rate": round(wins / num_matches, 3) if num_matches else 0.0,
            "avg_duration_ticks": round(sum(x["duration_ticks"] for x in results) / n_done, 1) if n_done else 0.0,
            "avg_blue_hp": round(sum(x["blue_hp"] for x in results) / n_done, 1) if n_done else 0.0,
            "avg_red_hp": round(sum(x["red_hp"] for x in results) / n_done, 1) if n_done else 0.0,
            "total_blue_damage": total_blue_dmg,
            "total_red_damage": total_red_dmg,
            "total_blue_astras": total_blue_astras,
            "total_red_astras": total_red_astras,
            "blue_survival_rate": round(total_blue_alive / total_blue_bots, 3) if total_blue_bots else 0.0,
        }
        return {"results": results, "summary": final_summary}

    # ------------------------------------------------------------------
    # Phase 7: Team statistics from stored match records
    # ------------------------------------------------------------------

    def get_team_stats(self, team_id: str) -> Dict[str, Any]:
        """Return aggregated stats for a team from the stored match history."""
        return self.repo.get_team_stats(team_id)

