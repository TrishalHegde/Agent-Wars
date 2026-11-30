# Agent Wars — Architectural & Engineering Decisions (`desicions.md`)

This document records the key architectural, technical, game-design, and security decisions made while building the **Agent Wars** playable MVP, along with the rationale for each decision.

---

## 1. Project Structure & Monorepo Layout
- **Decision**: Organize the repository into distinct top-level modules: `frontend/`, `backend/`, `agent-runtime/`, `maps/`, `assets/`, and `tests/`.
- **Why**: Keeps the authoritative game engine (`backend/`), the isolated participant code executor (`agent-runtime/`), shared map data (`maps/`), visual assets (`assets/`), and the React + Phaser + Monaco client (`frontend/`) cleanly separated, matching Section 19 of `AGENT_WARS_MASTER_SPEC.md` and preventing accidental coupling between rendering and simulation.

## 2. Shared JSON Map Definitions as Single Source of Truth
- **Decision**: Store all four playable maps (`open_arena.json`, `ruins.json`, `tactical_arena.json`, `complex_battlefield.json`) in `maps/` using a strict, coordinate-based JSON schema (`id`, `name`, `width`, `height`, `difficulty`, `description`, `tactical_notes`, `terrain`, `obstacles`, `spawns`). Serve these exact JSON definitions from the backend API (`/api/maps`) to the frontend Phaser renderer.
- **Why**: Guarantees zero drift between backend collision/vision calculations and frontend rendering. Neither side hardcodes map layouts or bakes collision into images.

## 3. Isolated Agent Execution Service (`agent-runtime/`)
- **Decision**: Run participant Python code in a dedicated `agent-runtime` HTTP service (port `8001`) rather than inside the FastAPI main backend process (port `8000`). Inside `agent-runtime`, each tick's execution runs in a fresh, short-lived subprocess with:
  - A strict wall-clock timeout (default `0.75s` per tick).
  - Restricted `__builtins__` and an import allowlist (`math`, `random`, `json`, `collections`, `itertools`, `typing`, `dataclasses`, `enum`, `functools`, `heapq`) blocking `os`, `sys`, `subprocess`, `socket`, `pathlib`, `shutil`, `urllib`, `http`, etc.
  - A clean temporary working directory containing only the participant's submitted files (`agent.py`, `strategy.py`, `config.py`).
  - Best-effort OS memory limits where supported (RLIMIT on POSIX; subprocess isolation + timeout on Windows).
- **Why**: Per Section 7 of the spec, participant code must never execute in the main API server process, and we must never claim an in-process `exec()` or plain subprocess is a full OS container sandbox. Separating `agent-runtime` into its own service establishes the exact network boundary needed to later swap the subprocess runner for Docker/Firecracker/gVisor containers without changing the game engine.
- **Remaining Security Requirements for Production**: For untrusted multi-tenant internet deployment, `agent-runtime` should be deployed inside rootless containers (e.g., Docker/gVisor/nsjail) with `--network=none`, read-only rootfs, cgroup CPU/memory caps, and seccomp profiles, since Python-level import/builtin restrictions alone are defense-in-depth and not a kernel-level sandbox.

## 4. Authoritative Fixed-Tick Game Engine & Deterministic Resolution Order
- **Decision**: Implement a fixed-tick simulation in `backend/app/engine/` where each tick resolves deterministically in this exact order:
  1. Tick increment & energy regeneration (`+10` energy per alive bot, capped at `100`) & cooldown decrement.
  2. Active hazard/Astra zone ticks (e.g., Agneyastra fire zones dealing burn damage).
  3. Generate filtered `Observation` per team (enforcing vision radius = `5` tiles and line-of-sight obstacle occlusion).
  4. Query both teams' agents (`TeamAgent.decide(observation)`) concurrently or sequentially with timeout/error handling.
  5. Validate every returned action via `ActionValidator` (invalid actions fall back to `WAIT` and emit structured error logs).
  6. Resolve `DEFEND` stances (reduces incoming damage this tick by `50%`).
  7. Resolve `MOVE` actions (max `2` Manhattan/Chebyshev step validation—using Chebyshev distance `<= 2` with path/tile collision checks against map bounds, obstacles, and other bots).
  8. Resolve `ATTACK` actions (range `3` tiles, `20` base damage, `10` energy cost, `1` tick cooldown, line-of-sight check).
  9. Resolve `USE_ASTRA` actions (`Agneyastra` and `Varunastra` via modular `AstraSystem`).
  10. Process eliminations (`hp <= 0`), update stats, and check win conditions (team eliminated or `max_ticks = 120` reached, breaking ties by total remaining HP, then total damage dealt).
- **Why**: A fixed deterministic resolution order prevents race conditions, makes replays/debugging reproducible, and ensures participant code can never mutate engine state.

## 5. TeamAgent API & Multi-File Workspace
- **Decision**: Support a multi-file workspace (`agent.py`, `strategy.py`, `config.py`, `README.md`) where `agent.py` exposes `TeamAgent` with `decide(self, observation: dict) -> list[dict]` (or a top-level `decide(observation)` function for simplicity). Both patterns are supported by `agent-runtime`.
- **Why**: Matches Section 4.B and Section 7 of the spec, allowing beginners to write simple `decide(observation)` logic while letting advanced players structure helper modules in `strategy.py` and tuning constants in `config.py`.

## 6. Modular Astra Ability Framework
- **Decision**: Build an abstract `AstraAbility` base class in `backend/app/astras/base.py` and register abilities in `AstraSystem`. Implement:
  - **Agneyastra** (`agneyastra`): Range `4`, Energy `35`, Cooldown `4` ticks. Deals `25` immediate burst damage in a 1-tile radius (3x3 area) around target `[x, y]` and creates a `fire` zone lasting `3` ticks that deals `8` burn damage per tick to bots standing in it.
  - **Varunastra** (`varunastra`): Range `4`, Energy `30`, Cooldown `3` ticks. Deals `15` hydro damage in a 1-tile radius (3x3 area), extinguishes any `fire` zones in that area, and applies a `slowed` status for `2` ticks (reducing max movement to `1` tile).
- **Why**: Directly implements Section 12's requirement for Agneyastra, Varunastra, and fire-extinguishing interaction while keeping new Astras pluggable without touching core engine or renderer code.

## 7. Repository Pattern with SQLite for MVP
- **Decision**: Define an abstract `StorageRepository` interface in `backend/app/storage/repository.py` and implement `SQLiteRepository` in `sqlite_repo.py` storing:
  - Workspace files per team (`workspaces` table, keyed by `team_id`, defaulting to `"team_alpha"` for MVP).
  - Immutable agent submissions (`submissions` table with `submission_id`, `team_id`, `version`, `code_snapshot_json`, `validation_status`, `validation_report`, `created_at`).
  - Match summaries (`matches` table).
- **Why**: Meets Section 2 and Section 17 requirements: immutable submission snapshots, version history, no auth required yet, and clean abstraction for future PostgreSQL migration.

## 8. True Top-Down SVG Bot Assets & Phaser 3 Layered Arena
- **Decision**: Author four bespoke, true top-down tactical mech SVGs (`bot_alpha`, `bot_beta`, `bot_gamma`, `bot_delta`) with distinct silhouettes, armor plating, and weapon mounts, parameterized for Blue/Cyan (`#00E5FF` / `#2563EB`) and Red/Orange (`#FF5722` / `#DC2626`) team variants. Load them as crisp textures in Phaser 3 with smooth rotation, HP/energy bars, vision radius overlays, attack beams, and Astra particle/zone effects.
- **Why**: Section 9 explicitly forbids circles with text labels or human/side-view sprites, and recommends clean custom SVG-based top-down robot designs when external sprite sheets aren't provided.

## 9. Visual Identity & Agent Studio Layout
- **Decision**: Use a dark industrial tactical UI (`#0B0F14` charcoal, `#111827` deep slate, `#1F2937` metallic borders, `#06B6D4` electric cyan, `#F97316` tactical orange, `#EF4444` alert red, `#10B981` limited status green) with sharp/minimal corner radii (`2px`–`4px`), monospace telemetry fonts, and a 4-zone Agent Studio:
  - Top command bar (Map selector, Opponent selector, Run Test, Pause/Resume, Stop, Reset, Speed `0.5x/1x/2x/4x`, Save, Submit Agent).
  - Left File Explorer (`agent.py`, `strategy.py`, `config.py`, `README.md`) + Submission History drawer/tab.
  - Center Monaco Editor (Python syntax, error markers, Ctrl+S save, Reset to starter).
  - Right Live Phaser 3 Battle Arena + Team HUD + Bottom Console/Logs/Combat Feed/Match Results tabs.
- **Why**: Prioritizes the playable platform and developer-combat experience over decorative SaaS elements, fulfilling Sections 3, 4, 13, 15, and 16.

## 10. Isolated Mode (`python -I`) & Vite Dev Proxy
- **Decision**: Launch participant subprocesses with `python -I` (ignoring user-site packages and `PYTHONPATH`), explicitly inserting `os.getcwd()` (the temporary agent workspace) into `sys.path` inside the harness *before* installing the import/builtin restriction hook. Route frontend `/api`, `/assets`, and `/ws` requests through Vite's dev proxy (`frontend/vite.config.ts`) to FastAPI `:8000`.
- **Why**: Ensures participant code can import its own `strategy.py` and `config.py` in the temporary workspace while remaining isolated from host user-site packages and environment variables, and avoids CORS/port friction in the browser.

## 11. Gameplay Balance Revision: One-Time Astras, Normal Combat Priority & Spectator Speed
- **One-Use-Per-Bot-Per-Match Astra**:
  - **Decision**: Added authoritative `astra_available: bool = True` and `astra_used: Optional[str] = None` fields to `BotState` (`backend/app/schemas/game.py`) and `FriendlyBotObservation` (`backend/app/schemas/agent.py`). `ActionValidator` rejects any `USE_ASTRA` when `astra_available` is `False`, `AstraSystem.cast()` permanently sets `astra_available = False` and emits a combat log entry (`"<bot_id> consumed <Astra>. Astra permanently unavailable for this match."`), and `BotController.begin_tick()` never resets it.
  - **Why**: Prevents Astras from being spammed on cooldown as ordinary attacks, turning them into strategic once-per-match ultimates while keeping normal `ATTACK` as the primary combat mechanic.
- **Configurable `AstraPolicy` & Normal-Attack Priority in Baseline AI**:
  - **Decision**: Separated `evaluate_astra_opportunity(...)` with `AstraPolicy` (`enabled`, `min_enemies_in_area=2`, `kill_shot_hp_threshold=25`, `extinguish_fire_on_self=True`) from normal combat in `backend/app/agents/baseline_ai.py`. Normal `ATTACK` is prioritized whenever a visible enemy is in range and line-of-sight, and `Vanguard AI` (`baseline_aggressive`) disables Astra usage (`AstraPolicy(enabled=False)`).
  - **Why**: Ensures AI opponents fight primarily with normal weapons, coordinate targets, and conserve their one-time Astra for clustered enemies, kill-shots, or extinguishing fire.
- **Spectator Playback Speed (800ms Base Tick)**:
  - **Decision**: Changed `TICK_INTERVAL_SECONDS` in `backend/app/config.py` from `0.5` to `0.8` (so `1x = 800ms`, `2x = 400ms`, `4x = 200ms`, `0.5x = 1600ms`) and scaled Phaser movement tweens in `BattleArenaScene.ts` accordingly.
  - **Why**: Makes tactical movement, attacks, and Astra events comfortable to observe without altering deterministic simulation state, damage, cooldowns, or outcomes.

## 12. Dual Custom-Agent Testing Mode (Blue Custom vs Red Custom)
- **Independent Team Workspaces (`team_blue` & `team_red`)**:
  - **Decision**: Keyed workspaces and submissions in SQLite by `"team_blue"` and `"team_red"`, with automatic one-time migration from legacy `"team_alpha"` into `"team_blue"` in `SQLiteRepository.get_workspace()`.
  - **Why**: Preserves existing user code in `"team_alpha"` while giving Blue and Red completely isolated `agent.py`, `strategy.py`, `config.py`, `README.md`, and submission histories.
- **Pre-Match Validation & No Silent Fallback**:
  - **Decision**: Added `custom_red` ("Red Custom Agent (Dual Studio)") to `/api/opponents` and extended `StartMatchRequest` with `red_team_id` and `red_files`. `GameManager.start_match()` validates Blue's code—and Red's code when `opponent_id == "custom_red"`—via `AgentRuntimeClient.validate()` *before* creating the match or persisting workspace overwrites in `POST /api/matches`, returning HTTP 400 on failure.
  - **Why**: Prevents invalid custom code from silently falling back to a baseline AI or clobbering a valid saved workspace, and surfaces clear syntax/interface errors before match launch.
- **Independent Subprocess Execution per Team**:
  - **Decision**: In `custom_red` mode, both `blue_fn` and `red_fn` invoke `AgentRuntimeClient.decide()` with their own team's code snapshot and filtered `Observation`.
  - **Why**: Guarantees each team runs in an isolated subprocess, receives only its own vision-filtered observation, and cannot crash the match or read the opposing team's workspace.

## 13. Participant Code Isolation, Starter SDK & Competition Documentation
- **Backend & Storage Allowlist (`ALLOWED_PARTICIPANT_FILES`)**:
  - **Decision**: Defined `ALLOWED_PARTICIPANT_FILES = frozenset({"agent.py", "strategy.py", "config.py", "INSTRUCTIONS.md"})` in `backend/app/config.py`, and enforced it in `SQLiteRepository.save_workspace()`, `SQLiteRepository.get_workspace()`, and `GET /api/workspace/{team_id}` in `backend/app/api/routes.py`.
  - **Why**: Prevents engine source files, path-traversal keys, or unauthorized files from being injected into, stored in, or read from participant workspaces or submission snapshots. Isolation is enforced at the backend/storage layer rather than merely hiding files in the UI.
- **Starter SDK & `INSTRUCTIONS.md`**:
  - **Decision**: Rewrote `backend/app/agents/starter_agent.py` to provide a clean, working `TeamAgent` in `agent.py`, documented helper functions in `strategy.py` (`chebyshev_distance`, `find_nearest_enemy`, `find_lowest_hp_enemy`, `should_use_astra`, `step_toward_bfs`, `is_in_attack_range`, `get_enemies_near`), participant-only tunable constants in `config.py` (`ENGAGE_RANGE`, `RETREAT_HP_THRESHOLD`, `PREFER_FOCUS_FIRE`, `ASTRA_CLUSTER_MIN`, `ASTRA_KILL_HP_THRESHOLD`), and comprehensive documentation in `INSTRUCTIONS.md` (replacing `README.md`), sorted last in `frontend/src/studio/FileExplorer.tsx`.
  - **Why**: Gives participants an immediately runnable baseline that demonstrates the exact observation/action contract, Chebyshev grid movement, obstacle-aware BFS pathfinding, normal combat priority, and one-time Astra checks without exposing engine internals.
- **Runtime Sandbox Security Limitations (Honest Assessment)**:
  - **Decision**: Kept the `python -I` + restricted-builtins + blocked-modules subprocess runner in `agent-runtime/runner.py` for local MVP/controlled development testing, and explicitly documented its limitations.
  - **Why**: Python-level import hooks, `python -I`, and restricted `builtins` do **not** constitute a hardened security boundary against determined untrusted code (e.g., object-introspection gadgets via `__subclasses__()` or OS-level resource exhaustion). Before public competition deployment, execution must be moved into OS/container isolation (e.g., Docker/gVisor/Firecracker with cgroups, seccomp, read-only rootfs, and `--network=none`).

## 14. Strategy-Only 3-File Participant Workspace & Runtime Allowlist Hardening
- **Removed `config.py` from Participant Exposure**:
  - **Decision**: Reduced `ALLOWED_PARTICIPANT_FILES` in `backend/app/config.py` to `frozenset({"agent.py", "strategy.py", "INSTRUCTIONS.md"})`, removed `config.py` from `get_starter_files()` and `frontend/src/studio/FileExplorer.tsx`, and moved participant-tunable strategy parameters (`ENGAGE_RANGE`, `RETREAT_HP_THRESHOLD`, `PREFER_FOCUS_FIRE`, `ASTRA_CLUSTER_MIN`, `ASTRA_KILL_HP_THRESHOLD`) into `strategy.py`.
  - **Why**: Keeps the participant workspace minimal and focused purely on strategy (`agent.py` entry point, `strategy.py` tactical hooks + parameters, `INSTRUCTIONS.md` documentation), while automatically migrating legacy `README.md`/`config.py` workspaces in `SQLiteRepository._migrate_legacy_files()`.
- **Strategy-Layer Separation & Runtime File Whitelist**:
  - **Decision**: Replaced engine-style BFS in starter `strategy.py` with clean participant-facing strategy hooks (`select_target`, `should_use_astra`, `choose_movement`, `choose_action`, `coordinate_team`) that respect visible obstacles, bot occupancy, `max_step`, and intermediate tile clearance without exposing internal engine pathfinding. Hardened `agent-runtime/runner.py` `_sanitize_files()` with `ALLOWED_RUNTIME_PY_FILES = frozenset({"agent.py", "strategy.py"})`.
  - **Why**: Ensures participants program *how* their bots make decisions from observations without seeing or depending on internal engine mechanics, and prevents arbitrary `.py` filenames from being written to or executed by the runtime.

## 15. Self-Contained `agent.py` Workspace, Deterministic Seeds, Testing Lab & Match Statistics
- **2-File Official Starter (`agent.py` + `INSTRUCTIONS.md`)**:
  - **Decision**: Removed `strategy.py` from `get_starter_files()` in `backend/app/agents/starter_agent.py` and inlined a clean, readable starter `TeamAgent` directly in `agent.py`. Kept `strategy.py` optional in `ALLOWED_PARTICIPANT_FILES` and allowed safe optional `.py` modules in `agent-runtime/runner.py` (`SAFE_FILENAME_RE`).
  - **Why**: Participants should not be forced into a predefined `strategy.py` framework; `agent.py` is self-contained and participants remain free to organize their code however they choose.
- **Deterministic Match Seeds**:
  - **Decision**: Added `seed: Optional[int]` to `StartMatchRequest`, `MatchState`, `MatchController`, and `GameManager.start_match()`, seeding Python's `random` module at match initialization (and auto-generating a seed when omitted).
  - **Why**: Enables reproducible match replays and fair A/B testing across identical seeds, maps, and agent versions. Note: if a participant agent uses unseeded external randomness inside its own isolated subprocess, that agent-local randomness is independent of the engine seed.
- **Non-Blocking Strategy Testing Lab & Match Statistics**:
  - **Decision**: Added `POST /api/batch-matches`, `GET /api/batch-matches/{batch_id}`, and `GET /api/stats/{team_id}` backed by `GameManager.start_batch()` / `run_batch()` and `SQLiteRepository.get_team_stats()`, plus `TestingLabModal.tsx` with progress polling and per-match/per-bot inspection.
  - **Why**: Lets participants test strategies across 1–50 matches against Sentinel, Vanguard, or Custom Red (using current workspaces or immutable submissions) without freezing the UI.
- **Runtime Isolation Audit (Honest Security Assessment)**:
  - **Decision**: Stripped host environment variables (`env` in `agent-runtime/runner.py` passes only `PYTHONNOUSERSITE`, `PYTHONDONTWRITEBYTECODE`, `PYTHONPATH=tmp_path`, and `SYSTEMROOT` on Windows) and added POSIX `RLIMIT_AS` / `RLIMIT_CPU` guards where available.
  - **Why**: Prevents accidental host secret/env-var leakage in development mode, while explicitly recognizing that `python -I` + restricted builtins are **not** a production-hardened sandbox against determined untrusted code (public deployment requires OS/container isolation such as Docker/gVisor/Firecracker with `--network=none`, read-only rootfs, and cgroups).

## 16. Battlefield Expansion (~40x40), Lightweight 2.5D Phaser Arena, Cinematic Astras & Minimap
- **Expanded Tactical Maps (`maps/*.json`)**:
  - **Decision**: Redesigned all four maps to 38×38 (`open_arena`), 40×40 (`ruins`, `tactical_arena`), and 44×44 (`complex_battlefield`), each with 4 mirrored spawn candidates per team and seed-based pairwise spawn selection in `BotController.spawn_teams()`.
  - **Why**: Provides distinct tactical lanes, chokepoints, flanking routes, and LoS-blocking vs movement-only cover without hardcoding map-specific rules in the engine.
- **Lightweight 2.5D Phaser Arena & Camera (`BattleArenaScene.ts`, `PhaserArena.tsx`)**:
  - **Decision**: Kept Phaser 2D grid rendering with a fixed `WORLD_TILE_SIZE = 28`, drag-to-pan, wheel/button zoom (`0.35x`–`1.85x`), camera bounds, auto-follow on major combat events, drop shadows, extruded 2.5D obstacle lips, and bounded auto-destroyed particle/projectile tweens.
  - **Why**: Delivers depth, readability, and non-blocking cinematic Agneyastra/Varunastra sequences without migrating to a heavy 3D engine or delaying simulation ticks.
- **Visibility-Respecting Minimap & Event Hierarchy (`ArenaMinimap.tsx`, `MatchState.visible_enemy_ids`)**:
  - **Decision**: Added `visible_enemy_ids` (computed by `VisionSystem.get_visible_enemies(TeamId.BLUE, ...)`), `event_code`, and `severity` to `MatchState`/`CombatEvent`, driving hierarchical announcements (`AGNEYASTRA UNLEASHED`, `VARUNASTRA RELEASED`, eliminations, victory/defeat) and ensuring the minimap never reveals hidden enemies.
  - **Why**: Keeps the backend authoritative for visibility and combat outcomes while giving spectators an engaging, fair overview of large arenas.

## 17. Complete Modular 10-Astra Arsenal, Pre-Match Selection & World/Status Systems
- **Central Astra Registry (`backend/app/astras/registry.py`)**:
  - **Decision**: Defined all 10 finalized Astras (`agneyastra`, `varunastra`, `mohanastra`, `vayavyastra`, `nagapasha`, `brahmadanda`, `manavastra`, `bhaumastra`, `praswapastra`, `brahmastra`, excluding `jyotishka`) in `ASTRA_REGISTRY` as the single source of truth, exposed via `GET /api/astras` and `Observation.equipped_astra`.
  - **Why**: Eliminates duplicated Astra metadata across frontend, lobby, engine, and observations, and allows adding new Astras by registering a new definition + `AstraAbility` subclass.
- **Modular Handlers, Status Effects & World Effects**:
  - **Decision**: Implemented each Astra in its own module (`agneyastra.py`, `varunastra.py`, `mohanastra.py`, `vayavyastra.py`, `nagapasha.py`, `brahmadanda.py`, `manavastra.py`, `bhaumastra.py`, `praswapastra.py`, `brahmastra.py`) dispatched by `AstraSystem`, backed by shared `apply_damage_with_status()` (shield absorption + sleep wake-up), `BotController.begin_tick()` status expiration, and `AstraSystem.tick_world_effects()` for fire zones, `EarthWall`s, `PendingExplosion`s, and `IllusionDecoy`s.
  - **Why**: Keeps gameplay authoritative and decoupled from rendering while enforcing equipped Astra selection, energy/range/target validation, and status restrictions server-side.

## 18. Backend-Enforced Basic Movement Constraints & Organizer Rules
- **Centralized Enforcement & Atomic Execution**:
  - **Decision**: Added `MovementRulesConfig` (`base_move_range`, `slowed_move_range`, `distance_metric`, `allow_occupied_tile`, `enforce_status_restrictions`) and standardized rejection codes (`OUT_OF_BOUNDS`, `EXCEEDS_MOVEMENT_RANGE`, `OCCUPIED`, `OBSTACLE`, `INVALID_TARGET`, `INVALID_ACTION`, `BOT_NOT_ALIVE`, `BOT_NOT_AUTHORIZED`, `IMMOBILIZED`, `ASLEEP`) in `ActionValidator`, with defense-in-depth atomic checks in `MovementSystem.execute_moves()`.
  - **Why**: Guarantees identical, tamper-proof movement enforcement for both teams without ever auto-routing around obstacles; obstacle navigation remains strictly the participant strategy's responsibility.
- **Structured Movement Feedback in Observation**:
  - **Decision**: Added `move_allowance` and `last_move_result` (`MovementFeedback`) to `FriendlyBotObservation`, plus `MovementRulesModal.tsx` in Agent Studio (without exposing obstacle pathfinding as an organizer option).
  - **Why**: Gives team strategies immediate, actionable feedback when a `MOVE` fails while keeping the existing action schema and gameplay intact.




