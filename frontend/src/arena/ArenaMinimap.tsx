import React, { useEffect, useRef } from "react";
import { MapDefinition, MatchState } from "../types/game";

interface ArenaMinimapProps {
  mapDef: MapDefinition | null;
  matchState: MatchState | null;
  onFocusTile: (tx: number, ty: number) => void;
}

export const ArenaMinimap: React.FC<ArenaMinimapProps> = ({
  mapDef,
  matchState,
  onFocusTile,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const size = 124;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !mapDef) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const scaleX = size / mapDef.width;
    const scaleY = size / mapDef.height;

    // Background
    ctx.fillStyle = "#090D12";
    ctx.fillRect(0, 0, size, size);

    // Obstacles
    for (const obs of mapDef.obstacles) {
      ctx.fillStyle = obs.blocks_vision ? "#475569" : "#92400E";
      ctx.fillRect(
        obs.x * scaleX,
        obs.y * scaleY,
        Math.max(2, obs.width * scaleX),
        Math.max(2, obs.height * scaleY)
      );
    }

    // Active zones
    if (matchState) {
      for (const zone of matchState.active_zones) {
        if (zone.remaining_ticks <= 0) continue;
        ctx.fillStyle =
          zone.kind === "fire" ? "rgba(249, 115, 22, 0.45)" : "rgba(6, 182, 212, 0.45)";
        for (const [tx, ty] of zone.tiles) {
          ctx.fillRect(tx * scaleX, ty * scaleY, Math.max(2, scaleX), Math.max(2, scaleY));
        }
      }

      // Earth walls (Bhaumastra)
      for (const wall of matchState.earth_walls ?? []) {
        if (wall.remaining_ticks <= 0) continue;
        ctx.fillStyle = "#B45309";
        for (const [tx, ty] of wall.tiles) {
          ctx.fillRect(tx * scaleX, ty * scaleY, Math.max(2, scaleX), Math.max(2, scaleY));
        }
      }

      // Pending Brahmastra explosions
      for (const exp of matchState.pending_explosions ?? []) {
        if (exp.countdown <= 0) continue;
        ctx.fillStyle = "rgba(239, 68, 68, 0.5)";
        for (const [tx, ty] of exp.tiles) {
          ctx.fillRect(tx * scaleX, ty * scaleY, Math.max(2, scaleX), Math.max(2, scaleY));
        }
      }

      // Visibility-filtered bots: Blue bots always shown; Red bots ONLY if in visible_enemy_ids
      const visibleSet = new Set(matchState.visible_enemy_ids ?? []);
      for (const bot of matchState.bots) {
        if (!bot.alive) continue;
        if (bot.team === "red" && !visibleSet.has(bot.id)) {
          continue;
        }
        ctx.fillStyle = bot.team === "blue" ? "#22D3EE" : "#FB923C";
        ctx.beginPath();
        ctx.arc(
          (bot.x + 0.5) * scaleX,
          (bot.y + 0.5) * scaleY,
          3.2,
          0,
          Math.PI * 2
        );
        ctx.fill();
      }
    }

    // Border
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 1;
    ctx.strokeRect(0.5, 0.5, size - 1, size - 1);
  }, [mapDef, matchState]);

  if (!mapDef) return null;

  const handleClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const rx = (e.clientX - rect.left) / rect.width;
    const ry = (e.clientY - rect.top) / rect.height;
    const tx = Math.max(0, Math.min(mapDef.width - 1, Math.floor(rx * mapDef.width)));
    const ty = Math.max(0, Math.min(mapDef.height - 1, Math.floor(ry * mapDef.height)));
    onFocusTile(tx, ty);
  };

  return (
    <div className="bg-[#0B0F14]/90 border border-slate-700 rounded-xs p-1 shadow-lg">
      <div className="flex items-center justify-between text-[9px] font-mono text-slate-400 px-0.5 mb-0.5">
        <span>MINIMAP</span>
        <span>
          {mapDef.width}x{mapDef.height}
        </span>
      </div>
      <canvas
        ref={canvasRef}
        width={size}
        height={size}
        onClick={handleClick}
        title="Click to pan camera"
        className="cursor-crosshair block"
      />
    </div>
  );
};

