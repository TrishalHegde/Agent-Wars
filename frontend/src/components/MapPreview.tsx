import React from "react";
import { MapDefinition } from "../types/game";

interface MapPreviewProps {
  map: MapDefinition;
  className?: string;
}

interface BiomeTheme {
  subtitle: string;
  bgBase: string;
  spotInner: string;
  spotOuter: string;
  gridColor: string;
  dotColor: string;
  patchFill: string;
  patchStroke: string;
  primaryAccent: string;
  secondaryAccent: string;
  borderGlow: string;
  obstacles: Record<string, { fill: string; stroke: string; core: string }>;
}

const BIOMES: Record<string, BiomeTheme> = {
  open_arena: {
    subtitle: "ORBITAL SKY DECK",
    bgBase: "#030914",
    spotInner: "#082F49",
    spotOuter: "#030914",
    gridColor: "#0E2A47",
    dotColor: "#00F0FF",
    patchFill: "#081C33",
    patchStroke: "#0284C7",
    primaryAccent: "#00F0FF",
    secondaryAccent: "#38BDF8",
    borderGlow: "#00F0FF",
    obstacles: {
      wall: { fill: "#0F172A", stroke: "#38BDF8", core: "#00F0FF" },
      pillar: { fill: "#1E293B", stroke: "#00F0FF", core: "#7DF4FF" },
      crate: { fill: "#78350F", stroke: "#F59E0B", core: "#FACC15" },
      rock: { fill: "#1E293B", stroke: "#64748B", core: "#94A3B8" },
      ruin: { fill: "#334155", stroke: "#38BDF8", core: "#00F0FF" },
    },
  },
  ruins: {
    subtitle: "SURYA VOLCANIC TEMPLE",
    bgBase: "#140805",
    spotInner: "#451A03",
    spotOuter: "#120604",
    gridColor: "#2C160C",
    dotColor: "#F59E0B",
    patchFill: "#241008",
    patchStroke: "#B45309",
    primaryAccent: "#F59E0B",
    secondaryAccent: "#EF4444",
    borderGlow: "#F97316",
    obstacles: {
      wall: { fill: "#291812", stroke: "#F59E0B", core: "#FDE047" },
      pillar: { fill: "#3D1D14", stroke: "#FB923C", core: "#FACC15" },
      crate: { fill: "#451A03", stroke: "#FACC15", core: "#FEF08A" },
      rock: { fill: "#271C19", stroke: "#D97706", core: "#F97316" },
      ruin: { fill: "#3B1510", stroke: "#EF4444", core: "#F59E0B" },
    },
  },
  tactical_arena: {
    subtitle: "SHAKTI BIO-BUNKER",
    bgBase: "#03100C",
    spotInner: "#064E3B",
    spotOuter: "#020B08",
    gridColor: "#0B2E23",
    dotColor: "#10B981",
    patchFill: "#072219",
    patchStroke: "#059669",
    primaryAccent: "#10B981",
    secondaryAccent: "#34D399",
    borderGlow: "#10B981",
    obstacles: {
      wall: { fill: "#0F2922", stroke: "#10B981", core: "#6EE7B7" },
      pillar: { fill: "#064E3B", stroke: "#34D399", core: "#A7F3D0" },
      crate: { fill: "#422006", stroke: "#EAB308", core: "#FDE047" },
      rock: { fill: "#132A24", stroke: "#059669", core: "#34D399" },
      ruin: { fill: "#1E293B", stroke: "#10B981", core: "#6EE7B7" },
    },
  },
  complex_battlefield: {
    subtitle: "KAILASH VOID CITADEL",
    bgBase: "#0B0414",
    spotInner: "#3B0764",
    spotOuter: "#080310",
    gridColor: "#24103B",
    dotColor: "#D946EF",
    patchFill: "#1A0B2E",
    patchStroke: "#9333EA",
    primaryAccent: "#D946EF",
    secondaryAccent: "#8B5CF6",
    borderGlow: "#C084FC",
    obstacles: {
      wall: { fill: "#1E1035", stroke: "#A855F7", core: "#E879F9" },
      pillar: { fill: "#2E1065", stroke: "#EC4899", core: "#F472B6" },
      crate: { fill: "#4C1D95", stroke: "#F59E0B", core: "#FDE047" },
      rock: { fill: "#1B122B", stroke: "#8B5CF6", core: "#C084FC" },
      ruin: { fill: "#3B0764", stroke: "#F43F5E", core: "#FB7185" },
    },
  },
};

export const MapPreview: React.FC<MapPreviewProps> = ({ map, className = "" }) => {
  const biome = BIOMES[map.id] ?? BIOMES.open_arena;
  const cx = map.width / 2;
  const cy = map.height / 2;

  return (
    <div
      className="relative group overflow-hidden rounded-lg border bg-[#04070D]"
      style={{
        borderColor: `${biome.borderGlow}45`,
        boxShadow: `0 0 28px ${biome.borderGlow}20`,
      }}
    >
      <svg
        viewBox={`0 0 ${map.width} ${map.height}`}
        className={`w-full h-auto ${className}`}
        preserveAspectRatio="xMidYMid meet"
      >
        <defs>
          <pattern id={`grid-${map.id}`} width="1" height="1" patternUnits="userSpaceOnUse">
            <path d="M 1 0 L 0 0 0 1" fill="none" stroke={biome.gridColor} strokeWidth="0.06" />
            <circle cx="0" cy="0" r="0.065" fill={biome.dotColor} opacity="0.4" />
          </pattern>

          <radialGradient id={`glow-${map.id}`} cx="50%" cy="50%" r="65%">
            <stop offset="0%" stopColor={biome.spotInner} stopOpacity="0.65" />
            <stop offset="100%" stopColor={biome.spotOuter} stopOpacity="0.95" />
          </radialGradient>

          <pattern
            id={`diag-${map.id}`}
            width="0.8"
            height="0.8"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line x1="0" y1="0" x2="0" y2="0.8" stroke={biome.primaryAccent} strokeWidth="0.08" opacity="0.12" />
          </pattern>
        </defs>

        {/* Base Biome Floor */}
        <rect width={map.width} height={map.height} fill={biome.bgBase} />
        <rect width={map.width} height={map.height} fill={`url(#glow-${map.id})`} />
        <rect width={map.width} height={map.height} fill={`url(#grid-${map.id})`} />

        {/* Terrain Patches with Unique Diagonal Hatching */}
        {map.terrain.patches.map((p, i) => (
          <g key={i}>
            <rect x={p.x} y={p.y} width={p.w} height={p.h} fill={biome.patchFill} opacity={0.78} />
            <rect x={p.x} y={p.y} width={p.w} height={p.h} fill={`url(#diag-${map.id})`} />
            <rect
              x={p.x}
              y={p.y}
              width={p.w}
              height={p.h}
              fill="none"
              stroke={biome.patchStroke}
              strokeWidth="0.08"
              opacity={0.6}
            />
          </g>
        ))}

        {/* Biome-Unique Center Architecture */}
        {map.id === "ruins" && (
          <g opacity="0.55">
            {/* Molten Lava Fissure Veins */}
            <path
              d={`M 2 ${cy} Q ${cx * 0.5} ${cy - 4} ${cx} ${cy} T ${map.width - 2} ${cy}`}
              fill="none"
              stroke="#EF4444"
              strokeWidth="0.22"
              opacity="0.55"
            />
            <path
              d={`M ${cx} 2 Q ${cx + 4} ${cy * 0.5} ${cx} ${cy} T ${cx} ${map.height - 2}`}
              fill="none"
              stroke="#F59E0B"
              strokeWidth="0.16"
              opacity="0.5"
            />
            <polygon
              points={`${cx},${cy - 4.2} ${cx + 4.2},${cy} ${cx},${cy + 4.2} ${cx - 4.2},${cy}`}
              fill="none"
              stroke="#FACC15"
              strokeWidth="0.14"
            />
            <circle cx={cx} cy={cy} r="2.2" fill="none" stroke="#F97316" strokeWidth="0.12" strokeDasharray="0.4 0.25" />
          </g>
        )}

        {map.id === "tactical_arena" && (
          <g opacity="0.5">
            {/* Bio-Hexagon Containment Grid */}
            <polygon
              points={`${cx},${cy - 4.5} ${cx + 3.9},${cy - 2.2} ${cx + 3.9},${cy + 2.2} ${cx},${cy + 4.5} ${cx - 3.9},${cy + 2.2} ${cx - 3.9},${cy - 2.2}`}
              fill="none"
              stroke="#10B981"
              strokeWidth="0.16"
            />
            <polygon
              points={`${cx},${cy - 2.5} ${cx + 2.2},${cy - 1.2} ${cx + 2.2},${cy + 1.2} ${cx},${cy + 2.5} ${cx - 2.2},${cy + 1.2} ${cx - 2.2},${cy - 1.2}`}
              fill="#064E3B"
              opacity="0.45"
              stroke="#34D399"
              strokeWidth="0.12"
            />
            <line x1="2" y1={cy} x2={map.width - 2} y2={cy} stroke="#10B981" strokeWidth="0.08" strokeDasharray="0.5 0.4" />
          </g>
        )}

        {map.id === "complex_battlefield" && (
          <g opacity="0.6">
            {/* Cosmic Kailash Void Star Vortex */}
            <circle cx={cx} cy={cy} r="5.5" fill="none" stroke="#A855F7" strokeWidth="0.12" strokeDasharray="0.6 0.3" />
            <circle cx={cx} cy={cy} r="3.4" fill="none" stroke="#EC4899" strokeWidth="0.15" />
            <circle cx={cx} cy={cy} r="1.4" fill="#A855F7" opacity="0.25" stroke="#F472B6" strokeWidth="0.14" />
            <line x1="0" y1="0" x2={map.width} y2={map.height} stroke="#9333EA" strokeWidth="0.06" opacity="0.45" />
            <line x1={map.width} y1="0" x2="0" y2={map.height} stroke="#9333EA" strokeWidth="0.06" opacity="0.45" />
          </g>
        )}

        {map.id === "open_arena" && (
          <g opacity="0.5">
            {/* Orbital Helipad & Flight Runways */}
            <line x1="4" y1={cy} x2={map.width - 4} y2={cy} stroke="#00F0FF" strokeWidth="0.1" strokeDasharray="0.4 0.3" />
            <circle cx={cx} cy={cy} r="3.8" fill="none" stroke="#00F0FF" strokeWidth="0.12" strokeDasharray="0.4 0.25" />
            <circle cx={cx} cy={cy} r="2.2" fill="none" stroke="#38BDF8" strokeWidth="0.1" />
            <circle cx={cx} cy={cy} r="0.8" fill="#00F0FF" opacity="0.35" />
          </g>
        )}

        {/* Obstacles with Biome Palette */}
        {map.obstacles.map((obs) => {
          const style = biome.obstacles[obs.type] ?? biome.obstacles.wall;
          return (
            <g key={obs.id}>
              <rect
                x={obs.x + 0.14}
                y={obs.y + 0.18}
                width={obs.width - 0.12}
                height={obs.height - 0.12}
                rx={0.16}
                fill="#000000"
                opacity={0.72}
              />
              <rect
                x={obs.x + 0.06}
                y={obs.y + 0.06}
                width={obs.width - 0.12}
                height={obs.height - 0.12}
                rx={0.14}
                fill={style.fill}
                stroke={style.stroke}
                strokeWidth={0.09}
              />
              <line
                x1={obs.x + 0.14}
                y1={obs.y + 0.14}
                x2={obs.x + obs.width - 0.14}
                y2={obs.y + 0.14}
                stroke="#FFFFFF"
                strokeWidth={0.05}
                opacity={0.38}
              />
              {(obs.type === "pillar" || obs.type === "wall") && (
                <circle
                  cx={obs.x + obs.width / 2}
                  cy={obs.y + obs.height / 2}
                  r="0.2"
                  fill={style.core}
                  opacity={0.9}
                />
              )}
            </g>
          );
        })}

        {/* Blue & Red Spawn Gates */}
        {map.spawns.blue.map(([sx, sy], i) => (
          <g key={`b-${i}`}>
            <circle cx={sx + 0.5} cy={sy + 0.5} r={0.5} fill="none" stroke="#00F0FF" strokeWidth="0.08" opacity={0.55} />
            <circle cx={sx + 0.5} cy={sy + 0.5} r={0.26} fill="#00F0FF" />
          </g>
        ))}
        {map.spawns.red.map(([sx, sy], i) => (
          <g key={`r-${i}`}>
            <circle cx={sx + 0.5} cy={sy + 0.5} r={0.5} fill="none" stroke="#FF4500" strokeWidth="0.08" opacity={0.55} />
            <circle cx={sx + 0.5} cy={sy + 0.5} r={0.26} fill="#FF4500" />
          </g>
        ))}

        <rect
          x="0.05"
          y="0.05"
          width={map.width - 0.1}
          height={map.height - 0.1}
          fill="none"
          stroke={biome.borderGlow}
          strokeWidth="0.12"
          opacity={0.65}
        />
      </svg>

      {/* Biome Tag Overlay */}
      <div className="absolute top-2 left-2 px-2 py-0.5 rounded bg-black/75 backdrop-blur-xs border border-white/10 text-[9px] font-mono-tech tracking-widest pointer-events-none"
        style={{ color: biome.primaryAccent }}
      >
        {biome.subtitle}
      </div>

      <div className="absolute bottom-2 left-2 right-2 flex items-center justify-between text-[10px] font-mono-tech bg-black/80 backdrop-blur-xs px-2.5 py-1 rounded border border-white/10 pointer-events-none">
        <span className="font-bold tracking-wider" style={{ color: biome.primaryAccent }}>
          {map.name.toUpperCase()}
        </span>
        <span className="text-slate-300">
          {map.width}x{map.height} // {map.difficulty.toUpperCase()}
        </span>
      </div>
    </div>
  );
};
