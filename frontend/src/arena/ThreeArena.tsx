import React, { useCallback, useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { ZoomIn, ZoomOut, Maximize2, Crosshair, Scan, X, Volume2, VolumeX, Trophy } from "lucide-react";
import { MapDefinition, MatchState } from "../types/game";
import { ArenaMinimap } from "./ArenaMinimap";
import {
  playAttackSfx,
  playAstraSfx,
  playKillSfx,
  playVictorySfx,
  isSfxMuted,
  setSfxMuted,
} from "../audio/soundEffects";

interface ThreeArenaProps {
  mapDef: MapDefinition | null;
  matchState: MatchState | null;
  showVision: boolean;
  focusBotRequest?: { botId: string; seq: number } | null;
}

const BOT_SPRITE_URLS: Record<string, string> = {
  blue_1: "/assets/collected/bots/striker.png",
  blue_2: "/assets/collected/bots/guardian.png",
  red_1: "/assets/collected/bots/artillery.png",
  red_2: "/assets/collected/bots/heavy.png",
};

interface BiomeTheme {
  bg: number;
  floorUrl: string;
  floorTint: number;
  gridPrimary: number;
  gridSecondary: number;
  accent: number;
  secondaryAccent: number;
  obsColor: number;
  edgeColor: number;
  particleColor: number;
}

const BIOME_THEMES: Record<string, BiomeTheme> = {
  open_arena: {
    bg: 0x0f1a2e,
    floorUrl: "/assets/collected/terrain/industrial_floor.png",
    floorTint: 0xc8e0ff,
    gridPrimary: 0x38bdf8,
    gridSecondary: 0x3b5984,
    accent: 0x7dd3fc,
    secondaryAccent: 0xfbbf24,
    obsColor: 0x4b6a94,
    edgeColor: 0x7dd3fc,
    particleColor: 0xbae6fd,
  },
  ruins: {
    bg: 0x24140e,
    floorUrl: "/assets/collected/terrain/sand.png",
    floorTint: 0xf5cfb6,
    gridPrimary: 0xf97316,
    gridSecondary: 0x7c3e26,
    accent: 0xfdba74,
    secondaryAccent: 0xfef08a,
    obsColor: 0x8a4e36,
    edgeColor: 0xfdba74,
    particleColor: 0xfed7aa,
  },
  tactical_arena: {
    bg: 0x0e241d,
    floorUrl: "/assets/collected/terrain/toxic.png",
    floorTint: 0xa7f3d0,
    gridPrimary: 0x34d399,
    gridSecondary: 0x275d49,
    accent: 0x6ee7b7,
    secondaryAccent: 0xfde047,
    obsColor: 0x3b6e5c,
    edgeColor: 0x6ee7b7,
    particleColor: 0xa7f3d0,
  },
  complex_battlefield: {
    bg: 0x16112e,
    floorUrl: "/assets/collected/terrain/energy.png",
    floorTint: 0xd8c8ff,
    gridPrimary: 0xc084fc,
    gridSecondary: 0x4c367a,
    accent: 0xe9d5ff,
    secondaryAccent: 0x67e8f9,
    obsColor: 0x5c468f,
    edgeColor: 0xe9d5ff,
    particleColor: 0xf3e8ff,
  },
};

interface ActiveFxItem {
  mesh: THREE.Object3D;
  life: number;
  maxLife: number;
  grow?: number;
  velocity?: THREE.Vector3;
  fadeMat?: THREE.Material;
}

export const ThreeArena: React.FC<ThreeArenaProps> = ({
  mapDef,
  matchState,
  showVision,
}) => {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const lastTickRef = useRef<number>(-1);

  const [autoFollow, setAutoFollow] = useState(true);
  const [sfxMuted, setSfxMutedState] = useState(() => isSfxMuted());
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [announcement, setAnnouncement] = useState<{
    id: number;
    title: string;
    subtitle: string;
    tone: "fire" | "water" | "elim";
  } | null>(null);
  const [endBannerDismissed, setEndBannerDismissed] = useState(false);

  const sceneDataRef = useRef<{
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    renderer: THREE.WebGLRenderer;
    controls: OrbitControls;
    mapGroup: THREE.Group;
    zoneGroup: THREE.Group;
    botGroup: THREE.Group;
    fxGroup: THREE.Group;
    botEntries: Map<
      string,
      {
        group: THREE.Group;
        targetPos: THREE.Vector3;
        sprite: THREE.Mesh;
        ring: THREE.Mesh;
        shield: THREE.Mesh;
        hpBarFill: THREE.Mesh;
        lungeOffset: THREE.Vector3;
      }
    >;
    textures: Map<string, THREE.Texture>;
    loader: THREE.TextureLoader;
    activeFx: ActiveFxItem[];
    envRings: THREE.Object3D[];
    envCrystals: THREE.Object3D[];
    ambientParticles: THREE.Points | null;
    floorShaderMat: THREE.ShaderMaterial | null;
    particleArenaSize: { w: number; h: number };
    shakeRemaining: number;
    shakeIntensity: number;
  } | null>(null);

  const toggleFullscreen = useCallback(async () => {
    const el = wrapperRef.current;
    if (!el) return;
    if (!document.fullscreenElement) {
      await el.requestFullscreen().catch(() => {});
    } else {
      await document.exitFullscreen().catch(() => {});
    }
  }, []);

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", onFs);
    return () => document.removeEventListener("fullscreenchange", onFs);
  }, []);

  // Initialize Three.js Scene
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x04070e);
    scene.fog = new THREE.FogExp2(0x04070e, 0.0085);

    const w = container.clientWidth || 800;
    const h = container.clientHeight || 560;
    const camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 220);
    camera.position.set(0, 26, 26);

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.maxPolarAngle = Math.PI / 2.2;
    controls.minDistance = 8;
    controls.maxDistance = 80;

    // Bright High-Visibility 3D Lighting
    scene.add(new THREE.HemisphereLight(0xf0f9ff, 0x475569, 1.8));
    scene.add(new THREE.AmbientLight(0xffffff, 1.5));
    const keyLight = new THREE.DirectionalLight(0xffffff, 2.0);
    keyLight.position.set(18, 40, 22);
    keyLight.castShadow = true;
    scene.add(keyLight);

    const cyanRim = new THREE.PointLight(0x00e5ff, 3, 75);
    cyanRim.position.set(-18, 14, -12);
    scene.add(cyanRim);

    const amberRim = new THREE.PointLight(0xff7b00, 2.5, 75);
    amberRim.position.set(18, 14, 12);
    scene.add(amberRim);

    const mapGroup = new THREE.Group();
    const zoneGroup = new THREE.Group();
    const botGroup = new THREE.Group();
    const fxGroup = new THREE.Group();
    scene.add(mapGroup, zoneGroup, botGroup, fxGroup);

    const loader = new THREE.TextureLoader();
    const textures = new Map<string, THREE.Texture>();
    Object.entries(BOT_SPRITE_URLS).forEach(([id, url]) => {
      const tex = loader.load(url);
      tex.colorSpace = THREE.SRGBColorSpace;
      textures.set(id, tex);
    });

    sceneDataRef.current = {
      scene,
      camera,
      renderer,
      controls,
      mapGroup,
      zoneGroup,
      botGroup,
      fxGroup,
      botEntries: new Map(),
      textures,
      loader,
      activeFx: [],
      envRings: [],
      envCrystals: [],
      ambientParticles: null,
      floorShaderMat: null,
      particleArenaSize: { w: 40, h: 40 },
      shakeRemaining: 0,
      shakeIntensity: 0,
    };

    let animId = 0;
    const clock = new THREE.Clock();
    const animate = () => {
      animId = requestAnimationFrame(animate);
      const dt = Math.min(clock.getDelta(), 0.05);
      const data = sceneDataRef.current;
      if (!data) return;

      // Animate 3D arena floor shader, hologram rings, floating crystals & rising biome particles
      if (data.floorShaderMat) {
        data.floorShaderMat.uniforms.uTime.value = clock.elapsedTime;
      }
      data.envRings.forEach((ring, idx) => {
        ring.rotation.z += dt * (idx % 2 === 0 ? 0.55 : -0.8);
      });
      data.envCrystals.forEach((crys, idx) => {
        crys.rotation.y += dt * 1.6;
        crys.position.y = 4.3 + Math.sin(clock.elapsedTime * 2.5 + idx) * 0.35;
      });
      if (data.ambientParticles) {
        const posAttr = data.ambientParticles.geometry.getAttribute("position") as THREE.BufferAttribute;
        for (let i = 0; i < posAttr.count; i++) {
          let y = posAttr.getY(i) + dt * 1.4;
          if (y > 9) y = 0.2;
          posAttr.setY(i, y);
        }
        posAttr.needsUpdate = true;
      }

      // Animate bot positions, billboard sprites, rotating rings, and shields
      data.botEntries.forEach((entry) => {
        entry.group.position.lerp(entry.targetPos, 0.25);
        entry.lungeOffset.lerp(new THREE.Vector3(0, 0, 0), 0.18);

        entry.sprite.quaternion.copy(data.camera.quaternion);
        entry.sprite.position.set(
          entry.lungeOffset.x,
          1.45 + Math.sin(clock.elapsedTime * 3.6 + entry.group.position.x) * 0.09,
          entry.lungeOffset.z
        );

        const hpSprite = entry.hpBarFill.parent;
        if (hpSprite) {
          hpSprite.quaternion.copy(data.camera.quaternion);
        }

        entry.ring.rotation.z += dt * 1.8;
        if (entry.shield.visible) {
          entry.shield.rotation.y += dt * 1.4;
        }
      });

      // Animate projectiles, explosions & lasers
      for (let i = data.activeFx.length - 1; i >= 0; i--) {
        const fx = data.activeFx[i];
        fx.life -= dt;
        if (fx.velocity) {
          fx.mesh.position.addScaledVector(fx.velocity, dt);
        }
        if (fx.grow) {
          const s = 1 + (1 - Math.max(0, fx.life) / fx.maxLife) * fx.grow;
          fx.mesh.scale.set(s, s, s);
        }
        if (fx.fadeMat && "opacity" in fx.fadeMat) {
          (fx.fadeMat as THREE.MeshBasicMaterial).opacity = Math.max(0, fx.life / fx.maxLife);
        }
        if (fx.life <= 0) {
          data.fxGroup.remove(fx.mesh);
          data.activeFx.splice(i, 1);
        }
      }

      // Camera shake impulse
      data.controls.update();
      if (data.shakeRemaining > 0) {
        data.shakeRemaining -= dt;
        const mag = data.shakeIntensity * (data.shakeRemaining / 0.3);
        data.camera.position.x += (Math.random() - 0.5) * mag;
        data.camera.position.y += (Math.random() - 0.5) * mag;
      }

      data.renderer.render(data.scene, data.camera);
    };
    animate();

    const ro = new ResizeObserver(() => {
      const cw = container.clientWidth;
      const ch = container.clientHeight;
      if (cw > 0 && ch > 0) {
        camera.aspect = cw / ch;
        camera.updateProjectionMatrix();
        renderer.setSize(cw, ch);
      }
    });
    ro.observe(container);

    return () => {
      cancelAnimationFrame(animId);
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      sceneDataRef.current = null;
    };
  }, []);

  // Build Animated 3D Biome Floor, Holograms, Corner Pylons & Obstacles
  useEffect(() => {
    const data = sceneDataRef.current;
    if (!data || !mapDef) return;

    data.mapGroup.clear();
    data.envRings = [];
    data.envCrystals = [];
    data.ambientParticles = null;
    data.floorShaderMat = null;

    const mw = mapDef.width;
    const mh = mapDef.height;
    const theme = BIOME_THEMES[mapDef.id] ?? BIOME_THEMES.open_arena;

    data.scene.background = new THREE.Color(theme.bg);
    data.scene.fog = new THREE.FogExp2(theme.bg, 0.0032);

    const floorShaderMat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 },
        uBaseColor: { value: new THREE.Color(theme.obsColor).multiplyScalar(0.55) },
        uAccentColor: { value: new THREE.Color(theme.accent) },
        uSecondaryColor: { value: new THREE.Color(theme.secondaryAccent) },
        uGridColor: { value: new THREE.Color(theme.gridPrimary) },
      },
      vertexShader: `
        varying vec2 vWorldXZ;
        void main() {
          vec4 worldPos = modelMatrix * vec4(position, 1.0);
          vWorldXZ = worldPos.xz;
          gl_Position = projectionMatrix * viewMatrix * worldPos;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uBaseColor;
        uniform vec3 uAccentColor;
        uniform vec3 uSecondaryColor;
        uniform vec3 uGridColor;
        varying vec2 vWorldXZ;

        void main() {
          vec2 p = vWorldXZ;
          vec2 cell = floor(p);
          float checker = mod(cell.x + cell.y, 2.0);
          vec3 col = uBaseColor * (0.95 + 0.1 * checker);

          // Crisp subtle tile borders
          vec2 f = abs(fract(p) - 0.5);
          float border = smoothstep(0.45, 0.49, max(f.x, f.y));
          col = mix(col, uGridColor * 0.85, border * 0.38);

          // Subtle center sanctuary glow (soft breathing, no strobe waves)
          float dist = length(p);
          float centerGlow = exp(-dist * 0.12) * (0.14 + 0.04 * sin(uTime * 1.5));
          col += uAccentColor * centerGlow;

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    data.floorShaderMat = floorShaderMat;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(mw, mh), floorShaderMat);
    floor.rotation.x = -Math.PI / 2;
    data.mapGroup.add(floor);

    const grid = new THREE.GridHelper(Math.max(mw, mh), Math.max(mw, mh), theme.gridPrimary, theme.gridSecondary);
    grid.position.y = 0.02;
    data.mapGroup.add(grid);

    // Animated Dual Center Hologram Rings
    const outerHolo = new THREE.Mesh(
      new THREE.RingGeometry(3.6, 3.9, 6),
      new THREE.MeshBasicMaterial({ color: theme.accent, side: THREE.DoubleSide, transparent: true, opacity: 0.55 })
    );
    outerHolo.rotation.x = -Math.PI / 2;
    outerHolo.position.y = 0.03;
    data.mapGroup.add(outerHolo);
    data.envRings.push(outerHolo);

    const innerHolo = new THREE.Mesh(
      new THREE.RingGeometry(1.8, 2.05, 4),
      new THREE.MeshBasicMaterial({ color: theme.secondaryAccent, side: THREE.DoubleSide, transparent: true, opacity: 0.6 })
    );
    innerHolo.rotation.x = -Math.PI / 2;
    innerHolo.position.y = 0.035;
    data.mapGroup.add(innerHolo);
    data.envRings.push(innerHolo);

    // Glowing Energy Perimeter Frame
    const borderMat = new THREE.MeshBasicMaterial({ color: theme.accent, transparent: true, opacity: 0.75 });
    const hBeamGeo = new THREE.BoxGeometry(mw + 0.4, 0.22, 0.22);
    const vBeamGeo = new THREE.BoxGeometry(0.22, 0.22, mh + 0.4);
    const topBeam = new THREE.Mesh(hBeamGeo, borderMat);
    topBeam.position.set(0, 0.14, -mh / 2);
    const botBeam = new THREE.Mesh(hBeamGeo, borderMat);
    botBeam.position.set(0, 0.14, mh / 2);
    const leftBeam = new THREE.Mesh(vBeamGeo, borderMat);
    leftBeam.position.set(-mw / 2, 0.14, 0);
    const rightBeam = new THREE.Mesh(vBeamGeo, borderMat);
    rightBeam.position.set(mw / 2, 0.14, 0);
    data.mapGroup.add(topBeam, botBeam, leftBeam, rightBeam);

    // 4 Corner Stadium Pylons + Floating Spinning Crystals
    const pylonMat = new THREE.MeshStandardMaterial({ color: theme.obsColor, roughness: 0.35, metalness: 0.8 });
    const crystalMat = new THREE.MeshBasicMaterial({ color: theme.accent, wireframe: true });
    const corners: [number, number][] = [
      [-mw / 2, -mh / 2],
      [mw / 2, -mh / 2],
      [-mw / 2, mh / 2],
      [mw / 2, mh / 2],
    ];
    for (const [cx, cz] of corners) {
      const pylon = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.85, 3.4, 6), pylonMat);
      pylon.position.set(cx, 1.7, cz);
      data.mapGroup.add(pylon);

      const crystal = new THREE.Mesh(new THREE.OctahedronGeometry(0.75, 0), crystalMat);
      crystal.position.set(cx, 4.3, cz);
      data.mapGroup.add(crystal);
      data.envCrystals.push(crystal);
    }

    // Spawn Pad Beacons
    const addSpawnBeacons = (spawns: [number, number][], color: number) => {
      for (const [sx, sy] of spawns) {
        const pad = new THREE.Mesh(
          new THREE.RingGeometry(0.45, 0.65, 16),
          new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide, transparent: true, opacity: 0.65 })
        );
        pad.rotation.x = -Math.PI / 2;
        pad.position.set(sx + 0.5 - mw / 2, 0.03, sy + 0.5 - mh / 2);
        data.mapGroup.add(pad);
      }
    };
    addSpawnBeacons(mapDef.spawns?.blue ?? [], 0x00e5ff);
    addSpawnBeacons(mapDef.spawns?.red ?? [], 0xff4d4d);

    // Rising Ambient 3D Particles (Embers / Spores / Cyber Sparks)
    const pCount = 130;
    const pPositions = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      pPositions[i * 3] = (Math.random() - 0.5) * mw;
      pPositions[i * 3 + 1] = Math.random() * 8.5 + 0.2;
      pPositions[i * 3 + 2] = (Math.random() - 0.5) * mh;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(pPositions, 3));
    const pMat = new THREE.PointsMaterial({
      color: theme.particleColor,
      size: 0.28,
      transparent: true,
      opacity: 0.75,
    });
    const points = new THREE.Points(pGeo, pMat);
    data.mapGroup.add(points);
    data.ambientParticles = points;

    // Extruded 3D Obstacles & Crates with Biome Neon Trim
    const obsMat = new THREE.MeshStandardMaterial({
      color: theme.obsColor,
      roughness: 0.4,
      metalness: 0.65,
    });
    const crateMat = new THREE.MeshStandardMaterial({
      color: 0x4b2c16,
      roughness: 0.5,
      metalness: 0.4,
    });
    const edgeMat = new THREE.LineBasicMaterial({ color: theme.edgeColor, transparent: true, opacity: 0.85 });
    const crateEdgeMat = new THREE.LineBasicMaterial({ color: theme.secondaryAccent, transparent: true, opacity: 0.85 });

    for (const obs of mapDef.obstacles) {
      const ow = obs.width || 1;
      const oh = obs.height || 1;
      const height3d = obs.blocks_vision ? 2.2 : 1.05;
      const geo = new THREE.BoxGeometry(ow * 0.94, height3d, oh * 0.94);
      const isCrate = obs.type === "crate";
      const mesh = new THREE.Mesh(geo, isCrate ? crateMat : obsMat);
      mesh.position.set(obs.x + ow / 2 - mw / 2, height3d / 2, obs.y + oh / 2 - mh / 2);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo), isCrate ? crateEdgeMat : edgeMat));
      data.mapGroup.add(mesh);
    }

    const camDist = Math.max(mw, mh) * 0.52;
    data.camera.position.set(0, camDist * 0.95, camDist * 0.95);
    data.controls.target.set(0, 0, 0);
    data.controls.update();
  }, [mapDef]);

  // Sync Bots, Zones, Shields, Projectiles & Astras
  useEffect(() => {
    const data = sceneDataRef.current;
    if (!data || !mapDef || !matchState) return;

    if (matchState.status === "running" && endBannerDismissed) {
      setEndBannerDismissed(false);
    }

    const mw = mapDef.width;
    const mh = mapDef.height;
    const toWorld = (gx: number, gy: number) =>
      new THREE.Vector3(gx + 0.5 - mw / 2, 0, gy + 0.5 - mh / 2);

    // Active Fire / Water Zones & Earth Walls
    data.zoneGroup.clear();
    for (const zone of matchState.active_zones ?? []) {
      if (zone.remaining_ticks <= 0) continue;
      const isFire = zone.kind === "fire";
      const zoneMat = new THREE.MeshBasicMaterial({
        color: isFire ? 0xff5500 : 0x00b4ff,
        transparent: true,
        opacity: 0.45,
        side: THREE.DoubleSide,
      });
      for (const [zx, zy] of zone.tiles) {
        const tile = new THREE.Mesh(new THREE.PlaneGeometry(0.92, 0.92), zoneMat);
        tile.rotation.x = -Math.PI / 2;
        tile.position.set(zx + 0.5 - mw / 2, 0.03, zy + 0.5 - mh / 2);
        data.zoneGroup.add(tile);
      }
    }

    for (const exp of matchState.pending_explosions ?? []) {
      const warnMat = new THREE.MeshBasicMaterial({
        color: 0xff2200,
        wireframe: true,
        transparent: true,
        opacity: 0.7,
      });
      const col = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.5, 6, 16), warnMat);
      col.position.set(exp.center[0] + 0.5 - mw / 2, 3, exp.center[1] + 0.5 - mh / 2);
      data.zoneGroup.add(col);
    }

    for (const wall of matchState.earth_walls ?? []) {
      if (wall.remaining_ticks <= 0) continue;
      const wallMat = new THREE.MeshStandardMaterial({ color: 0x92400e, roughness: 0.8 });
      for (const [wx, wy] of wall.tiles) {
        const block = new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.6, 0.9), wallMat);
        block.position.set(wx + 0.5 - mw / 2, 0.8, wy + 0.5 - mh / 2);
        data.zoneGroup.add(block);
      }
    }

    // Bots
    for (const bot of matchState.bots) {
      const wp = toWorld(bot.x, bot.y);
      let entry = data.botEntries.get(bot.id);

      if (!entry) {
        const group = new THREE.Group();
        group.position.copy(wp);

        const isBlue = bot.team === "blue";
        const color = isBlue ? 0x00e5ff : 0xff4d4d;

        // Rotating Neon Base Ring
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(0.85, 1.08, 32),
          new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
        );
        ring.rotation.x = -Math.PI / 2;
        ring.position.y = 0.04;
        group.add(ring);

        // Grounded 3D Shadow
        const shadow = new THREE.Mesh(
          new THREE.CircleGeometry(0.95, 24),
          new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.55 })
        );
        shadow.rotation.x = -Math.PI / 2;
        shadow.position.y = 0.025;
        group.add(shadow);

        // Exact Collected Mech Image Standee (Vivid Unlit Billboard)
        const tex = data.textures.get(bot.id) || data.textures.get("blue_1");
        const sprite = new THREE.Mesh(
          new THREE.PlaneGeometry(2.85, 2.85),
          new THREE.MeshBasicMaterial({
            map: tex,
            transparent: true,
            alphaTest: 0.08,
            side: THREE.DoubleSide,
          })
        );
        sprite.position.y = 1.45;
        group.add(sprite);

        // 3D Energy Defense Shield Dome (visible when defending or shielded)
        const shield = new THREE.Mesh(
          new THREE.IcosahedronGeometry(1.55, 1),
          new THREE.MeshBasicMaterial({
            color: isBlue ? 0x38bdf8 : 0xfb923c,
            wireframe: true,
            transparent: true,
            opacity: 0.65,
          })
        );
        shield.position.y = 1.35;
        shield.visible = false;
        group.add(shield);

        // Floating 3D HP Bar above Mech
        const hpContainer = new THREE.Group();
        hpContainer.position.y = 3.15;
        const hpBg = new THREE.Mesh(
          new THREE.PlaneGeometry(2.0, 0.22),
          new THREE.MeshBasicMaterial({ color: 0x0f172a, side: THREE.DoubleSide })
        );
        const hpBarFill = new THREE.Mesh(
          new THREE.PlaneGeometry(1.92, 0.14),
          new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
        );
        hpBarFill.position.z = 0.01;
        hpContainer.add(hpBg, hpBarFill);
        group.add(hpContainer);

        data.botGroup.add(group);
        entry = {
          group,
          targetPos: wp,
          sprite,
          ring,
          shield,
          hpBarFill,
          lungeOffset: new THREE.Vector3(),
        };
        data.botEntries.set(bot.id, entry);
      } else {
        entry.targetPos.copy(wp);
      }

      entry.group.visible = bot.alive;
      const hpRatio = Math.max(0.01, Math.min(1, bot.hp / (bot.max_hp || 100)));
      entry.hpBarFill.scale.x = hpRatio;
      entry.hpBarFill.position.x = -(1 - hpRatio) * 0.96;

      // Show glowing 3D shield dome when defending or Brahmadanda shield is active
      entry.shield.visible = bot.alive && (bot.defending || (bot.shield_hp ?? 0) > 0);
    }

    // Auto-follow centroid of alive bots smoothly
    if (autoFollow) {
      const aliveBots = matchState.bots.filter((b) => b.alive);
      if (aliveBots.length > 0) {
        let sx = 0;
        let sz = 0;
        for (const b of aliveBots) {
          const p = toWorld(b.x, b.y);
          sx += p.x;
          sz += p.z;
        }
        const cx = sx / aliveBots.length;
        const cz = sz / aliveBots.length;
        data.controls.target.lerp(new THREE.Vector3(cx, 0.5, cz), 0.15);
      }
    }

    // Per-Tick Combat VFX + SFX + Announcements
    if (matchState.tick !== lastTickRef.current) {
      lastTickRef.current = matchState.tick;
      const tickEvents = matchState.events.filter((e) => e.tick === matchState.tick);

      const explosionEvt = tickEvents.find((e) => e.type === "explosion");
      const astraEvt = tickEvents.find((e) => e.type === "astra" && e.to_pos);
      const elimEvents = tickEvents.filter((e) => e.type === "elimination");
      const attackEvents = tickEvents.filter((e) => e.type === "attack");

      if (explosionEvt || astraEvt) playAstraSfx();
      else if (elimEvents.length > 0) playKillSfx();
      else if (attackEvents.length > 0) playAttackSfx();

      if (matchState.status === "completed") playVictorySfx();

      if (explosionEvt) {
        setAnnouncement({
          id: Date.now(),
          title: "BRAHMASTRA DETONATED",
          subtitle: explosionEvt.message,
          tone: "fire",
        });
      } else if (astraEvt) {
        const name = (astraEvt.astra_name ?? "astra").toUpperCase();
        const isFire = name === "AGNEYASTRA" || name === "BRAHMASTRA" || name === "BHAUMASTRA";
        setAnnouncement({
          id: Date.now(),
          title: `${name} UNLEASHED`,
          subtitle: astraEvt.message,
          tone: isFire ? "fire" : "water",
        });
      } else if (elimEvents.length > 0) {
        setAnnouncement({
          id: Date.now(),
          title: elimEvents.length >= 2 ? "DOUBLE ELIMINATION" : "BOT ELIMINATED",
          subtitle: elimEvents.map((e) => e.target_id).join(" & ") + " destroyed!",
          tone: "elim",
        });
      }

      // Spawn 3D Projectiles, Beams, Pillars & Explosions
      for (const evt of tickEvents) {
        if (evt.type === "attack" && evt.from_pos && evt.to_pos) {
          const p1 = toWorld(evt.from_pos[0], evt.from_pos[1]).setY(1.3);
          const p2 = toWorld(evt.to_pos[0], evt.to_pos[1]).setY(1.3);
          const isBlueActor = (evt.actor_id ?? "").startsWith("blue");
          const atkColor = isBlueActor ? 0x00e5ff : 0xff5522;

          // Attacker lunge impulse toward target
          if (evt.actor_id) {
            const actorEntry = data.botEntries.get(evt.actor_id);
            if (actorEntry) {
              const dir = p2.clone().sub(p1).normalize().multiplyScalar(0.55);
              actorEntry.lungeOffset.copy(dir);
            }
          }

          // Bright Laser Beam
          const beamMat = new THREE.LineBasicMaterial({ color: atkColor, transparent: true, opacity: 1 });
          const beam = new THREE.Line(new THREE.BufferGeometry().setFromPoints([p1, p2]), beamMat);
          data.fxGroup.add(beam);
          data.activeFx.push({ mesh: beam, life: 0.25, maxLife: 0.25, fadeMat: beamMat });

          // Flying Plasma Bolt
          const boltMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 1 });
          const bolt = new THREE.Mesh(new THREE.SphereGeometry(0.26, 10, 10), boltMat);
          bolt.position.copy(p1);
          const vel = p2.clone().sub(p1).divideScalar(0.18);
          data.fxGroup.add(bolt);
          data.activeFx.push({ mesh: bolt, life: 0.18, maxLife: 0.18, velocity: vel, fadeMat: boltMat });

          // Target Impact Shockwave Ring
          const impMat = new THREE.MeshBasicMaterial({
            color: atkColor,
            transparent: true,
            opacity: 0.9,
            side: THREE.DoubleSide,
          });
          const impRing = new THREE.Mesh(new THREE.RingGeometry(0.3, 0.55, 24), impMat);
          impRing.rotation.x = -Math.PI / 2;
          impRing.position.set(p2.x, 0.2, p2.z);
          data.fxGroup.add(impRing);
          data.activeFx.push({ mesh: impRing, life: 0.32, maxLife: 0.32, grow: 2.2, fadeMat: impMat });
        } else if ((evt.type === "astra" || evt.type === "explosion") && evt.to_pos) {
          const center = toWorld(evt.to_pos[0], evt.to_pos[1]);
          const isWater = (evt.astra_name ?? "").includes("varuna") || (evt.astra_name ?? "").includes("vayu");
          const astraColor = isWater ? 0x00e5ff : 0xff6b00;

          // Rising Energy Pillar
          const pillarMat = new THREE.MeshBasicMaterial({
            color: astraColor,
            transparent: true,
            opacity: 0.75,
          });
          const pillar = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.4, 14, 24), pillarMat);
          pillar.position.set(center.x, 7, center.z);
          data.fxGroup.add(pillar);
          data.activeFx.push({ mesh: pillar, life: 0.55, maxLife: 0.55, fadeMat: pillarMat });

          // Expanding 3D Shockwave Dome
          const domeMat = new THREE.MeshBasicMaterial({
            color: astraColor,
            wireframe: true,
            transparent: true,
            opacity: 0.9,
          });
          const dome = new THREE.Mesh(new THREE.SphereGeometry(1.1, 18, 18), domeMat);
          dome.position.set(center.x, 0.5, center.z);
          data.fxGroup.add(dome);
          data.activeFx.push({ mesh: dome, life: 0.55, maxLife: 0.55, grow: 3.2, fadeMat: domeMat });

          data.shakeRemaining = 0.3;
          data.shakeIntensity = 0.65;
        } else if (evt.type === "elimination" && evt.to_pos) {
          const center = toWorld(evt.to_pos[0], evt.to_pos[1]);
          const blastMat = new THREE.MeshBasicMaterial({
            color: 0xff2244,
            wireframe: true,
            transparent: true,
            opacity: 1,
          });
          const blast = new THREE.Mesh(new THREE.IcosahedronGeometry(1.0, 1), blastMat);
          blast.position.set(center.x, 1.0, center.z);
          data.fxGroup.add(blast);
          data.activeFx.push({ mesh: blast, life: 0.6, maxLife: 0.6, grow: 3.5, fadeMat: blastMat });

          data.shakeRemaining = 0.3;
          data.shakeIntensity = 0.8;
        }
      }
    }
  }, [mapDef, matchState, showVision, autoFollow, endBannerDismissed]);

  useEffect(() => {
    if (!announcement) return;
    const t = setTimeout(() => setAnnouncement(null), 2600);
    return () => clearTimeout(t);
  }, [announcement]);

  const stats = matchState?.results;

  return (
    <div
      ref={wrapperRef}
      className={`relative w-full h-full bg-[#04070E] overflow-hidden select-none ${
        isFullscreen ? "fixed inset-0 z-50" : "rounded-lg border border-cyan-500/20"
      }`}
    >
      <div ref={containerRef} className="w-full h-full" />

      {/* Top-Left Status */}
      <div className="absolute top-3 left-3 flex items-center gap-2 pointer-events-none">
        {mapDef && (
          <div className="px-3 py-1.5 bg-[#060A13]/90 backdrop-blur-md border border-cyan-500/30 text-[11px] font-mono-tech text-cyan-200 rounded shadow-lg flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full ${
                matchState?.status === "running" ? "bg-emerald-400 animate-ping" : "bg-cyan-400"
              }`}
            />
            <span>
              3D ARENA // {mapDef.name.toUpperCase()} ({mapDef.width}x{mapDef.height})
            </span>
            {matchState && (
              <span className="pl-2 border-l border-white/15 text-amber-300 font-bold">
                TICK {matchState.tick} / {matchState.max_ticks}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Center Announcement Banner */}
      {announcement && (
        <div
          key={announcement.id}
          className="absolute top-14 left-1/2 -translate-x-1/2 pointer-events-none z-20 animate-bounce"
        >
          <div
            className={`px-5 py-2 rounded-lg border backdrop-blur-md shadow-2xl text-center ${
              announcement.tone === "fire"
                ? "bg-orange-950/90 border-orange-400/70 text-orange-100"
                : announcement.tone === "water"
                ? "bg-cyan-950/90 border-cyan-400/70 text-cyan-100"
                : "bg-rose-950/90 border-rose-400/70 text-rose-100"
            }`}
          >
            <div className="text-xs font-orbitron font-bold tracking-widest">{announcement.title}</div>
            <div className="text-[11px] font-mono-tech opacity-85">{announcement.subtitle}</div>
          </div>
        </div>
      )}

      {/* Top-Right Controls */}
      <div className="absolute top-3 right-3 z-20 flex items-center gap-1.5 bg-[#060A13]/90 backdrop-blur-md border border-cyan-500/30 rounded-md p-1 shadow-xl">
        <button
          onClick={() => {
            const next = !isSfxMuted();
            setSfxMuted(next);
            setSfxMutedState(next);
          }}
          title={sfxMuted ? "Unmute SFX" : "Mute SFX"}
          className={`p-1.5 rounded cursor-pointer ${
            sfxMuted ? "text-slate-500" : "text-cyan-300 hover:bg-cyan-500/20"
          }`}
        >
          {sfxMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
        </button>
        <button
          onClick={() => {
            const d = sceneDataRef.current;
            if (d) d.camera.position.multiplyScalar(0.85);
          }}
          title="Zoom In"
          className="p-1.5 rounded text-slate-300 hover:text-cyan-300 hover:bg-cyan-500/20 cursor-pointer"
        >
          <ZoomIn className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => {
            const d = sceneDataRef.current;
            if (d) d.camera.position.multiplyScalar(1.15);
          }}
          title="Zoom Out"
          className="p-1.5 rounded text-slate-300 hover:text-cyan-300 hover:bg-cyan-500/20 cursor-pointer"
        >
          <ZoomOut className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => {
            const d = sceneDataRef.current;
            if (d && mapDef) {
              const dist = Math.max(mapDef.width, mapDef.height) * 0.52;
              d.camera.position.set(0, dist * 0.95, dist * 0.95);
              d.controls.target.set(0, 0, 0);
              d.controls.update();
            }
          }}
          title="Reset Camera"
          className="p-1.5 rounded text-slate-300 hover:text-cyan-300 hover:bg-cyan-500/20 cursor-pointer"
        >
          <Scan className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setAutoFollow((v) => !v)}
          className={`px-2 py-1 rounded text-[10px] font-mono-tech flex items-center gap-1 cursor-pointer ${
            autoFollow ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40" : "text-slate-400"
          }`}
        >
          <Crosshair className="w-3 h-3" /> AUTO
        </button>
        <button
          onClick={toggleFullscreen}
          className="px-2 py-1 rounded text-[10px] font-mono-tech flex items-center gap-1 cursor-pointer bg-slate-800/80 text-slate-200 hover:bg-cyan-500/20"
        >
          {isFullscreen ? (
            <>
              <X className="w-3 h-3" /> EXIT
            </>
          ) : (
            <>
              <Maximize2 className="w-3 h-3" /> FULL
            </>
          )}
        </button>
      </div>

      {/* End-of-Match Victory Banner */}
      {matchState?.status === "completed" && stats && !endBannerDismissed && (
        <div className="absolute bottom-3 left-3 z-20 w-72 bg-[#060A13]/95 backdrop-blur-md border border-cyan-500/40 rounded-lg p-3.5 shadow-2xl">
          <div className="flex items-center justify-between mb-1.5">
            <div className="flex items-center gap-2 text-xs font-orbitron font-bold text-cyan-300">
              <Trophy className="w-4 h-4 text-amber-400" />
              {stats.winner === "blue"
                ? "VICTORY // BLUE SQUAD"
                : stats.winner === "red"
                ? "VICTORY // RED SQUAD"
                : "MATCH DRAW"}
            </div>
            <button
              onClick={() => setEndBannerDismissed(true)}
              className="text-slate-400 hover:text-white cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="text-[11px] text-slate-300 font-mono-tech mb-2">{stats.reason}</div>
          <div className="grid grid-cols-3 gap-1.5 text-center font-mono-tech text-[10px]">
            <div className="bg-slate-900/90 rounded p-1.5">
              <div className="text-slate-400">TICKS</div>
              <div className="text-white font-bold">{stats.duration_ticks}</div>
            </div>
            <div className="bg-cyan-950/60 rounded p-1.5">
              <div className="text-cyan-400">BLUE HP</div>
              <div className="text-cyan-200 font-bold">{stats.blue_remaining_hp}</div>
            </div>
            <div className="bg-orange-950/60 rounded p-1.5">
              <div className="text-orange-400">RED HP</div>
              <div className="text-orange-200 font-bold">{stats.red_remaining_hp}</div>
            </div>
          </div>
        </div>
      )}

      {/* Minimap */}
      {mapDef && (
        <div className="absolute bottom-3 right-3 z-10 pointer-events-auto">
          <ArenaMinimap
            mapDef={mapDef}
            matchState={matchState}
            onFocusTile={(gx, gy) => {
              const d = sceneDataRef.current;
              if (d) {
                d.controls.target.set(gx + 0.5 - mapDef.width / 2, 0, gy + 0.5 - mapDef.height / 2);
                d.controls.update();
              }
            }}
          />
        </div>
      )}
    </div>
  );
};
