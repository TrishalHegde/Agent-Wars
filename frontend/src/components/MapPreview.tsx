import React from "react";
import { MapDefinition } from "../types/game";

interface MapPreviewProps {
  map: MapDefinition;
  className?: string;
}

const OBSTACLE_COLORS: Record<string, string> = {
  wall: "#475569",
  pillar: "#64748B",
  crate: "#B45309",
  rock: "#52525B",
  ruin: "#78716C",
};

export const MapPreview: React.FC<MapPreviewProps> = ({ map, className = "" }) => {
  return (
    <svg
      viewBox={`0 0 ${map.width} ${map.height}`}
      className={`w-full h-auto bg-[#0F172A] border border-slate-700/80 rounded-sm ${className}`}
      preserveAspectRatio="xMidYMid meet"
    >
      {/* Grid */}
      <defs>
        <pattern id={`grid-${map.id}`} width="1" height="1" patternUnits="userSpaceOnUse">
          <path d="M 1 0 L 0 0 0 1" fill="none" stroke="#1E293B" strokeWidth="0.06" />
        </pattern>
      </defs>
      <rect width={map.width} height={map.height} fill={`url(#grid-${map.id})`} />

      {/* Terrain patches */}
      {map.terrain.patches.map((p, i) => (
        <rect
          key={i}
          x={p.x}
          y={p.y}
          width={p.w}
          height={p.h}
          fill="#1E293B"
          opacity={0.45}
        />
      ))}

      {/* Obstacles */}
      {map.obstacles.map((obs) => (
        <rect
          key={obs.id}
          x={obs.x + 0.08}
          y={obs.y + 0.08}
          width={obs.width - 0.16}
          height={obs.height - 0.16}
          rx={0.12}
          fill={OBSTACLE_COLORS[obs.type] ?? "#475569"}
          stroke="#0B0F14"
          strokeWidth={0.08}
        />
      ))}

      {/* Blue Spawns */}
      {map.spawns.blue.map(([sx, sy], i) => (
        <circle key={`b-${i}`} cx={sx + 0.5} cy={sy + 0.5} r={0.35} fill="#06B6D4" />
      ))}

      {/* Red Spawns */}
      {map.spawns.red.map(([sx, sy], i) => (
        <circle key={`r-${i}`} cx={sx + 0.5} cy={sy + 0.5} r={0.35} fill="#F97316" />
      ))}
    </svg>
  );
};

