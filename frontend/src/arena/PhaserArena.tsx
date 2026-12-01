import React, { useCallback, useEffect, useRef, useState } from "react";
import Phaser from "phaser";
import { ZoomIn, ZoomOut, Maximize2, Crosshair, Scan, X, Volume2, VolumeX } from "lucide-react";
import { MapDefinition, MatchState } from "../types/game";
import { BattleArenaScene } from "./BattleArenaScene";
import { ArenaMinimap } from "./ArenaMinimap";
import { playAttackSfx, playAstraSfx, playKillSfx, playVictorySfx, isSfxMuted, setSfxMuted } from "../audio/soundEffects";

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
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const gameRef = useRef<Phaser.Game | null>(null);
  const sceneRef = useRef<BattleArenaScene | null>(null);
  const lastAnnouncedTickRef = useRef<number>(-1);

  const [autoFollow, setAutoFollow] = useState(true);
  const [sfxMuted, setSfxMutedState] = useState(() => isSfxMuted());
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [announcement, setAnnouncement] = useState<Announcement | null>(null);
  const [dismissedMatchId, setDismissedMatchId] = useState<string | null>(null);

  const enterFullscreen = useCallback(() => {
    setIsFullscreen(true);
    wrapperRef.current?.requestFullscreen?.().catch(() => {});
    requestAnimationFrame(() => {
      if (containerRef.current && gameRef.current) {
        gameRef.current.scale.resize(
          containerRef.current.clientWidth,
          containerRef.current.clientHeight
        );
      }
      sceneRef.current?.fitToViewport();
    });
  }, []);

  const exitFullscreen = useCallback(() => {
    setIsFullscreen(false);
    if (document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    }
    requestAnimationFrame(() => {
      if (containerRef.current && gameRef.current) {
        gameRef.current.scale.resize(
          containerRef.current.clientWidth,
          containerRef.current.clientHeight
        );
      }
      sceneRef.current?.fitToViewport();
    });
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        if (width > 0 && height > 0 && gameRef.current) {
          gameRef.current.scale.resize(Math.floor(width), Math.floor(height));
          sceneRef.current?.fitToViewport();
        }
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const onFsChange = () => {
      if (!document.fullscreenElement) {
        setIsFullscreen(false);
        setTimeout(() => sceneRef.current?.resetCamera(), 120);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setIsFullscreen(false);
        setTimeout(() => sceneRef.current?.resetCamera(), 120);
      }
    };
    document.addEventListener("fullscreenchange", onFsChange);
    window.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("fullscreenchange", onFsChange);
      window.removeEventListener("keydown", onEsc);
    };
  }, []);

  useEffect(() => {
    if (!containerRef.current || gameRef.current) return;

    const scene = new BattleArenaScene();
    sceneRef.current = scene;

    const game = new Phaser.Game({
      type: Phaser.CANVAS,
      parent: containerRef.current,
      width: containerRef.current.clientWidth || 640,
      height: containerRef.current.clientHeight || 420,
      backgroundColor: "#04070D",
      fps: { target: 60, forceSetTimeOut: false },
      render: { antialias: true, roundPixels: true },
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
      const attackEvents = tickEvents.filter((e) => e.type === "attack");

      if (explosionEvt || astraEvt) playAstraSfx();
      else if (elimEvents.length > 0) playKillSfx();
      else if (attackEvents.length > 0) playAttackSfx();

      if (matchState.status === "completed") {
        playVictorySfx();
      }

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
    <div
      ref={wrapperRef}
      className={
        isFullscreen
          ? "fixed inset-0 z-50 w-screen h-screen bg-[#04070D] overflow-hidden"
          : "relative w-full h-full min-h-[340px] bg-[#04070D] overflow-hidden"
      }
    >
      <div ref={containerRef} className="w-full h-full" />

      {/* Subtle Corner Tactical Brackets */}
      <div className="pointer-events-none absolute top-2 left-2 w-4 h-4 border-t-2 border-l-2 border-cyan-500/40" />
      <div className="pointer-events-none absolute bottom-2 left-2 w-4 h-4 border-b-2 border-l-2 border-cyan-500/40" />

      {/* Top-Left Status Badge (also shows Tick & Map in Fullscreen) */}
      <div className="pointer-events-none absolute top-3 left-3 flex items-center gap-2">
        {mapDef && (
          <div className="px-3 py-1.5 bg-[#060A13]/85 backdrop-blur-md border border-cyan-500/30 rounded text-[11px] font-mono-tech text-cyan-200 flex items-center gap-2 shadow-lg">
            <span
              className={`w-2 h-2 rounded-full ${
                matchState?.status === "running"
                  ? "bg-emerald-400 animate-ping"
                  : "bg-cyan-400 animate-pulse"
              }`}
            />
            <span>
              {mapDef.name.toUpperCase()} ({mapDef.width}x{mapDef.height})
            </span>
            {isFullscreen && matchState && (
              <span className="pl-2 border-l border-white/15 text-amber-300 font-bold">
                TICK {matchState.tick} / {matchState.max_ticks}
              </span>
            )}
          </div>
        )}

        {matchState && matchState.active_zones.some((z) => z.remaining_ticks > 0) && (
          <div className="px-3 py-1.5 bg-orange-950/85 backdrop-blur-md border border-orange-500/50 text-[10px] font-mono-tech text-orange-200 rounded shadow-lg">
            ACTIVE ZONES: {matchState.active_zones.filter((z) => z.remaining_ticks > 0).length}
          </div>
        )}
      </div>

      {/* Floating Glass Camera Controls + SFX + Fullscreen / Exit Cross */}
      <div className="absolute top-3 right-3 flex items-center gap-1.5 bg-[#060A13]/90 backdrop-blur-md border border-cyan-500/30 rounded-md p-1 shadow-xl">
        <button
          onClick={() => {
            const next = !isSfxMuted();
            setSfxMuted(next);
            setSfxMutedState(next);
          }}
          title={sfxMuted ? "Unmute Combat SFX" : "Mute Combat SFX"}
          className={`p-1.5 rounded transition-colors cursor-pointer ${
            sfxMuted ? "text-slate-500 hover:text-slate-300" : "text-cyan-300 hover:bg-cyan-500/20"
          }`}
        >
          {sfxMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
        </button>
        <button
          onClick={() => sceneRef.current?.zoomIn()}
          title="Zoom In"
          className="p-1.5 text-slate-300 hover:text-cyan-300 hover:bg-cyan-500/10 rounded transition"
        >
          <ZoomIn className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => sceneRef.current?.zoomOut()}
          title="Zoom Out"
          className="p-1.5 text-slate-300 hover:text-cyan-300 hover:bg-cyan-500/10 rounded transition"
        >
          <ZoomOut className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => sceneRef.current?.resetCamera()}
          title="Reset / Fit Map to View"
          className="p-1.5 text-slate-300 hover:text-cyan-300 hover:bg-cyan-500/10 rounded transition"
        >
          <Scan className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setAutoFollow((v) => !v)}
          title="Auto-Follow Major Combat Events"
          className={`flex items-center gap-1 px-2 py-1 text-[10px] font-display font-bold tracking-wider rounded transition ${
            autoFollow
              ? "bg-cyan-500/20 text-cyan-300 border border-cyan-400/40"
              : "text-slate-400 hover:text-slate-200"
          }`}
        >
          <Crosshair className="w-3 h-3" />
          AUTO
        </button>

        {isFullscreen ? (
          <button
            onClick={exitFullscreen}
            title="Exit Fullscreen (Esc)"
            className="flex items-center gap-1 px-2.5 py-1 text-[10px] font-display font-bold tracking-wider rounded bg-red-500/25 hover:bg-red-500/40 text-red-200 border border-red-400/60 transition"
          >
            <X className="w-3.5 h-3.5" />
            EXIT
          </button>
        ) : (
          <button
            onClick={enterFullscreen}
            title="Fullscreen Battleground"
            className="flex items-center gap-1 px-2 py-1 text-[10px] font-display font-bold tracking-wider rounded bg-cyan-500/15 hover:bg-cyan-500/30 text-cyan-200 border border-cyan-400/40 transition"
          >
            <Maximize2 className="w-3.5 h-3.5" />
            FULL
          </button>
        )}
      </div>

      {/* Hierarchical Battle Announcement */}
      {announcement && (
        <div
          className={`pointer-events-none absolute top-14 left-1/2 -translate-x-1/2 px-5 py-2.5 clip-cyber-sm backdrop-blur-md border text-center shadow-[0_0_30px_rgba(0,0,0,0.8)] ${
            announcement.tone === "fire"
              ? "bg-orange-950/90 border-orange-400 text-orange-100"
              : announcement.tone === "water"
              ? "bg-cyan-950/90 border-cyan-400 text-cyan-100"
              : "bg-red-950/90 border-red-500 text-red-100"
          }`}
        >
          <div className="text-xs font-display font-extrabold tracking-widest">
            {announcement.title}
          </div>
          <div className="text-[10px] font-mono-tech opacity-90 mt-0.5">
            {announcement.subtitle}
          </div>
        </div>
      )}

      {/* Victory / Defeat End-of-Match Overlay */}
      {showResultBanner && (
        <div className="absolute bottom-3 left-3 w-72 bg-[#060A13]/95 backdrop-blur-md border border-cyan-500/40 clip-cyber-sm p-3.5 shadow-[0_0_35px_rgba(0,0,0,0.85)]">
          <div className="flex items-center justify-between gap-3 border-b border-white/10 pb-2">
            <span
              className={`font-display text-xs font-extrabold tracking-wider ${
                results.winner === "blue"
                  ? "text-cyan-300"
                  : results.winner === "red"
                  ? "text-orange-400"
                  : "text-slate-200"
              }`}
            >
              {results.winner === "blue"
                ? "VICTORY // BLUE SQUAD"
                : results.winner === "red"
                ? "DEFEAT // RED SQUAD WINS"
                : "MATCH DRAW"}
            </span>
            <button
              onClick={() => setDismissedMatchId(matchState.match_id)}
              className="text-xs text-slate-400 hover:text-slate-100 px-1"
            >
              ✕
            </button>
          </div>
          <div className="font-mono-tech text-[11px] text-slate-200 mt-2">{results.reason}</div>
          <div className="grid grid-cols-3 gap-1.5 mt-2.5 pt-2 border-t border-white/5 text-center font-mono-tech text-[10px]">
            <div className="bg-slate-900/90 py-1 rounded">
              <div className="text-slate-500 text-[9px]">TICKS</div>
              <div className="text-slate-200 font-bold">{results.duration_ticks}</div>
            </div>
            <div className="bg-cyan-950/40 py-1 rounded border border-cyan-500/20">
              <div className="text-cyan-400 text-[9px]">BLUE HP</div>
              <div className="text-cyan-200 font-bold">{results.blue_remaining_hp}</div>
            </div>
            <div className="bg-orange-950/40 py-1 rounded border border-orange-500/20">
              <div className="text-orange-400 text-[9px]">RED HP</div>
              <div className="text-orange-200 font-bold">{results.red_remaining_hp}</div>
            </div>
          </div>
        </div>
      )}

      {/* Visibility-Aware Tactical Radar Minimap */}
      <div className="absolute bottom-3 right-3">
        <ArenaMinimap
          mapDef={mapDef}
          matchState={matchState}
          onFocusTile={(tx, ty) => sceneRef.current?.focusOnTile(tx, ty)}
        />
      </div>
    </div>
  );
};
