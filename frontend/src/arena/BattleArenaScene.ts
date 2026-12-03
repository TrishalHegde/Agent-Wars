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
const WORLD_TILE_SIZE = 38;

interface BotVisual {
  container: Phaser.GameObjects.Container;
  shadow: Phaser.GameObjects.Ellipse;
  auraRing: Phaser.GameObjects.Arc;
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
    const collectedMap: Record<string, string> = {
      alpha_striker_blue: "/assets/collected/bots/striker.png",
      beta_weaver_blue: "/assets/collected/bots/recon.png",
      gamma_enforcer_blue: "/assets/collected/bots/guardian.png",
      delta_recon_blue: "/assets/collected/bots/support.png",
      alpha_striker_red: "/assets/collected/bots/assault.png",
      beta_weaver_red: "/assets/collected/bots/artillery.png",
      gamma_enforcer_red: "/assets/collected/bots/heavy.png",
      delta_recon_red: "/assets/collected/bots/elite.png",
    };
    for (const [key, url] of Object.entries(collectedMap)) {
      this.load.image(key, url);
    }
  }

  create(): void {
    this.texturesReady = true;
    this.mapLayer = this.add.graphics().setDepth(1);
    this.zoneLayer = this.add.graphics().setDepth(5);

    this.setupCameraControls();

    this.scale.on("resize", () => {
      if (this.mapDef && !this.userInteracted) {
        this.fitCameraToMap(this.mapDef, false);
      }
    });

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

  public fitToViewport(): void {
    if (!this.texturesReady || !this.mapDef) return;
    this.userInteracted = false;
    this.fitCameraToMap(this.mapDef, false);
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
    // Generous bounds so wide viewports/fullscreen can center the map symmetrically
    cam.setBounds(-mapW, -mapH, mapW * 3, mapH * 3);

    const fitZoom = Phaser.Math.Clamp(
      Math.min((this.scale.width - 24) / mapW, (this.scale.height - 24) / mapH),
      0.32,
      1.6
    );
    if (animate) {
      cam.pan(mapW / 2, mapH / 2, 240, "Cubic.easeOut", true);
      cam.zoomTo(fitZoom, 240, "Cubic.easeOut", true);
    } else {
      cam.setZoom(fitZoom);
      cam.centerOn(mapW / 2, mapH / 2);
    }
  }

  private ambientParticles: Phaser.GameObjects.Arc[] = [];

  private drawMap(mapDef: MapDefinition): void {
    if (!this.mapLayer) return;
    const g = this.mapLayer;
    g.clear();

    // Clear previous ambient particles
    for (const pt of this.ambientParticles) pt.destroy();
    this.ambientParticles = [];

    this.tileSize = WORLD_TILE_SIZE;
    this.offsetX = 0;
    this.offsetY = 0;

    const mapW = mapDef.width * this.tileSize;
    const mapH = mapDef.height * this.tileSize;

    // 4 Distinct Biome Palettes
    const biomeConfigs: Record<
      string,
      {
        floor: number;
        checker: number;
        patchFill: number;
        patchStroke: number;
        grid: number;
        accent1: number;
        accent2: number;
        obsTop: Record<string, number>;
        obsSide: Record<string, number>;
        obsStroke: Record<string, number>;
        obsCore: number;
      }
    > = {
      open_arena: {
        floor: 0x030914,
        checker: 0x0ea5e9,
        patchFill: 0x081c33,
        patchStroke: 0x0284c7,
        grid: 0x0e2a47,
        accent1: 0x00f0ff,
        accent2: 0x38bdf8,
        obsTop: { wall: 0x0f172a, pillar: 0x1e293b, crate: 0x78350f, rock: 0x1e293b, ruin: 0x334155 },
        obsSide: { wall: 0x060b14, pillar: 0x0f172a, crate: 0x451a03, rock: 0x0f172a, ruin: 0x1e293b },
        obsStroke: { wall: 0x38bdf8, pillar: 0x00f0ff, crate: 0xf59e0b, rock: 0x64748b, ruin: 0x38bdf8 },
        obsCore: 0x00f0ff,
      },
      ruins: {
        floor: 0x140805,
        checker: 0xf59e0b,
        patchFill: 0x241008,
        patchStroke: 0xb45309,
        grid: 0x2c160c,
        accent1: 0xf59e0b,
        accent2: 0xef4444,
        obsTop: { wall: 0x291812, pillar: 0x3d1d14, crate: 0x451a03, rock: 0x271c19, ruin: 0x3b1510 },
        obsSide: { wall: 0x140a07, pillar: 0x1f0d09, crate: 0x270e02, rock: 0x140f0d, ruin: 0x1f0906 },
        obsStroke: { wall: 0xf59e0b, pillar: 0xfb923c, crate: 0xfacc15, rock: 0xd97706, ruin: 0xef4444 },
        obsCore: 0xfde047,
      },
      tactical_arena: {
        floor: 0x03100c,
        checker: 0x10b981,
        patchFill: 0x072219,
        patchStroke: 0x059669,
        grid: 0x0b2e23,
        accent1: 0x10b981,
        accent2: 0x34d399,
        obsTop: { wall: 0x0f2922, pillar: 0x064e3b, crate: 0x422006, rock: 0x132a24, ruin: 0x1e293b },
        obsSide: { wall: 0x051410, pillar: 0x022c22, crate: 0x231003, rock: 0x091613, ruin: 0x0f172a },
        obsStroke: { wall: 0x10b981, pillar: 0x34d399, crate: 0xeab308, rock: 0x059669, ruin: 0x10b981 },
        obsCore: 0x6ee7b7,
      },
      complex_battlefield: {
        floor: 0x0b0414,
        checker: 0xd946ef,
        patchFill: 0x1a0b2e,
        patchStroke: 0x9333ea,
        grid: 0x24103b,
        accent1: 0xd946ef,
        accent2: 0x8b5cf6,
        obsTop: { wall: 0x1e1035, pillar: 0x2e1065, crate: 0x4c1d95, rock: 0x1b122b, ruin: 0x3b0764 },
        obsSide: { wall: 0x0e071a, pillar: 0x170733, crate: 0x260e4d, rock: 0x0d0916, ruin: 0x1c0330 },
        obsStroke: { wall: 0xa855f7, pillar: 0xec4899, crate: 0xf59e0b, rock: 0x8b5cf6, ruin: 0xf43f5e },
        obsCore: 0xe879f9,
      },
    };

    const biome = biomeConfigs[mapDef.id] ?? biomeConfigs.open_arena;

    // Base floor
    g.fillStyle(biome.floor, 1);
    g.fillRect(0, 0, mapW, mapH);

    // Subtle biome checkerboard variation
    g.fillStyle(biome.checker, 0.028);
    for (let x = 0; x < mapDef.width; x++) {
      for (let y = 0; y < mapDef.height; y++) {
        if ((x + y) % 2 === 0) {
          g.fillRect(x * this.tileSize, y * this.tileSize, this.tileSize, this.tileSize);
        }
      }
    }

    // Layered terrain patches with glowing borders
    for (const p of mapDef.terrain.patches) {
      g.fillStyle(biome.patchFill, 0.78);
      g.fillRect(
        p.x * this.tileSize,
        p.y * this.tileSize,
        p.w * this.tileSize,
        p.h * this.tileSize
      );
      g.lineStyle(1.2, biome.patchStroke, 0.55);
      g.strokeRect(
        p.x * this.tileSize,
        p.y * this.tileSize,
        p.w * this.tileSize,
        p.h * this.tileSize
      );
    }

    // Biome-colored Grid Lines
    g.lineStyle(1, biome.grid, 0.78);
    for (let x = 0; x <= mapDef.width; x++) {
      const px = x * this.tileSize;
      g.lineBetween(px, 0, px, mapH);
    }
    for (let y = 0; y <= mapDef.height; y++) {
      const py = y * this.tileSize;
      g.lineBetween(0, py, mapW, py);
    }

    // Glowing intersection cross-nodes
    g.fillStyle(biome.accent1, 0.42);
    for (let x = 0; x <= mapDef.width; x += 2) {
      for (let y = 0; y <= mapDef.height; y += 2) {
        g.fillRect(x * this.tileSize - 1, y * this.tileSize - 1, 2, 2);
      }
    }

    // Biome-Specific Centerpiece Architecture
    const mcX = mapW / 2;
    const mcY = mapH / 2;

    if (mapDef.id === "ruins") {
      // Surya Volcanic Temple: Molten Magma Veins & Sacred Solar Diamond
      g.lineStyle(3, 0xef4444, 0.35);
      g.lineBetween(this.tileSize * 2, mcY, mapW - this.tileSize * 2, mcY);
      g.lineStyle(2, 0xf59e0b, 0.45);
      g.lineBetween(mcX, this.tileSize * 2, mcX, mapH - this.tileSize * 2);

      const d = this.tileSize * 4.2;
      g.lineStyle(2, 0xfacc15, 0.4);
      g.strokePoints([
        { x: mcX, y: mcY - d },
        { x: mcX + d, y: mcY },
        { x: mcX, y: mcY + d },
        { x: mcX - d, y: mcY },
      ], true);
      g.lineStyle(1.5, 0xf97316, 0.45);
      g.strokeCircle(mcX, mcY, this.tileSize * 2.1);
    } else if (mapDef.id === "tactical_arena") {
      // Shakti Bio-Bunker: Hexagonal Containment Grid & Laser Lanes
      g.lineStyle(1.5, 0x10b981, 0.35);
      g.lineBetween(this.tileSize * 2, mcY, mapW - this.tileSize * 2, mcY);
      const r1 = this.tileSize * 4.4;
      const r2 = this.tileSize * 2.4;
      const hexPts = (rad: number) =>
        Array.from({ length: 6 }, (_, i) => {
          const ang = (Math.PI / 3) * i - Math.PI / 6;
          return { x: mcX + Math.cos(ang) * rad, y: mcY + Math.sin(ang) * rad };
        });
      g.lineStyle(2, 0x10b981, 0.4);
      g.strokePoints(hexPts(r1), true);
      g.lineStyle(1.5, 0x34d399, 0.5);
      g.strokePoints(hexPts(r2), true);
    } else if (mapDef.id === "complex_battlefield") {
      // Kailash Void Citadel: Cosmic Quantum Star Vortex
      g.lineStyle(1.5, 0x9333ea, 0.3);
      g.lineBetween(0, 0, mapW, mapH);
      g.lineBetween(mapW, 0, 0, mapH);
      g.lineStyle(2, 0xa855f7, 0.35);
      g.strokeCircle(mcX, mcY, this.tileSize * 5.2);
      g.lineStyle(2, 0xec4899, 0.45);
      g.strokeCircle(mcX, mcY, this.tileSize * 3.1);
      g.fillStyle(0xa855f7, 0.14);
      g.fillCircle(mcX, mcY, this.tileSize * 1.4);
    } else {
      // Open Arena: Orbital Cyber-Helipad & Sacred Mandala
      const rOuter = this.tileSize * 3.6;
      const rMid = this.tileSize * 2.2;
      const rInner = this.tileSize * 0.9;
      g.lineStyle(1.5, 0x00f0ff, 0.3);
      g.strokeCircle(mcX, mcY, rOuter);
      g.lineStyle(1.5, 0xf59e0b, 0.32);
      g.strokeCircle(mcX, mcY, rMid);
      g.lineStyle(1.5, 0x00f0ff, 0.45);
      g.strokeCircle(mcX, mcY, rInner);
      g.lineStyle(1, 0x00f0ff, 0.2);
      g.lineBetween(mcX - rOuter, mcY, mcX + rOuter, mcY);
      g.lineBetween(mcX, mcY - rOuter, mcX, mcY + rOuter);
    }

    // Glowing Map Border
    g.lineStyle(2.5, biome.accent1, 0.75);
    g.strokeRect(0, 0, mapW, mapH);

    // Spawn markers: Concentric glowing neon cyber-chakras
    for (const [sx, sy] of mapDef.spawns.blue) {
      const c = this.tileToWorld(sx, sy);
      g.lineStyle(1.2, 0x00f0ff, 0.3);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.48);
      g.lineStyle(2, 0x22d3ee, 0.9);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.35);
      g.fillStyle(0x00f0ff, 0.22);
      g.fillCircle(c.x, c.y, this.tileSize * 0.22);
    }
    for (const [sx, sy] of mapDef.spawns.red) {
      const c = this.tileToWorld(sx, sy);
      g.lineStyle(1.2, 0xff4500, 0.3);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.48);
      g.lineStyle(2, 0xfb923c, 0.9);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.35);
      g.fillStyle(0xff4500, 0.22);
      g.fillCircle(c.x, c.y, this.tileSize * 0.22);
    }

    // 2.5D Layered Obstacles with Biome-Specific Architecture
    const elev = 4;
    for (const obs of mapDef.obstacles) {
      const topCol = biome.obsTop[obs.type] ?? 0x1e293b;
      const sideCol = biome.obsSide[obs.type] ?? 0x0f172a;
      const strokeCol = biome.obsStroke[obs.type] ?? biome.accent1;
      const ox = obs.x * this.tileSize + 2;
      const oy = obs.y * this.tileSize + 2;
      const ow = obs.width * this.tileSize - 4;
      const oh = obs.height * this.tileSize - 4;

      // Ground shadow
      g.fillStyle(0x000000, 0.6);
      g.fillRoundedRect(ox + 4, oy + 6, ow, oh, 4);

      // 2.5D extruded side/bottom lip
      g.fillStyle(sideCol, 1);
      g.fillRoundedRect(ox, oy + elev, ow, oh, 4);

      // Top face
      g.fillStyle(topCol, 1);
      g.fillRoundedRect(ox, oy - 1, ow, oh - 2, 4);
      g.lineStyle(1.6, strokeCol, 0.95);
      g.strokeRoundedRect(ox, oy - 1, ow, oh - 2, 4);

      // Specular highlight edge
      g.lineStyle(1, 0xffffff, 0.28);
      g.lineBetween(ox + 3, oy + 1, ox + ow - 3, oy + 1);

      // Glowing Energy Core / Rune on Pillars and Walls
      if (obs.type === "pillar" || obs.type === "wall") {
        const cx = ox + ow / 2;
        const cy = oy + oh / 2 - 1;
        g.fillStyle(biome.obsCore, 0.9);
        g.fillCircle(cx, cy, 3.5);
        g.lineStyle(1, 0xffffff, 0.75);
        g.strokeCircle(cx, cy, 3.5);
      }
    }

    // Spawn Subtle Animated Drifting Ambient Biome Particles
    for (let i = 0; i < 24; i++) {
      const rx = Math.random() * mapW;
      const ry = Math.random() * mapH;
      const pt = this.add
        .circle(rx, ry, 1.5 + Math.random() * 1.5, i % 2 === 0 ? biome.accent1 : biome.accent2, 0.45)
        .setDepth(3);
      this.ambientParticles.push(pt);
      this.tweens.add({
        targets: pt,
        y: ry - 18 - Math.random() * 20,
        alpha: 0.08,
        duration: 2400 + Math.random() * 1800,
        yoyo: true,
        repeat: -1,
        ease: "Sine.easeInOut",
      });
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
      const core = isFire ? 0xfef08a : 0xe0f2fe;

      for (const [tx, ty] of zone.tiles) {
        const px = tx * this.tileSize + 2;
        const py = ty * this.tileSize + 2;
        const sz = this.tileSize - 4;

        // Outer heat / wave distortion glow
        g.fillStyle(fill, 0.28);
        g.fillRoundedRect(px, py, sz, sz, 3);
        g.lineStyle(1.5, stroke, 0.85);
        g.strokeRoundedRect(px, py, sz, sz, 3);

        // Inner glowing core
        const corePad = sz * 0.28;
        g.fillStyle(core, 0.45);
        g.fillRoundedRect(px + corePad, py + corePad, sz - corePad * 2, sz - corePad * 2, 2);

        // Corner warning accents
        g.lineStyle(1.5, isFire ? 0xfacc15 : 0x22d3ee, 0.9);
        g.lineBetween(px, py + 3, px, py);
        g.lineBetween(px, py, px + 3, py);
        g.lineBetween(px + sz, py + sz - 3, px + sz, py + sz);
        g.lineBetween(px + sz, py + sz, px + sz - 3, py + sz);
      }
    }

    // Bhaumastra Earth Walls (2.5D monolithic runic blocks with golden veins)
    for (const wall of state.earth_walls ?? []) {
      if (wall.remaining_ticks <= 0) continue;
      for (const [tx, ty] of wall.tiles) {
        const px = tx * this.tileSize + 2;
        const py = ty * this.tileSize + 2;
        const w = this.tileSize - 4;

        // Shadow
        g.fillStyle(0x000000, 0.55);
        g.fillRoundedRect(px + 4, py + 6, w, w, 4);

        // Base & Top
        g.fillStyle(0x451a03, 1);
        g.fillRoundedRect(px, py + 4, w, w, 4);
        g.fillStyle(0x92400e, 1);
        g.fillRoundedRect(px, py - 1, w, w - 2, 4);
        g.lineStyle(1.8, 0xf59e0b, 0.95);
        g.strokeRoundedRect(px, py - 1, w, w - 2, 4);

        // Golden Runic energy fissure running through center
        g.lineStyle(1.5, 0xfef08a, 0.85);
        g.lineBetween(px + 4, py + w * 0.4, px + w * 0.5, py + w * 0.3);
        g.lineBetween(px + w * 0.5, py + w * 0.3, px + w - 4, py + w * 0.6);
      }
    }

    // Brahmastra Pending Explosions (High-tech orbital targeting array with neon warning brackets)
    for (const exp of state.pending_explosions ?? []) {
      if (exp.countdown <= 0) continue;
      for (const [tx, ty] of exp.tiles) {
        const px = tx * this.tileSize + 1;
        const py = ty * this.tileSize + 1;
        const w = this.tileSize - 2;

        g.fillStyle(0xef4444, 0.28);
        g.fillRect(px, py, w, w);
        g.lineStyle(1.2, 0xfacc15, 0.7);
        g.strokeRect(px, py, w, w);
      }

      // Orbital target lock crosshairs & reticle
      const c = this.tileToWorld(exp.center[0], exp.center[1]);
      const rad = this.tileSize * 1.5;

      g.lineStyle(2, 0xef4444, 0.9);
      g.strokeCircle(c.x, c.y, rad);
      g.lineStyle(2, 0xfef08a, 0.95);
      g.strokeCircle(c.x, c.y, this.tileSize * 0.5);

      // 4 Cardinal targeting tick lines
      g.lineStyle(2, 0xfacc15, 0.95);
      g.lineBetween(c.x - rad - 6, c.y, c.x - rad + 6, c.y);
      g.lineBetween(c.x + rad - 6, c.y, c.x + rad + 6, c.y);
      g.lineBetween(c.x, c.y - rad - 6, c.x, c.y - rad + 6);
      g.lineBetween(c.x, c.y + rad - 6, c.x, c.y + rad + 6);
    }
  }

  private syncBots(bots: BotState[]): void {
    for (const bot of bots) {
      const world = this.tileToWorld(bot.x, bot.y);
      let vis = this.botVisuals.get(bot.id);

      if (!vis) {
        const container = this.add.container(world.x, world.y).setDepth(10);

        // Ground shadow beneath warrior for 2.5D RPG depth
        const shadow = this.add.ellipse(
          2,
          this.tileSize * 0.34,
          this.tileSize * 0.85,
          this.tileSize * 0.4,
          0x000000,
          0.55
        );
        container.add(shadow);

        // Pulsing Cyber-Chakra team aura ring beneath warrior feet
        const teamAuraColor = bot.team === "blue" ? 0x00f0ff : 0xff4500;
        const auraRing = this.add.circle(0, 0, this.tileSize * 0.48, teamAuraColor, 0.1);
        auraRing.setStrokeStyle(1.8, teamAuraColor, 0.75);
        container.add(auraRing);
        this.tweens.add({
          targets: auraRing,
          scale: 1.14,
          alpha: 0.45,
          duration: 1100,
          yoyo: true,
          repeat: -1,
          ease: "Sine.easeInOut",
        });

        let visionRing: Phaser.GameObjects.Arc | undefined;
        if (bot.team === "blue") {
          visionRing = this.add.circle(0, 0, this.tileSize * 5, 0x06b6d4, 0.04);
          visionRing.setStrokeStyle(1.2, 0x06b6d4, 0.22);
          visionRing.setVisible(this.showVision);
          container.add(visionRing);
        }

        const shieldRing = this.add.circle(0, 0, this.tileSize * 0.56, 0x38bdf8, 0.16);
        shieldRing.setStrokeStyle(2, 0x38bdf8, 0.95);
        shieldRing.setVisible(false);
        container.add(shieldRing);

        const barrierRing = this.add.circle(0, 0, this.tileSize * 0.62, 0xf59e0b, 0.18);
        barrierRing.setStrokeStyle(2.5, 0xfacc15, 0.95);
        barrierRing.setVisible(false);
        container.add(barrierRing);

        const bindRing = this.add.circle(0, 0, this.tileSize * 0.52, 0xa855f7, 0.18);
        bindRing.setStrokeStyle(2, 0xc084fc, 0.95);
        bindRing.setVisible(false);
        container.add(bindRing);

        const slowRing = this.add.circle(0, 0, this.tileSize * 0.5, 0x06b6d4, 0.14);
        slowRing.setStrokeStyle(1.5, 0x22d3ee, 0.85);
        slowRing.setVisible(false);
        container.add(slowRing);

        const sleepText = this.add
          .text(this.tileSize * 0.4, -this.tileSize * 0.72, "Zzz", {
            fontSize: "11px",
            fontStyle: "bold",
            fontFamily: "JetBrains Mono, monospace",
            color: "#C4B5FD",
          })
          .setVisible(false);
        container.add(sleepText);

        const rawKey = `${bot.variant}_${bot.team}`;
        const fallbackKey =
          bot.id === "blue_1"
            ? "alpha_striker_blue"
            : bot.id === "blue_2"
            ? "beta_weaver_blue"
            : bot.id === "red_1"
            ? "gamma_enforcer_red"
            : "delta_recon_red";
        const texKey = this.textures.exists(rawKey) ? rawKey : fallbackKey;
        const sprite = this.add.image(0, -6, texKey);
        const spriteSize = this.tileSize * 2.1;
        sprite.setDisplaySize(spriteSize, spriteSize);
        container.add(sprite);

        // Subtle warrior breathing/hover bob
        this.tweens.add({
          targets: sprite,
          y: -5,
          duration: 950,
          yoyo: true,
          repeat: -1,
          ease: "Sine.easeInOut",
        });

        const barW = this.tileSize * 1.05;
        const hpBg = this.add.rectangle(0, -this.tileSize * 0.72, barW, 6, 0x05070d, 0.95);
        hpBg.setStrokeStyle(1, 0x334155, 0.9);
        const hpFill = this.add.rectangle(
          -barW / 2,
          -this.tileSize * 0.72,
          barW,
          5,
          bot.team === "blue" ? 0x00f0ff : 0xff4500
        );
        hpFill.setOrigin(0, 0.5);

        const enFill = this.add.rectangle(
          -barW / 2,
          -this.tileSize * 0.72 + 4.5,
          barW,
          2,
          0xfacc15
        );
        enFill.setOrigin(0, 0.5);

        const label = this.add.text(0, this.tileSize * 0.54, bot.id.toUpperCase(), {
          fontSize: "9px",
          fontStyle: "bold",
          fontFamily: "JetBrains Mono, monospace",
          color: bot.team === "blue" ? "#67E8F9" : "#FDBA74",
          backgroundColor: "#05070Dcc",
          padding: { x: 4, y: 1 },
        });
        label.setOrigin(0.5, 0);

        container.add([hpBg, hpFill, enFill, label]);
        vis = {
          container,
          shadow,
          auraRing,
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

      const barW = this.tileSize * 1.05;
      const hpRatio = Math.max(0, bot.hp / Math.max(1, bot.max_hp));
      vis.hpFill.setDisplaySize(barW * hpRatio, 5);
      vis.hpFill.setFillStyle(
        hpRatio > 0.35 ? (bot.team === "blue" ? 0x00f0ff : 0xff4500) : 0xef4444
      );

      const enRatio = Math.max(0, bot.energy / Math.max(1, bot.max_energy));
      vis.enFill.setDisplaySize(barW * enRatio, 2);

      if (!bot.alive) {
        vis.container.setAlpha(0.26);
        vis.auraRing.setVisible(false);
        if (vis.visionRing) vis.visionRing.setVisible(false);
      } else {
        vis.container.setAlpha(1);
        vis.auraRing.setVisible(true);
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
        } else if (aName === "aindrastra") {
          this.spawnRingBurst(p.x, p.y, this.tileSize * 1.4, 0x38bdf8, 360);
          this.spawnParticles(p.x, p.y, 0xfef08a, 12);
        }
      } else if (evt.event_code === "CHAIN_LIGHTNING" && evt.from_pos && evt.to_pos) {
        const fp = this.tileToWorld(evt.from_pos[0], evt.from_pos[1]);
        const tp = this.tileToWorld(evt.to_pos[0], evt.to_pos[1]);
        const g = this.add.graphics().setDepth(95);
        g.lineStyle(3, 0x38bdf8, 0.95);
        g.beginPath();
        g.moveTo(fp.x, fp.y);
        g.lineTo((fp.x + tp.x) / 2, (fp.y + tp.y) / 2 - 8);
        g.lineTo(tp.x, tp.y);
        g.strokePath();
        this.tweens.add({
          targets: g,
          alpha: 0,
          duration: 380,
          onComplete: () => g.destroy(),
        });
        this.spawnRingBurst(tp.x, tp.y, this.tileSize * 1.1, 0xfef08a, 320);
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
