import React, { useEffect, useRef, useState } from "react";
import Phaser from "phaser";
import { ZoomIn, ZoomOut, Maximize2, Crosshair } from "lucide-react";
import { MapDefinition, MatchState } from "../types/game";
import { BattleArenaScene } from "./BattleArenaScene";
import { ArenaMinimap } from "./ArenaMinimap";

interface PhaserArenaProps {
  mapDef: MapDefinition | null;
  matchState: MatchState | null;
  showVision: boolean;
  focusBotRequest?: { botId: string; seq: number } | null;
}

interface Announcement {
  id: number;
  title: string;
  subtitle: string;
  tone: "fire" | "water" | "elim";
}

export const PhaserArena: React.FC<PhaserArenaProps> = ({
  mapDef,
  matchState,
  showVision,
  focusBotRequest,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const gameRef = useRef<Phaser.Game | null>(null);
  const sceneRef = useRef<BattleArenaScene | null>(null);
  const lastAnnouncedTickRef = useRef<number>(-1);

  const [autoFollow, setAutoFollow] = useState(true);
  const [announcement, setAnnouncement] = useState<Announcement | null>(null);
  const [dismissedMatchId, setDismissedMatchId] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || gameRef.current) return;

    const scene = new BattleArenaScene();
    sceneRef.current = scene;

    const game = new Phaser.Game({
      type: Phaser.AUTO,
      parent: containerRef.current,
      width: containerRef.current.clientWidth || 640,
      height: containerRef.current.clientHeight || 420,
      backgroundColor: "#090D12",
      scene: [scene],
      scale: {
        mode: Phaser.Scale.RESIZE,
        autoCenter: Phaser.Scale.CENTER_BOTH,
      },
    });
    gameRef.current = game;

    return () => {
      game.destroy(true);
      gameRef.current = null;
      sceneRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (sceneRef.current && mapDef) {
      sceneRef.current.setMap(mapDef);
    }
  }, [mapDef]);

  useEffect(() => {
    if (!matchState) return;
    if (sceneRef.current) {
      sceneRef.current.syncMatchState(matchState);
    }

    // Trigger hierarchical announcements once per tick
    if (matchState.tick !== lastAnnouncedTickRef.current) {
      lastAnnouncedTickRef.current = matchState.tick;
      const tickEvents = matchState.events.filter((e) => e.tick === matchState.tick);

      const astraEvt = tickEvents.find(
        (e) => e.type === "astra" && e.to_pos
      );
      const explosionEvt = tickEvents.find((e) => e.type === "explosion");
      const elimEvents = tickEvents.filter((e) => e.type === "elimination");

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
        const title =
          name === "AGNEYASTRA"
            ? "AGNEYASTRA UNLEASHED"
            : name === "VARUNASTRA"
            ? "VARUNASTRA RELEASED"
            : `${name} ACTIVATED`;
        setAnnouncement({
          id: Date.now(),
          title,
          subtitle: astraEvt.message,
          tone: isFire ? "fire" : "water",
        });
      } else if (elimEvents.length >= 2) {
        setAnnouncement({
          id: Date.now(),
          title: "DOUBLE ELIMINATION",
          subtitle: elimEvents.map((e) => e.target_id).join(" & ") + " eliminated!",
          tone: "elim",
        });
      } else if (elimEvents.length === 1) {
        setAnnouncement({
          id: Date.now(),
          title: "BOT ELIMINATED",
          subtitle: elimEvents[0].message,
          tone: "elim",
        });
      }
    }
  }, [matchState]);

  useEffect(() => {
    if (!announcement) return;
    const t = setTimeout(() => setAnnouncement(null), 2200);
    return () => clearTimeout(t);
  }, [announcement]);

  useEffect(() => {
    if (sceneRef.current) {
      sceneRef.current.setShowVision(showVision);
    }
  }, [showVision]);

  useEffect(() => {
    if (sceneRef.current) {
      sceneRef.current.setAutoFollow(autoFollow);
    }
  }, [autoFollow]);

  useEffect(() => {
    if (sceneRef.current && focusBotRequest) {
      sceneRef.current.focusOnBot(focusBotRequest.botId);
    }
  }, [focusBotRequest]);

  const results = matchState?.results;
  const showResultBanner =
    results && matchState && dismissedMatchId !== matchState.match_id;

  return (
    <div className="relative w-full h-full min-h-[320px] bg-[#090D12] border border-slate-800 rounded-sm overflow-hidden">
      <div ref={containerRef} className="w-full h-full" />

      {!matchState && mapDef && (
        <div className="pointer-events-none absolute top-2 left-2 px-2 py-1 bg-slate-900/85 border border-slate-700 text-[11px] font-mono text-slate-300">
          READY // {mapDef.name.toUpperCase()} ({mapDef.width}x{mapDef.height})
        </div>
      )}

      {/* Active Zones Counter */}
      {matchState && matchState.active_zones.some((z) => z.remaining_ticks > 0) && (
        <div className="pointer-events-none absolute top-2 left-2 px-2 py-1 bg-orange-950/85 border border-orange-500/50 text-[10px] font-mono text-orange-200 rounded-xs">
          ACTIVE ZONES:{" "}
          {matchState.active_zones.filter((z) => z.remaining_ticks > 0).length}
        </div>
      )}

      {/* Camera Controls */}
      <div className="absolute top-2 right-2 flex items-center gap-1 bg-[#0B0F14]/90 border border-slate-700 rounded-xs p-1">
        <button
          onClick={() => sceneRef.current?.zoomIn()}
          title="Zoom In"
          className="p-1 text-slate-300 hover:text-cyan-300 hover:bg-slate-800 rounded-xs"
        >
          <ZoomIn className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => sceneRef.current?.zoomOut()}
          title="Zoom Out"
          className="p-1 text-slate-300 hover:text-cyan-300 hover:bg-slate-800 rounded-xs"
        >
          <ZoomOut className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => sceneRef.current?.resetCamera()}
          title="Fit Map to View"
          className="p-1 text-slate-300 hover:text-cyan-300 hover:bg-slate-800 rounded-xs"
        >
          <Maximize2 className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setAutoFollow((v) => !v)}
          title="Auto-Follow Major Combat Events"
          className={`flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-mono rounded-xs ${
            autoFollow
              ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
              : "text-slate-400 hover:text-slate-200"
          }`}
        >
          <Crosshair className="w-3 h-3" />
          AUTO
        </button>
      </div>

      {/* Hierarchical Battle Announcement */}
      {announcement && (
        <div
          className={`pointer-events-none absolute top-12 left-1/2 -translate-x-1/2 px-4 py-2 border rounded-xs text-center shadow-xl ${
            announcement.tone === "fire"
              ? "bg-orange-950/90 border-orange-400 text-orange-100"
              : announcement.tone === "water"
              ? "bg-cyan-950/90 border-cyan-400 text-cyan-100"
              : "bg-red-950/90 border-red-500 text-red-100"
          }`}
        >
          <div className="text-xs font-bold font-mono tracking-widest">
            {announcement.title}
          </div>
          <div className="text-[10px] font-mono opacity-85 mt-0.5">
            {announcement.subtitle}
          </div>
        </div>
      )}

      {/* Victory / Defeat End-of-Match Overlay */}
      {showResultBanner && (
        <div className="absolute bottom-3 left-3 max-w-xs bg-[#0B0F14]/95 border border-slate-600 rounded-xs p-2.5 shadow-xl font-mono">
          <div className="flex items-center justify-between gap-3">
            <span
              className={`text-xs font-bold tracking-wider ${
                results.winner === "blue"
                  ? "text-cyan-300"
                  : results.winner === "red"
                  ? "text-orange-400"
                  : "text-slate-200"
              }`}
            >
              {results.winner === "blue"
                ? "VICTORY // BLUE TEAM"
                : results.winner === "red"
                ? "DEFEAT // RED TEAM WINS"
                : "MATCH DRAW"}
            </span>
            <button
              onClick={() => setDismissedMatchId(matchState.match_id)}
              className="text-[10px] text-slate-400 hover:text-slate-200 px-1"
            >
              ✕
            </button>
          </div>
          <div className="text-[10px] text-slate-300 mt-1">{results.reason}</div>
          <div className="text-[10px] text-slate-400 mt-0.5">
            Ticks: {results.duration_ticks} | Blue HP: {results.blue_remaining_hp} | Red HP:{" "}
            {results.red_remaining_hp}
          </div>
        </div>
      )}

      {/* Visibility-Aware Minimap */}
      <div className="absolute bottom-2 right-2">
        <ArenaMinimap
          mapDef={mapDef}
          matchState={matchState}
          onFocusTile={(tx, ty) => sceneRef.current?.focusOnTile(tx, ty)}
        />
      </div>
    </div>
  );
};
