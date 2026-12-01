import React, { useEffect, useRef, useState } from "react";
import { Radio, RefreshCw, Shield, X } from "lucide-react";
import { api } from "../services/api";
import { MapDefinition, MatchState } from "../types/game";
import { TeamHud } from "../studio/TeamHud";
import { PhaserArena } from "../arena/PhaserArena";
import { BottomPanel } from "../studio/BottomPanel";

interface SpectatorArenaModalProps {
  matchId: string | null;
  maps: MapDefinition[];
  onClose: () => void;
}

export const SpectatorArenaModal: React.FC<SpectatorArenaModalProps> = ({
  matchId,
  maps,
  onClose,
}) => {
  const [matchState, setMatchState] = useState<MatchState | null>(null);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [focusBot, setFocusBot] = useState<{ botId: string; seq: number } | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const connect = (id: string) => {
    wsRef.current?.close();
    setError(null);
    api
      .getMatch(id)
      .then((s) => setMatchState(s))
      .catch((err) => setError(err?.message || "Failed to load match state."));

    const ws = api.connectMatchWs(
      id,
      (nextState) => {
        setConnected(true);
        setMatchState(nextState);
      },
      () => setConnected(false)
    );
    ws.onopen = () => setConnected(true);
    wsRef.current = ws;
  };

  useEffect(() => {
    if (!matchId) return;
    connect(matchId);
    return () => {
      wsRef.current?.close();
    };
  }, [matchId]);

  if (!matchId) return null;

  const mapDef = maps.find((m) => m.id === matchState?.map_id) ?? maps[0] ?? null;

  return (
    <div className="fixed inset-0 z-50 bg-black/90 backdrop-blur-md flex flex-col">
      {/* Top Broadcast Header */}
      <div className="px-4 py-2.5 bg-[#060A13] border-b border-cyan-500/30 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 px-2.5 py-1 rounded bg-red-500/15 border border-red-500/40 text-red-300 text-xs font-display font-bold">
            <Radio className={`w-3.5 h-3.5 ${connected ? "animate-ping" : ""}`} />
            SPECTATOR BROADCAST
          </div>
          <span className="font-mono-tech text-xs text-slate-300">
            MATCH: <span className="text-cyan-300 font-bold">{matchId}</span>
          </span>
          <span
            className={`text-[10px] font-mono-tech px-2 py-0.5 rounded border ${
              connected
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                : "bg-amber-500/10 border-amber-500/30 text-amber-300"
            }`}
          >
            {connected ? "STREAM LIVE" : "SNAPSHOT / RECONNECTING"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => connect(matchId)}
            className="flex items-center gap-1.5 px-3 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-700 rounded text-xs font-mono-tech text-slate-200"
          >
            <RefreshCw className="w-3.5 h-3.5 text-cyan-400" />
            RESYNC
          </button>
          <button
            onClick={onClose}
            className="flex items-center gap-1 px-3 py-1 bg-red-500/20 hover:bg-red-500/35 border border-red-500/40 rounded text-xs font-display font-bold text-red-200"
          >
            <X className="w-4 h-4" />
            CLOSE
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-2 bg-red-950/60 border-b border-red-500/40 text-xs font-mono-tech text-red-200 flex items-center gap-2">
          <Shield className="w-4 h-4" /> {error}
        </div>
      )}

      <div className="shrink-0">
        <TeamHud
          mapDef={mapDef}
          matchState={matchState}
          onFocusBot={(botId) => setFocusBot((prev) => ({ botId, seq: (prev?.seq ?? 0) + 1 }))}
        />
      </div>

      <div className="flex-1 min-h-0">
        <PhaserArena
          mapDef={mapDef}
          matchState={matchState}
          showVision={false}
          focusBotRequest={focusBot}
        />
      </div>

      <div className="h-44 shrink-0">
        <BottomPanel
          matchState={matchState}
          systemLogs={[`Connected to Spectator Feed for ${matchId}`]}
          onRunAgain={() => connect(matchId)}
        />
      </div>
    </div>
  );
};
