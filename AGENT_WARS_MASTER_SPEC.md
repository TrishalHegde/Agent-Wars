# ANTIGRAVITY MASTER PROMPT: AGENT WARS PLAYABLE MVP

## PROJECT

Build the first functional version of **Agent Wars**, a browser-based AI agent combat game and agent development platform.

This is NOT just a landing page, game mockup, or UI prototype. The primary objective is to create a genuinely playable game where users can write their AI decision-making code inside the website, test it against an opponent in a real arena, observe the behaviour of their bots, debug their agent and submit a version of their agent.

The first version must prioritize:

1. A fully playable game.
2. A functional game engine.
3. Playable maps.
4. Properly designed bots.
5. A browser-based Agent Studio.
6. An integrated testing arena.
7. Agent execution and validation.
8. Agent testing and submission workflow.

The full event website, user authentication, team registration, tournament system, leaderboard, admin portal and additional Astras will be developed later. However, the architecture must be modular and ready to accommodate them.

---

# 1. PRODUCT VISION

Agent Wars is a tactical AI combat arena in which participants program the intelligence of a team of two autonomous bots.

Each team controls two bots through a single TeamAgent.

Participants do not manually control the bots during battles. They write the decision-making logic that determines how their bots move, attack, defend, position themselves, coordinate and use abilities.

The game engine handles all mechanics, physics, validation and execution.

The participants interact with the game through an integrated browser-based programming environment.

The primary participant workflow is:

OPEN AGENT STUDIO → WRITE CODE → SAVE → RUN TEST → WATCH THE BATTLE → ANALYZE → MODIFY STRATEGY → TEST AGAIN → SUBMIT.

The entire workflow must happen inside the website.

Participants must NOT be required to:

- Download the SDK.
- Clone a repository.
- Install Python locally.
- Install dependencies.
- Upload ZIP files.
- Configure their local environment.
- Run the game locally.

---

# 2. TECHNOLOGY STACK

Use the following stack:

### Frontend

- React
- Vite
- TypeScript
- Tailwind CSS
- Phaser 3 for the game rendering
- Monaco Editor for the coding environment
- WebSockets for live match updates

### Backend

- Python
- FastAPI
- Pydantic
- WebSockets
- Modular game engine

### Agent Execution

- Isolated Python agent execution environment.
- Separate agent execution service.
- Time limits.
- Memory limits.
- Restricted filesystem.
- Restricted network access.
- Restricted system access.
- No execution of participant code within the main API server process.

### Storage

For MVP:

- SQLite.

Use modular repository and service abstractions so SQLite can later be replaced with PostgreSQL.

### Map Format

- JSON-based map definitions.
- Map data must be the source of truth.
- Frontend and backend must use the same map definitions or a shared equivalent representation.

---

# 3. DESIGN DIRECTION

The visual identity should feel like a futuristic tactical combat game, not a generic SaaS dashboard.

Design inspiration:

- Tactical strategy games.
- Futuristic robotic combat.
- Sci-fi battlefield interfaces.
- Esports competition interfaces.
- Tactical HUDs.
- Dark industrial interfaces.

### Visual palette

Use a coherent palette:

- Dark charcoal.
- Deep slate.
- Metallic grey.
- Electric cyan.
- Blue.
- Orange.
- Red.
- Limited green for success states.

Avoid:

- Excessive neon.
- Generic gradients everywhere.
- Overly rounded cards.
- Generic SaaS dashboards.
- Excessive glassmorphism.
- Cluttered layouts.
- Emoji-based game graphics.
- Randomly generated UI layouts.

The website must have strong visual hierarchy.

The game arena must be visually distinct from the surrounding development interface.

The interface should look like a real game development and competitive platform.

---

# 4. MVP WEBSITE STRUCTURE

Build the following sections.

## A. Landing Page

Create a polished Agent Wars landing page.

Include:

- Agent Wars logo/title.
- Hero section.
- Tactical arena preview.
- Explanation of how the game works.
- Agent programming concept.
- Bot and Astra introduction.
- Playable map preview.
- Call to action to open the Agent Studio.
- Navigation.

The landing page must not be the main focus of development.

The playable platform is the priority.

## B. Agent Studio

This is the central feature of the MVP.

Build a fully functional integrated coding environment.

Layout should have:

- Left panel: File explorer.
- Center: Monaco code editor.
- Right panel: Playable battlefield.
- Bottom panel: Console, logs, errors and match results.
- Top panel: Run, Reset, Save and Submit controls.

The layout should be adjustable and responsive.

### File explorer

Provide a project structure for the TeamAgent.

Initially, the structure can be:

agent/
    agent.py
    strategy.py
    config.py
    README.md

The exact structure may be refined based on implementation.

### Editor

Use Monaco Editor.

Support:

- Python syntax highlighting.
- Line numbers.
- Editing.
- Indentation.
- Search.
- Multiple files.
- Autosave.
- Manual save.
- Reset to starter code.
- Error highlighting where possible.
- Keyboard shortcuts.
- Code validation.

Participants must only modify the decision-making code.

They must not be able to modify game mechanics.

### Controls

Provide:

- RUN TEST.
- STOP MATCH.
- RESET MATCH.
- SAVE.
- SUBMIT AGENT.
- MAP SELECTION.
- OPPONENT SELECTION.
- MATCH SPEED CONTROL, where permitted.
- CONSOLE.
- RESULTS.

The Run Test button must execute the actual agent code.

It must not merely simulate a fake success state.

---

# 5. GAME ENGINE

Implement a real game engine.

The game engine must be separate from the frontend rendering layer.

The engine is authoritative.

The frontend is only responsible for rendering the game state.

The engine must manage:

- Match initialization.
- Team initialization.
- Bot initialization.
- Bot positions.
- HP.
- Energy.
- Movement.
- Collision.
- Vision.
- Enemy detection.
- Attacks.
- Damage.
- Cooldowns.
- Astra abilities.
- Obstacles.
- Map boundaries.
- Action validation.
- Match progression.
- Match ending.
- Match results.

Use a modular architecture.

Avoid a giant game.py file containing all game logic.

Recommended modules:

- GameManager.
- MatchController.
- BotController.
- ActionValidator.
- ObservationGenerator.
- CombatSystem.
- MovementSystem.
- VisionSystem.
- AstraSystem.
- MapLoader.
- MatchResultProcessor.

Adapt this architecture as necessary.

---

# 6. GAME MECHANICS

Implement a tactical grid-based arena.

Initially, use a grid system with tile-based movement.

The game must have:

- Two opposing teams.
- Two bots per team.
- Four bots in total.
- HP.
- Energy.
- Basic attack.
- Movement.
- Obstacles.
- Vision.
- Enemy detection.
- Cooldowns.
- Astra abilities.
- Match timer.
- Victory conditions.

## Movement

Each bot must have a fixed movement limit.

For the MVP, use a configurable movement limit such as:

- Maximum 2 tiles per movement action.

This must be configurable in game rules.

The engine must validate:

- Maximum movement.
- Map boundaries.
- Collision with obstacles.
- Collision with other bots, according to the defined rules.
- Invalid movement actions.

Do not allow participant code to override these constraints.

## Vision

Implement a vision system.

Bots must not automatically receive information about every enemy on the battlefield.

The observation generator must only provide information permitted by the game's vision rules.

For MVP:

- Use a configurable vision radius.
- Start with a vision radius such as 5 tiles.
- Use a defined distance calculation.
- Account for obstacles if line-of-sight rules are implemented.
- Do not expose enemies outside allowed visibility.

The observation system must be modular enough to support advanced vision rules later.

## Enemy information

The participant agent must receive:

- Visible enemy positions.
- Visible enemy health, if the rules permit it.
- Enemy IDs.
- Relevant information about visible enemies.

Enemies outside visibility must not be exposed.

Optionally maintain last-known enemy positions, but this must be explicitly defined in the observation schema.

## Team communication

A single TeamAgent controls both bots.

The observation should contain information about both friendly bots.

The agent should be able to coordinate the bots.

---

# 7. TEAMAGENT API

Create a clearly defined Python TeamAgent interface.

Participants must write decision-making code that receives observations and returns actions.

Example concept:

```python
def decide(observation):
    actions = []

    # Decide actions for bot 1
    # Decide actions for bot 2

    return actions
```

The actual implementation must define a consistent formal API.

## Observation schema

The observation should include, where permitted:

- Current tick.
- Team identifier.
- Friendly bot states.
- Friendly bot positions.
- Friendly bot HP.
- Friendly bot energy.
- Friendly bot cooldowns.
- Visible enemies.
- Visible enemy positions.
- Visible enemy health.
- Obstacles.
- Map dimensions.
- Available Astra abilities.
- Relevant battlefield information.

Example:

```json
{
  "tick": 42,
  "team_id": "blue",
  "friendly_bots": [
    {
      "id": "bot_1",
      "position": [4, 5],
      "hp": 100,
      "energy": 80
    },
    {
      "id": "bot_2",
      "position": [7, 5],
      "hp": 75,
      "energy": 60
    }
  ],
  "visible_enemies": [
    {
      "id": "enemy_1",
      "position": [10, 6],
      "hp": 85
    }
  ],
  "map": {
    "width": 20,
    "height": 20
  }
}
```

This is illustrative.

Create a properly defined schema and document all fields.

## Action schema

Support an initial set of actions:

- MOVE.
- ATTACK.
- USE_ASTRA.
- DEFEND.
- WAIT.

Define each action's parameters.

The game engine must validate every action.

Invalid actions must not crash the game.

Define how invalid actions are handled.

Possible handling:

- Reject the action.
- Use WAIT as fallback.
- Return a structured error to the agent logs.

Ensure this behaviour is deterministic and documented.

## Agent runtime

The participant code must run in an isolated execution environment.

Do not execute participant Python code directly inside the FastAPI main server process.

Implement a dedicated agent execution service.

The runtime must:

- Receive the code snapshot.
- Receive the observation.
- Execute the TeamAgent.
- Return actions.
- Return logs.
- Return errors.
- Enforce time limits.
- Enforce resource limits.
- Prevent unauthorized system access.
- Prevent network access.
- Prevent access to the main server filesystem.
- Handle crashes and timeouts safely.

If a secure isolated runtime cannot be fully implemented in the first iteration, create the architecture and clearly document the remaining security requirements.

Never pretend an insecure subprocess implementation is a secure sandbox.

---

# 8. BASELINE AI

Create at least one built-in opponent AI.

The participant must be able to test their TeamAgent against this opponent.

The baseline AI must be functional.

It should:

- Detect visible enemies.
- Move towards enemies.
- Attack when possible.
- Avoid unnecessary movement.
- Coordinate its two bots.
- Use abilities when appropriate, if available.
- Avoid invalid actions.

Create a simple but functional baseline.

Later, different baseline opponents can be introduced:

- Aggressive.
- Defensive.
- Tactical.
- Astra-focused.

For MVP, one functional baseline is enough, but the architecture must support more.

---

# 9. BOT DESIGN

Create four visually distinct but consistent robotic combat bot designs.

These bots must have a true top-down perspective.

They must look like tactical combat units in a futuristic battlefield.

Do not use human characters.

Do not use generic circles with labels as the final visual representation.

Do not use side-view or isometric sprites.

The bots must be readable from directly above.

## Bot design direction

Each bot should:

- Have a compact robotic design.
- Have recognizable structural components.
- Have a central body.
- Have visible weapon or tactical components.
- Have distinctive silhouettes.
- Be readable at small game resolutions.
- Maintain consistent proportions.
- Support rotation.
- Support team-color variations.

Team colors:

- Blue/cyan team.
- Red/orange team.

Create four bot variants that differ visually in:

- Silhouette.
- Weapon structure.
- Armor.
- Mechanical details.
- Tactical role appearance.

Do not make the bots look like four unrelated art styles.

All four should belong to the same universe.

## Bot visual states

Create or support:

- Idle.
- Moving.
- Attacking.
- Hit.
- Eliminated.

The initial implementation can use simplified animations, but the architecture should support sprite animation.

Bots should be rotatable.

Use proper sprite assets, generated assets, vector illustrations or carefully designed sprite sheets.

If generating assets through image generation:

- Generate individual bots or sprite sheets.
- Use transparent backgrounds.
- Maintain true top-down perspective.
- Maintain consistent scale.
- Ensure assets are usable in the game.
- Avoid text inside the artwork.
- Do not generate complete maps as flattened images.

If high-quality sprites are unavailable initially, create clean, custom SVG-based top-down robot designs rather than generic placeholders.

The bots should look intentionally designed.

---

# 10. BOT ASSET PIPELINE

Create a clean asset structure.

For example:

assets/
    bots/
        bot_alpha/
        bot_beta/
        bot_gamma/
        bot_delta/
    terrain/
    obstacles/
    effects/
    astras/
    ui/

Create reusable bot rendering components.

The game renderer must be capable of:

- Loading bot assets.
- Rotating bots.
- Rendering HP bars.
- Rendering team colors.
- Rendering movement.
- Rendering hit effects.
- Rendering elimination effects.

Avoid hardcoding assets into individual map or game components.

---

# 11. PLAYABLE MAPS

Create FOUR playable maps for the MVP.

Each map must be genuinely playable.

Do not create four screenshots or four flattened backgrounds.

Maps must be built using modular terrain and obstacle assets.

The maps must use coordinate-based JSON definitions.

Map JSON must contain:

- Map identifier.
- Name.
- Width.
- Height.
- Tile definitions.
- Terrain.
- Obstacle positions.
- Obstacle dimensions.
- Collision properties.
- Spawn positions.
- Team spawn locations.
- Map metadata.
- Optional visual decoration metadata.

The map JSON must be the source of truth.

The frontend renderer and backend game engine must use the same map definition.

## MAP 1: OPEN ARENA

Design:

- Large open battlefield.
- Minimal obstacles.
- Balanced spawn locations.
- Clear visibility.
- Easy to understand.
- Suitable for beginner testing.

Purpose:

- Test movement.
- Test basic attacks.
- Test simple agent strategies.

## MAP 2: RUINS

Design:

- Scattered ruins.
- Pillars.
- Broken structures.
- Small cover sections.
- Strategic hiding areas.
- Multiple routes.

Purpose:

- Test positioning.
- Test vision.
- Test cover.
- Test tactical movement.

## MAP 3: TACTICAL ARENA

Design:

- Multiple chokepoints.
- Cover.
- Small open areas.
- Strategic corridors.
- Different routes.

Purpose:

- Test coordinated movement.
- Test tactical positioning.
- Test attack strategy.

## MAP 4: COMPLEX BATTLEFIELD

Design:

- More complex obstacle layout.
- Multiple paths.
- Strategic zones.
- Larger structures.
- Open spaces.
- Chokepoints.
- Areas where positioning matters.

Purpose:

- Test more sophisticated strategies.

The maps must be balanced.

Each team must have reasonably balanced spawn locations.

The map design must avoid situations where one team has an unfair permanent advantage.

## Map rendering

Use modular assets:

- Floor tiles.
- Terrain variations.
- Rocks.
- Ruins.
- Walls.
- Crates.
- Pillars.
- Other obstacles.

Use layered rendering.

The map must remain functional regardless of its visual assets.

Do not bake collision or game logic into images.

Do not create maps by generating a single giant image.

## Map selection

The Agent Studio must allow users to select a map before running a test.

Provide map previews.

Show:

- Map name.
- Map dimensions.
- Difficulty or complexity.
- Tactical characteristics.

The selected map must be loaded into the actual game engine.

Changing the map must change the battlefield.

---

# 12. ASTRA SYSTEM

Create a modular Astra ability system.

For MVP, implement:

### Agneyastra

Fire-based ability.

Initial behaviour:

- Creates a fire zone or fire-based attack.
- Deals damage according to configured rules.
- Has a defined range.
- Has cooldown.
- Has energy cost.
- Can interact with battlefield positioning.

### Varunastra

Water-based ability.

Initial behaviour:

- Creates a water-based attack.
- Deals damage and/or applies a defined tactical effect.
- Has a defined range.
- Has cooldown.
- Has energy cost.
- Can extinguish fire zones created by Agneyastra.

Create visually recognizable effects for both abilities.

The Astra system must be extensible.

Do not hardcode Astra logic directly into the bot renderer.

Create a modular ability framework.

Later, additional Astras can be introduced without redesigning the entire engine.

---

# 13. BATTLE ARENA

Use Phaser 3.

Create an actual playable arena.

The arena should include:

- Terrain.
- Obstacles.
- Four bots.
- Team colors.
- HP bars.
- Movement.
- Rotation.
- Basic attack effects.
- Astra effects.
- Map boundaries.
- Vision indicators.
- Match timer.
- Match status.
- Combat event feed.

## Arena interface

Display:

- Blue team information.
- Red team information.
- Bot HP.
- Energy.
- Cooldowns where relevant.
- Match timer.
- Map name.
- Current match state.
- Battle event feed.

## Spectator functionality

During testing, the user should be able to observe the match.

Support:

- Play.
- Pause.
- Resume.
- Restart.
- Match speed controls for testing.
- Map switching.
- Agent switching where applicable.

Do not expose any control that allows the participant to manually control their bots during a competition-style match.

Testing controls should operate the simulation, not directly control bots.

---

# 14. MATCH LOOP

Implement a real game loop.

Recommended flow:

1. Initialize map.
2. Initialize teams.
3. Spawn bots.
4. Initialize game state.
5. Generate observations.
6. Execute TeamAgent.
7. Receive actions.
8. Validate actions.
9. Execute movement.
10. Execute attacks.
11. Execute Astra abilities.
12. Process damage.
13. Update HP.
14. Process eliminations.
15. Update game state.
16. Render the new state.
17. Continue until match completion.

Define the order of action resolution carefully.

Make it deterministic where practical.

Avoid race conditions.

For the first version, use a fixed-tick simulation.

Allow the simulation speed to be adjusted in testing.

---

# 15. MATCH RESULTS

At the end of each match, display:

- Winning team.
- Losing team.
- Match duration.
- Bot survival.
- Remaining HP.
- Damage dealt.
- Damage received.
- Actions executed.
- Invalid actions.
- Astra usage.
- Basic statistics.

Create a match results panel.

The participant should be able to run another test immediately.

Do not require a page reload.

---

# 16. TESTING WORKFLOW

The core workflow must be functional.

### User workflow

1. Open Agent Studio.
2. Select a map.
3. Select an opponent.
4. Open the starter code.
5. Edit the strategy.
6. Save.
7. Click Run Test.
8. The backend executes the agent.
9. The arena runs.
10. The user observes the bots.
11. Logs and errors appear.
12. Match results appear.
13. User modifies the code.
14. User runs another test.

This workflow must be fully functional.

Do not create fake buttons.

Do not create mock match results.

Do not simulate agent execution with hardcoded responses.

---

# 17. SUBMISSION SYSTEM

Implement a basic submission system.

Participants should be able to submit their TeamAgent.

The submission must contain:

- Team ID or temporary team identifier.
- Submission ID.
- Code snapshot.
- Submission timestamp.
- Validation status.
- Version.

When a participant submits:

1. Save the current code.
2. Validate the code.
3. Ensure the required interface exists.
4. Run a basic test.
5. Create an immutable snapshot.
6. Record submission metadata.
7. Display the submission status.

The submitted code must not be mutable after submission.

Editing the workspace must not modify previously submitted snapshots.

Support submission history.

For MVP, a temporary team identity can be used without full registration and authentication.

The system must be designed so proper team accounts can be added later.

---

# 18. MAP AND BOT ASSET REQUIREMENTS

Do not prioritize the homepage over the game.

Prioritize:

1. Game functionality.
2. Agent execution.
3. Agent Studio.
4. Maps.
5. Bots.
6. Combat.
7. Astra effects.
8. Results.
9. UI polish.
10. Landing page.

The maps and bot designs must be part of the actual playable product.

They are not merely illustrations displayed on a website.

Bots must appear inside the Phaser arena.

Maps must be rendered using actual map definitions.

---

# 19. PROJECT ARCHITECTURE

Create a modular project structure.

Suggested structure:

agent-wars/
    frontend/
        src/
            components/
            pages/
            studio/
            arena/
            maps/
            bots/
            ui/
            services/
            hooks/
            types/
    backend/
        app/
            api/
            game/
            engine/
            agents/
            maps/
            astras/
            match/
            schemas/
            services/
            storage/
    agent-runtime/
    assets/
        bots/
        terrain/
        obstacles/
        effects/
        astras/
    maps/
        open_arena.json
        ruins.json
        tactical_arena.json
        complex_battlefield.json
    docs/
    tests/

Modify the structure if necessary, but maintain clear separation of responsibilities.

---

# 20. DEVELOPMENT REQUIREMENTS

Before implementation:

1. Inspect the existing workspace.
2. Identify existing code.
3. Avoid overwriting existing working functionality.
4. Create an implementation plan.
5. Identify architecture.
6. Implement in stages.
7. Test each stage.

Do not create the entire project in one giant untested implementation.

Use reusable components.

Use typed frontend interfaces.

Use proper backend schemas.

Maintain consistent API contracts.

Use clear error handling.

Avoid unnecessary abstractions.

Avoid overengineering.

---

# 21. DEVELOPMENT STAGES

Implement the project in these stages.

## Stage 1: Project foundation

- Project structure.
- Frontend.
- Backend.
- API communication.
- Initial UI.
- Basic navigation.

## Stage 2: Game engine

- Grid.
- Map loader.
- Bots.
- Movement.
- Collision.
- HP.
- Basic combat.
- Match state.

## Stage 3: Maps and bot visuals

- Open Arena.
- Ruins.
- Tactical Arena.
- Complex Battlefield.
- Four distinct bots.
- Team color variations.
- Modular terrain.
- Obstacles.

## Stage 4: Agent API

- Observation schema.
- Action schema.
- TeamAgent interface.
- Action validation.
- Agent runtime.

## Stage 5: Baseline AI

- Basic opponent.
- Movement.
- Targeting.
- Attack.
- Coordination.

## Stage 6: Agent Studio

- Monaco.
- File explorer.
- Starter code.
- Save.
- Run.
- Logs.
- Errors.

## Stage 7: Integrated arena

- Phaser.
- Live state updates.
- Movement rendering.
- Combat rendering.
- HP.
- Timer.
- Vision.
- Astra effects.

## Stage 8: Astra abilities

- Agneyastra.
- Varunastra.
- Ability framework.
- Energy.
- Cooldowns.

## Stage 9: Submission

- Validation.
- Snapshots.
- Versioning.
- Submission history.

## Stage 10: Polish

- UI improvements.
- Map previews.
- Bot animations.
- Match results.
- Error handling.
- Performance improvements.

---

# 22. TESTING

Create automated tests for:

- Movement validation.
- Movement limits.
- Collision.
- Map loading.
- Spawn validation.
- Vision.
- Enemy visibility.
- Attacks.
- Damage.
- HP.
- Astra cooldowns.
- Energy.
- Astra interactions.
- Action validation.
- Match ending.
- Agent execution.
- Agent timeouts.
- Invalid agent code.
- Submission snapshots.

Test the game engine independently of the frontend.

Test the API independently.

Test the integrated workflow.

---

# 23. IMPORTANT IMPLEMENTATION RULES

DO NOT:

- Build only a landing page.
- Build a fake game.
- Hardcode match outcomes.
- Simulate agent code execution.
- Use a static screenshot as the arena.
- Generate flattened maps.
- Make bots just circles with text labels.
- Allow participant code to modify game rules.
- Execute participant code in the main backend process.
- Make the editor a decorative UI.
- Create buttons that don't work.
- Build authentication before the playable core.
- Build the tournament system before the playable core.
- Build unnecessary infrastructure.
- Ignore testing.
- Create one giant backend file.
- Create one giant React component.
- Make maps visually different but mechanically identical without real map data.

DO:

- Build an actual game.
- Build a real agent execution pipeline.
- Build a functional editor.
- Build real playable maps.
- Build actual bot designs.
- Build a modular engine.
- Build real testing.
- Build real submissions.
- Use shared map definitions.
- Use an authoritative backend.
- Use modular Astra architecture.
- Make the codebase extensible.
- Prioritize working functionality over decorative features.

---

# 24. MVP ACCEPTANCE CRITERIA

The first version is considered successful only when all of the following work:

### Game

- Four bots appear on a real map.
- Two teams exist.
- Bots move.
- Bots attack.
- HP changes.
- Bots can be eliminated.
- A match ends.
- Results are displayed.

### Maps

- Four maps exist.
- All four maps are selectable.
- Maps are constructed from real map data.
- Obstacles affect gameplay.
- Spawn points are defined.
- Maps are rendered properly.

### Bots

- Four distinct bot designs exist.
- Bots rotate.
- Bots have team colors.
- Bots have HP bars.
- Bots are visible in the actual arena.

### Agent

- TeamAgent controls two bots.
- The observation is generated by the engine.
- Vision restrictions work.
- Actions are validated.
- Participant code can control movement and attacks.
- Invalid actions are handled.

### Agent Studio

- Monaco works.
- Code is editable.
- Code can be saved.
- Code can be executed.
- Logs are visible.
- Errors are visible.
- Run Test launches an actual match.

### Testing

- The user can run against a baseline opponent.
- The user can select a map.
- The user can restart a match.
- The user can observe the match.
- The user can edit code and test again.

### Submission

- Agent code can be validated.
- Submission snapshots are created.
- Submission history exists.
- Submitted code is immutable.

---

# 25. FINAL DEVELOPMENT OBJECTIVE

Build a polished, functional, playable Agent Wars MVP.

The first version must feel like a genuine tactical AI battle platform.

The primary experience is:

A participant opens the website, enters the Agent Studio, writes their own TeamAgent logic, selects one of the four maps, runs a match against a baseline AI, watches their bots fight in a fully rendered arena, sees logs and match results, improves their strategy and submits their agent.

The game, maps, bots, editor and execution pipeline must be real and connected.

Do not treat the coding environment as an optional feature.

Do not treat the game as a visual mockup.

Do not treat the maps as illustrations.

The playable core is the product.

Build this first. The full Agent Wars event website will be built around it in the next phase.