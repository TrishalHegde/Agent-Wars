import Phaser from "phaser";
import {
  BotState,
  CombatEvent,
  IllusionDecoy,
  MapDefinition,
  MatchState,
} from "../types/game";

const BOT_VARIANTS = ["bot_alpha", "bot_beta", "bot_gamma", "bot_delta"] as const;
const TEAMS = ["blue", "red"] as const;
const WORLD_TILE_SIZE = 28;

interface BotVisual {
  container: Phaser.GameObjects.Container;
  shadow: Phaser.GameObjects.Ellipse;
  sprite: Phaser.GameObjects.Image;
  hpBg: Phaser.GameObjects.Rectangle;
  hpFill: Phaser.GameObjects.Rectangle;
  enFill: Phaser.GameObjects.Rectangle;
  shieldRing: Phaser.GameObjects.Arc;
  barrierRing: Phaser.GameObjects.Arc;
  bindRing: Phaser.GameObjects.Arc;
  slowRing: Phaser.GameObjects.Arc;
  sleepText: Phaser.GameObjects.Text;
  visionRing?: Phaser.GameObjects.Arc;
  label: Phaser.GameObjects.Text;
}

export class BattleArenaScene extends Phaser.Scene {
  private mapDef: MapDefinition | null = null;
  private matchState: MatchState | null = null;
  private tileSize = WORLD_TILE_SIZE;
  private offsetX = 0;
  private offsetY = 0;

  private mapLayer?: Phaser.GameObjects.Graphics;
  private zoneLayer?: Phaser.GameObjects.Graphics;
  private botVisuals: Map<string, BotVisual> = new Map();
  private decoyVisuals: Map<string, Phaser.GameObjects.Container> = new Map();
  private lastRenderedTick = -1;
  private texturesReady = false;
  private showVision = true;
  private autoFollow = true;

  // Camera pan/zoom state
  private isDragging = false;
  private dragStartX = 0;
  private dragStartY = 0;
  private camStartX = 0;
  private camStartY = 0;
  private userInteracted = false;

  constructor() {
    super({ key: "BattleArenaScene" });
  }

  preload(): void {
    for (const variant of BOT_VARIANTS) {
      for (const team of TEAMS) {
        const key = `${variant}_${team}`;
        this.load.svg(key, `/assets/bots/${variant}/${team}.svg`, {
          width: 64,
          height: 64,
        });
      }
    }
  }

  create(): void {
    this.texturesReady = true;
    this.mapLayer = this.add.graphics().setDepth(1);
    this.zoneLayer = this.add.graphics().setDepth(5);

    this.setupCameraControls();

    if (this.mapDef) {
      this.drawMap(this.mapDef);
    }
    if (this.matchState) {
      this.syncMatchState(this.matchState);
    }
  }

  private setupCameraControls(): void {
    const cam = this.cameras.main;

    this.input.on("pointerdown", (pointer: Phaser.Input.Pointer) => {
      if (pointer.leftButtonDown() || pointer.middleButtonDown()) {
        this.isDragging = true;
        this.userInteracted = true;
        this.dragStartX = pointer.x;
        this.dragStartY = pointer.y;
        this.camStartX = cam.scrollX;
        this.camStartY = cam.scrollY;
      }
    });

    this.input.on("pointermove", (pointer: Phaser.Input.Pointer) => {
      if (!this.isDragging) return;
      const dx = (this.dragStartX - pointer.x) / cam.zoom;
      const dy = (this.dragStartY - pointer.y) / cam.zoom;
      cam.scrollX = this.camStartX + dx;
      cam.scrollY = this.camStartY + dy;
    });

    this.input.on("pointerup", () => {
      this.isDragging = false;
    });

    this.input.on(
      "wheel",
      (
        _pointer: Phaser.Input.Pointer,
        _currentlyOver: unknown,
        _dx: number,
        dy: number
      ) => {
        this.userInteracted = true;
        const factor = dy > 0 ? 0.9 : 1.1;
        const nextZoom = Phaser.Math.Clamp(cam.zoom * factor, 0.35, 1.85);
        cam.setZoom(nextZoom);
      }
    );
  }

  public zoomIn(): void {
    if (!this.texturesReady) return;
    const cam = this.cameras.main;
    this.userInteracted = true;
    cam.zoomTo(Phaser.Math.Clamp(cam.zoom * 1.25, 0.35, 1.85), 180, "Sine.easeOut");
  }

  public zoomOut(): void {
    if (!this.texturesReady) return;
    const cam = this.cameras.main;
    this.userInteracted = true;
    cam.zoomTo(Phaser.Math.Clamp(cam.zoom * 0.8, 0.35, 1.85), 180, "Sine.easeOut");
  }

  public resetCamera(): void {
    if (!this.texturesReady || !this.mapDef) return;
    this.userInteracted = false;
    this.fitCameraToMap(this.mapDef, true);
  }

  public setAutoFollow(enabled: boolean): void {
    this.autoFollow = enabled;
  }

  public focusOnTile(tx: number, ty: number, zoom?: number): void {
    if (!this.texturesReady) return;
    const cam = this.cameras.main;
    const world = this.tileToWorld(tx, ty);
    cam.pan(world.x, world.y, 260, "Cubic.easeOut", true);
    if (zoom !== undefined) {
      cam.zoomTo(Phaser.Math.Clamp(zoom, 0.35, 1.85), 260, "Cubic.easeOut", true);
    }
  }

  public focusOnBot(botId: string): void {
    const bot = this.matchState?.bots.find((b) => b.id === botId);
    if (bot) {
      this.userInteracted = true;
      this.focusOnTile(bot.x, bot.y, Math.max(this.cameras.main.zoom, 0.95));
    }
  }

  public setShowVision(show: boolean): void {
    this.showVision = show;
    for (const vis of this.botVisuals.values()) {
      if (vis.visionRing) {
        vis.visionRing.setVisible(show);
      }
    }
  }

  public setMap(mapDef: MapDefinition): void {
    const mapChanged = this.mapDef?.id !== mapDef.id;
    this.mapDef = mapDef;
    if (!this.texturesReady) return;
    if (mapChanged) {
      this.clearBots();
      this.lastRenderedTick = -1;
      this.userInteracted = false;
    }
    this.drawMap(mapDef);
  }

  public syncMatchState(state: MatchState): void {
    this.matchState = state;
    if (!this.texturesReady || !this.mapDef) return;

    this.drawZones(state);
    this.syncBots(state.bots);
    this.syncDecoys(state.decoys ?? []);

    if (state.tick !== this.lastRenderedTick) {
      this.lastRenderedTick = state.tick;
      this.drawTickEffects(state);
    }
  }

  private clearBots(): void {
    for (const vis of this.botVisuals.values()) {
      vis.container.destroy();
    }
    this.botVisuals.clear();
    for (const dc of this.decoyVisuals.values()) {
      dc.destroy();
    }
    this.decoyVisuals.clear();
  }

  private tileToWorld(tx: number, ty: number): { x: number; y: number } {
    return {
      x: this.offsetX + (tx + 0.5) * this.tileSize,
      y: this.offsetY + (ty + 0.5) * this.tileSize,
    };
  }

  private fitCameraToMap(mapDef: MapDefinition, animate = false): void {
    const cam = this.cameras.main;
    const mapW = mapDef.width * this.tileSize;
    const mapH = mapDef.height * this.tileSize;
    const pad = 64;
    cam.setBounds(-pad, -pad, mapW + pad * 2, mapH + pad * 2);

    const fitZoom = Phaser.Math.Clamp(
      Math.min((this.scale.width - 24) / mapW, (this.scale.height - 24) / mapH),
      0.38,
      1.15
    );
    if (animate) {
      cam.pan(mapW / 2, mapH / 2, 240, "Cubic.easeOut", true);
      cam.zoomTo(fitZoom, 240, "Cubic.easeOut", true);
    } else {
      cam.setZoom(fitZoom);
      cam.centerOn(mapW / 2, mapH / 2);
    }
  }

  private drawMap(mapDef: MapDefinition): void {
    if (!this.mapLayer) return;
    const g = this.mapLayer;
    g.clear();

    this.tileSize = WORLD_TILE_SIZE;
    this.offsetX = 0;
    this.offsetY = 0;

    const mapW = mapDef.width * this.tileSize;
    const mapH = mapDef.height * this.tileSize;

    // Base floor
    const baseColors: Record<string, number> = {
      industrial_deck: 0x0f172a,
      sandstone_ruin: 0x1c1917,
      tactical_slate: 0x111827,
      metal_grid: 0x1e293b,
      cracked_stone: 0x292524,
    };
    g.fillStyle(baseColors[mapDef.terrain.base] ?? 0x0f172a, 1);
    g.fillRect(0, 0, mapW, mapH);

    // Subtle 2.5D checkerboard tile variation (drawn once into static mapLayer)
    g.fillStyle(0xffffff, 0.025);
    for (let x = 0; x < mapDef.width; x++) {
      for (let y = 0; y < mapDef.height; y++) {
        if ((x + y) % 2 === 0) {
          g.fillRect(x * this.tileSize, y * this.tileSize, this.tileSize, this.tileSize);
        }
      }
    }

    // Layered terrain patches with subtle border
    for (const p of mapDef.terrain.patches) {
      g.fillStyle(baseColors[p.type] ?? 0x1e293b, 0.72);
      g.fillRect(
        p.x * this.tileSize,
        p.y * this.tileSize,
        p.w * this.tileSize,
        p.h * this.tileSize
      );
      g.lineStyle(1, 0x334155, 0.35);
      g.strokeRect(
        p.x * this.tileSize,
        p.y * this.tileSize,
        p.w * this.tileSize,
        p.h * this.tileSize
      );
    }

    // Grid lines
    g.lineStyle(1, 0x1e293b, 0.55);
    for (let x = 0; x <= mapDef.width; x++) {
      const px = x * this.tileSize;
      g.lineBetween(px, 0, px, mapH);
    }
    for (let y = 0; y <= mapDef.height; y++) {
      const py = y * this.tileSize;
      g.lineBetween(0, py, mapW, py);
    }

    // Map border
    g.lineStyle(2, 0x334155, 1);
    g.strokeRect(0, 0, mapW, mapH);

    // Spawn markers
    for (const [sx, sy] of mapDef.spawns.blue) {
      const c = this.tileToWorld(sx, sy);
      g.lineStyle(1.5, 0x06b6d4, 0.45);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.36);
    }
    for (const [sx, sy] of mapDef.spawns.red) {
      const c = this.tileToWorld(sx, sy);
      g.lineStyle(1.5, 0xf97316, 0.45);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.36);
    }

    // 2.5D Layered Obstacles: drop shadow + extruded base lip + top face + bevel
    const obsColors: Record<string, { top: number; side: number; stroke: number }> = {
      wall: { top: 0x3b495e, side: 0x1e293b, stroke: 0x64748b },
      pillar: { top: 0x4f5d73, side: 0x263142, stroke: 0x94a3b8 },
      crate: { top: 0xa16207, side: 0x713f12, stroke: 0xf59e0b },
      rock: { top: 0x44403c, side: 0x292524, stroke: 0x78716c },
      ruin: { top: 0x57534e, side: 0x292524, stroke: 0xa8a29e },
    };

    const elev = 4;
    for (const obs of mapDef.obstacles) {
      const style = obsColors[obs.type] ?? obsColors.wall;
      const ox = obs.x * this.tileSize + 2;
      const oy = obs.y * this.tileSize + 2;
      const ow = obs.width * this.tileSize - 4;
      const oh = obs.height * this.tileSize - 4;

      // Ground shadow
      g.fillStyle(0x000000, 0.42);
      g.fillRoundedRect(ox + 4, oy + 5, ow, oh, 3);

      // 2.5D extruded side/bottom lip
      g.fillStyle(style.side, 1);
      g.fillRoundedRect(ox, oy + elev, ow, oh, 3);

      // Top face shifted slightly upward for elevation illusion
      g.fillStyle(style.top, 1);
      g.fillRoundedRect(ox, oy - 1, ow, oh - 2, 3);
      g.lineStyle(1.2, style.stroke, 0.85);
      g.strokeRoundedRect(ox, oy - 1, ow, oh - 2, 3);

      // Inner top highlight
      g.lineStyle(1, 0xffffff, 0.14);
      g.lineBetween(ox + 3, oy + 1, ox + ow - 3, oy + 1);
    }

    if (!this.userInteracted) {
      this.fitCameraToMap(mapDef, false);
    }
  }

  private drawZones(state: MatchState): void {
    if (!this.zoneLayer) return;
    const g = this.zoneLayer;
    g.clear();

    for (const zone of state.active_zones) {
      if (zone.remaining_ticks <= 0) continue;
      const isFire = zone.kind === "fire";
      const fill = isFire ? 0xf97316 : 0x06b6d4;
      const stroke = isFire ? 0xef4444 : 0x38bdf8;
      for (const [tx, ty] of zone.tiles) {
        const px = tx * this.tileSize + 2;
        const py = ty * this.tileSize + 2;
        g.fillStyle(fill, 0.3);
        g.fillRect(px, py, this.tileSize - 4, this.tileSize - 4);
        g.lineStyle(1.2, stroke, 0.75);
        g.strokeRect(px, py, this.tileSize - 4, this.tileSize - 4);
      }
    }

    // Bhaumastra Earth Walls (2.5D earthen blocks)
    for (const wall of state.earth_walls ?? []) {
      if (wall.remaining_ticks <= 0) continue;
      for (const [tx, ty] of wall.tiles) {
        const px = tx * this.tileSize + 2;
        const py = ty * this.tileSize + 2;
        const w = this.tileSize - 4;
        g.fillStyle(0x000000, 0.4);
        g.fillRoundedRect(px + 3, py + 4, w, w, 3);
        g.fillStyle(0x78350f, 1);
        g.fillRoundedRect(px, py + 3, w, w, 3);
        g.fillStyle(0xb45309, 1);
        g.fillRoundedRect(px, py - 1, w, w - 2, 3);
        g.lineStyle(1.5, 0xf59e0b, 0.9);
        g.strokeRoundedRect(px, py - 1, w, w - 2, 3);
      }
    }

    // Brahmastra Pending Explosions (pulsing warning reticle)
    for (const exp of state.pending_explosions ?? []) {
      if (exp.countdown <= 0) continue;
      for (const [tx, ty] of exp.tiles) {
        const px = tx * this.tileSize + 1;
        const py = ty * this.tileSize + 1;
        g.fillStyle(0xef4444, 0.22);
        g.fillRect(px, py, this.tileSize - 2, this.tileSize - 2);
        g.lineStyle(1.5, 0xfacc15, 0.9);
        g.strokeRect(px, py, this.tileSize - 2, this.tileSize - 2);
      }
      const c = this.tileToWorld(exp.center[0], exp.center[1]);
      g.lineStyle(2, 0xfef08a, 0.95);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.45);
    }
  }

  private syncBots(bots: BotState[]): void {
    for (const bot of bots) {
      const world = this.tileToWorld(bot.x, bot.y);
      let vis = this.botVisuals.get(bot.id);

      if (!vis) {
        const container = this.add.container(world.x, world.y).setDepth(10);

        // Ground shadow beneath bot for 2.5D depth
        const shadow = this.add.ellipse(
          2,
          this.tileSize * 0.3,
          this.tileSize * 0.72,
          this.tileSize * 0.34,
          0x000000,
          0.45
        );
        container.add(shadow);

        let visionRing: Phaser.GameObjects.Arc | undefined;
        if (bot.team === "blue") {
          visionRing = this.add.circle(0, 0, this.tileSize * 5, 0x06b6d4, 0.035);
          visionRing.setStrokeStyle(1, 0x06b6d4, 0.2);
          visionRing.setVisible(this.showVision);
          container.add(visionRing);
        }

        const shieldRing = this.add.circle(0, 0, this.tileSize * 0.5, 0x38bdf8, 0.14);
        shieldRing.setStrokeStyle(2, 0x38bdf8, 0.9);
        shieldRing.setVisible(false);
        container.add(shieldRing);

        const barrierRing = this.add.circle(0, 0, this.tileSize * 0.56, 0xf59e0b, 0.16);
        barrierRing.setStrokeStyle(2.5, 0xfacc15, 0.95);
        barrierRing.setVisible(false);
        container.add(barrierRing);

        const bindRing = this.add.circle(0, 0, this.tileSize * 0.46, 0xa855f7, 0.16);
        bindRing.setStrokeStyle(2, 0xc084fc, 0.95);
        bindRing.setVisible(false);
        container.add(bindRing);

        const slowRing = this.add.circle(0, 0, this.tileSize * 0.44, 0x06b6d4, 0.12);
        slowRing.setStrokeStyle(1.5, 0x22d3ee, 0.85);
        slowRing.setVisible(false);
        container.add(slowRing);

        const sleepText = this.add
          .text(this.tileSize * 0.35, -this.tileSize * 0.6, "Zzz", {
            fontSize: "10px",
            fontStyle: "bold",
            fontFamily: "monospace",
            color: "#C4B5FD",
          })
          .setVisible(false);
        container.add(sleepText);

        const texKey = `${bot.variant}_${bot.team}`;
        const sprite = this.add.image(0, -2, texKey);
        const spriteSize = this.tileSize * 0.88;
        sprite.setDisplaySize(spriteSize, spriteSize);
        container.add(sprite);

        // Subtle idle bob
        this.tweens.add({
          targets: sprite,
          y: -4,
          duration: 900,
          yoyo: true,
          repeat: -1,
          ease: "Sine.easeInOut",
        });

        const barW = this.tileSize * 0.9;
        const hpBg = this.add.rectangle(0, -this.tileSize * 0.62, barW, 5, 0x0b0f14, 0.92);
        hpBg.setStrokeStyle(1, 0x334155, 0.85);
        const hpFill = this.add.rectangle(
          -barW / 2,
          -this.tileSize * 0.62,
          barW,
          4,
          bot.team === "blue" ? 0x06b6d4 : 0xf97316
        );
        hpFill.setOrigin(0, 0.5);

        const enFill = this.add.rectangle(
          -barW / 2,
          -this.tileSize * 0.62 + 4,
          barW,
          2,
          0x38bdf8
        );
        enFill.setOrigin(0, 0.5);

        const label = this.add.text(0, this.tileSize * 0.5, bot.id, {
          fontSize: "9px",
          fontFamily: "monospace",
          color: bot.team === "blue" ? "#67E8F9" : "#FDBA74",
        });
        label.setOrigin(0.5, 0);

        container.add([hpBg, hpFill, enFill, label]);
        vis = {
          container,
          shadow,
          sprite,
          hpBg,
          hpFill,
          enFill,
          shieldRing,
          barrierRing,
          bindRing,
          slowRing,
          sleepText,
          visionRing,
          label,
        };
        this.botVisuals.set(bot.id, vis);
      }

      // Smooth position tween scaled to tick speed
      this.tweens.add({
        targets: vis.container,
        x: world.x,
        y: world.y,
        duration: Math.max(90, Math.floor(400 / Math.max(0.5, this.matchState?.speed ?? 1))),
        ease: "Cubic.easeOut",
      });

      vis.sprite.setRotation(bot.facing);
      vis.shieldRing.setVisible(bot.alive && bot.defending);
      vis.barrierRing.setVisible(bot.alive && (bot.shield_hp ?? 0) > 0);
      vis.bindRing.setVisible(bot.alive && (bot.immobilized_ticks ?? 0) > 0);
      vis.slowRing.setVisible(bot.alive && bot.slowed_ticks > 0);
      vis.sleepText.setVisible(bot.alive && (bot.sleep_ticks ?? 0) > 0);

      const barW = this.tileSize * 0.9;
      const hpRatio = Math.max(0, bot.hp / Math.max(1, bot.max_hp));
      vis.hpFill.setDisplaySize(barW * hpRatio, 4);
      vis.hpFill.setFillStyle(
        hpRatio > 0.35 ? (bot.team === "blue" ? 0x06b6d4 : 0xf97316) : 0xef4444
      );

      const enRatio = Math.max(0, bot.energy / Math.max(1, bot.max_energy));
      vis.enFill.setDisplaySize(barW * enRatio, 2);

      if (!bot.alive) {
        vis.container.setAlpha(0.28);
        if (vis.visionRing) vis.visionRing.setVisible(false);
      } else {
        vis.container.setAlpha(1);
        if (vis.visionRing) vis.visionRing.setVisible(this.showVision);
      }
    }
  }

  private syncDecoys(decoys: IllusionDecoy[]): void {
    const activeIds = new Set(decoys.map((d) => d.id));
    for (const [id, container] of this.decoyVisuals.entries()) {
      if (!activeIds.has(id)) {
        container.destroy();
        this.decoyVisuals.delete(id);
      }
    }

    for (const decoy of decoys) {
      const world = this.tileToWorld(decoy.x, decoy.y);
      let container = this.decoyVisuals.get(decoy.id);
      if (!container) {
        container = this.add.container(world.x, world.y).setDepth(9);
        const shadow = this.add.ellipse(
          2,
          this.tileSize * 0.3,
          this.tileSize * 0.72,
          this.tileSize * 0.34,
          0x000000,
          0.42
        );
        const sprite = this.add.image(0, -2, `${decoy.variant}_${decoy.owner_team}`);
        sprite.setDisplaySize(this.tileSize * 0.88, this.tileSize * 0.88);
        sprite.setRotation(decoy.facing);

        const barW = this.tileSize * 0.9;
        const hpBg = this.add.rectangle(0, -this.tileSize * 0.62, barW, 5, 0x0b0f14, 0.92);
        const hpFill = this.add.rectangle(
          0,
          -this.tileSize * 0.62,
          barW,
          4,
          decoy.owner_team === "blue" ? 0x06b6d4 : 0xf97316
        );
        container.add([shadow, sprite, hpBg, hpFill]);
        this.decoyVisuals.set(decoy.id, container);
      }
    }
  }

  private spawnFloatingText(tx: number, ty: number, text: string, color: string): void {
    const pos = this.tileToWorld(tx, ty);
    const label = this.add
      .text(pos.x, pos.y - 14, text, {
        fontSize: "12px",
        fontStyle: "bold",
        fontFamily: "monospace",
        color,
        stroke: "#090D12",
        strokeThickness: 3,
      })
      .setOrigin(0.5)
      .setDepth(35);

    this.tweens.add({
      targets: label,
      y: pos.y - 34,
      alpha: 0,
      duration: 680,
      ease: "Cubic.easeOut",
      onComplete: () => label.destroy(),
    });
  }

  private spawnRingBurst(
    wx: number,
    wy: number,
    maxRadius: number,
    color: number,
    duration = 380
  ): void {
    const ring = this.add.circle(wx, wy, 6, color, 0.22).setDepth(24);
    ring.setStrokeStyle(2.5, color, 0.95);
    this.tweens.add({
      targets: ring,
      radius: maxRadius,
      alpha: 0,
      duration,
      ease: "Cubic.easeOut",
      onComplete: () => ring.destroy(),
    });
  }

  private spawnParticles(wx: number, wy: number, color: number, count: number): void {
    const capped = Math.min(16, count);
    for (let i = 0; i < capped; i++) {
      const angle = (Math.PI * 2 * i) / capped + Math.random() * 0.3;
      const dist = this.tileSize * (0.6 + Math.random() * 1.1);
      const dot = this.add.circle(wx, wy, 2.5, color, 0.9).setDepth(26);
      this.tweens.add({
        targets: dot,
        x: wx + Math.cos(angle) * dist,
        y: wy + Math.sin(angle) * dist,
        alpha: 0,
        scale: 0.3,
        duration: 360 + Math.random() * 160,
        ease: "Cubic.easeOut",
        onComplete: () => dot.destroy(),
      });
    }
  }

  private playAgneyastraSequence(evt: CombatEvent): void {
    if (!evt.to_pos) return;
    const target = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
    const start = evt.from_pos
      ? this.tileToWorld(evt.from_pos[0], evt.from_pos[1])
      : { x: target.x, y: target.y - 120 };

    if (this.autoFollow && !this.userInteracted) {
      this.focusOnTile(evt.to_pos[0], evt.to_pos[1]);
    }

    // Target 3x3 warning reticle
    const reticle = this.add
      .rectangle(target.x, target.y, this.tileSize * 3, this.tileSize * 3, 0xf97316, 0.14)
      .setStrokeStyle(2, 0xef4444, 0.85)
      .setDepth(18);
    this.tweens.add({
      targets: reticle,
      alpha: 0,
      duration: 520,
      onComplete: () => reticle.destroy(),
    });

    // Meteor projectile
    const meteor = this.add.circle(start.x, start.y, 6, 0xfbbf24, 1).setDepth(28);
    meteor.setStrokeStyle(2, 0xef4444, 1);
    this.tweens.add({
      targets: meteor,
      x: target.x,
      y: target.y,
      duration: 210,
      ease: "Quad.easeIn",
      onComplete: () => {
        meteor.destroy();
        this.cameras.main.shake(200, 0.007);
        this.spawnRingBurst(target.x, target.y, this.tileSize * 1.9, 0xf97316, 420);
        this.spawnParticles(target.x, target.y, 0xfbbf24, 14);
      },
    });
  }

  private playVarunastraSequence(evt: CombatEvent): void {
    if (!evt.to_pos) return;
    const target = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
    const start = evt.from_pos
      ? this.tileToWorld(evt.from_pos[0], evt.from_pos[1])
      : { x: target.x, y: target.y - 90 };

    if (this.autoFollow && !this.userInteracted) {
      this.focusOnTile(evt.to_pos[0], evt.to_pos[1]);
    }

    // Hydro buildup & wave projectile
    const wave = this.add.circle(start.x, start.y, 6, 0x38bdf8, 0.95).setDepth(28);
    wave.setStrokeStyle(2, 0xe0f2fe, 1);
    this.tweens.add({
      targets: wave,
      x: target.x,
      y: target.y,
      duration: 210,
      ease: "Sine.easeInOut",
      onComplete: () => {
        wave.destroy();
        this.spawnRingBurst(target.x, target.y, this.tileSize * 1.85, 0x06b6d4, 440);
        this.spawnRingBurst(target.x, target.y, this.tileSize * 1.2, 0xe0f2fe, 320);
        this.spawnParticles(target.x, target.y, 0x38bdf8, 12);
      },
    });
  }

  private drawTickEffects(state: MatchState): void {
    const tickEvents: CombatEvent[] = state.events.filter((e) => e.tick === state.tick);

    for (const evt of tickEvents) {
      if (evt.type === "attack" && evt.from_pos && evt.to_pos) {
        const a = this.tileToWorld(evt.from_pos[0], evt.from_pos[1]);
        const b = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        const color = evt.actor_id?.startsWith("blue") ? 0x22d3ee : 0xfb923c;

        // Lightweight projectile bolt tween
        const bolt = this.add.circle(a.x, a.y, 3.5, color, 1).setDepth(25);
        this.tweens.add({
          targets: bolt,
          x: b.x,
          y: b.y,
          duration: 140,
          onComplete: () => {
            bolt.destroy();
            this.spawnRingBurst(b.x, b.y, this.tileSize * 0.48, color, 200);
          },
        });
        if (evt.damage > 0) {
          this.spawnFloatingText(evt.to_pos[0], evt.to_pos[1], `-${evt.damage}`, "#FCA5A5");
        }
      } else if (evt.type === "astra" && evt.to_pos) {
        const aName = evt.astra_name ?? "";
        const p = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        if (aName === "agneyastra") {
          this.playAgneyastraSequence(evt);
        } else if (aName === "varunastra") {
          this.playVarunastraSequence(evt);
        } else if (aName === "mohanastra") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.6, 0x22d3ee, 420);
          this.spawnParticles(p.x, p.y, 0x67e8f9, 12);
        } else if (aName === "vayavyastra") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 2.1, 0xbae6fd, 380);
          this.spawnParticles(p.x, p.y, 0xe0f2fe, 14);
        } else if (aName === "nagapasha") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.1, 0xa855f7, 380);
          this.spawnParticles(p.x, p.y, 0xc084fc, 10);
        } else if (aName === "brahmadanda") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.2, 0xfacc15, 420);
          this.spawnParticles(p.x, p.y, 0xfde047, 10);
        } else if (aName === "manavastra") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.3, 0xe879f9, 360);
        } else if (aName === "bhaumastra") {
          this.cameras.main.shake(140, 0.005);
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.5, 0xd97706, 380);
          this.spawnParticles(p.x, p.y, 0xf59e0b, 12);
        } else if (aName === "praswapastra") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.1, 0x818cf8, 400);
          this.spawnParticles(p.x, p.y, 0xa5b4fc, 10);
        } else if (aName === "brahmastra") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.8, 0xfef08a, 450);
        }
      } else if (evt.type === "explosion" && evt.to_pos) {
        const p = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        this.cameras.main.shake(260, 0.01);
        this.spawnRingBurst(p.x, p.y, this.tileSize * 2.4, 0xfacc15, 480);
        this.spawnRingBurst(p.x, p.y, this.tileSize * 1.8, 0xef4444, 420);
        this.spawnParticles(p.x, p.y, 0xfde047, 16);
      } else if (evt.type === "teleport" && evt.from_pos && evt.to_pos) {
        const fp = this.tileToWorld(evt.from_pos[0], evt.from_pos[1]);
        const tp = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        this.spawnParticles(fp.x, fp.y, 0xe879f9, 10);
        this.spawnParticles(tp.x, tp.y, 0xe879f9, 10);
      } else if (evt.type === "push" && evt.to_pos) {
        const tp = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        this.spawnParticles(tp.x, tp.y, 0xbae6fd, 8);
      } else if ((evt.type === "damage" || evt.type === "burn") && evt.target_id && evt.damage > 0) {
        const bot = state.bots.find((b) => b.id === evt.target_id);
        if (bot) {
          const col = evt.type === "burn" ? "#FDBA74" : "#F87171";
          this.spawnFloatingText(bot.x, bot.y, `-${evt.damage}`, col);
        }
      } else if (evt.type === "extinguish" && evt.to_pos) {
        const p = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        this.spawnParticles(p.x, p.y, 0xe2e8f0, 8);
      } else if (evt.type === "elimination" && evt.to_pos) {
        const p = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        this.cameras.main.shake(160, 0.005);
        this.spawnRingBurst(p.x, p.y, this.tileSize * 1.4, 0xef4444, 420);
        this.spawnParticles(p.x, p.y, 0xef4444, 14);
        if (this.autoFollow && !this.userInteracted) {
          this.focusOnTile(evt.to_pos[0], evt.to_pos[1]);
        }
      }
    }
  }
}
