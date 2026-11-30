import React, { useState } from "react";
import { Terminal, Swords, Trophy, Play } from "lucide-react";
import { MatchState } from "../types/game";

interface BottomPanelProps {
  matchState: MatchState | null;
  systemLogs: string[];
  onRunAgain: () => void;
}

type TabKey = "console" | "combat" | "results";

export const BottomPanel: React.FC<BottomPanelProps> = ({
  matchState,
  systemLogs,
  onRunAgain,
}) => {
  const [tab, setTab] = useState<TabKey>("console");
  const results = matchState?.results;

  // Automatically surface results when match completes if user is on console/combat
  const activeTab: TabKey = results && tab === "results" ? "results" : tab;

  return (
    <div className="flex flex-col h-full bg-[#0B0F14] border-t border-slate-800">
      <div className="flex items-center justify-between px-3 py-1.5 bg-[#0F141B] border-b border-slate-800">
        <div className="flex items-center gap-1">
          <button
            onClick={() => setTab("console")}
            className={`flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono rounded-xs ${
              activeTab === "console"
                ? "bg-slate-800 text-cyan-300 border border-slate-700"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Terminal className="w-3.5 h-3.5" />
            Console &amp; Errors
            {(matchState?.errors.length ?? 0) > 0 && (
              <span className="px-1 bg-red-500/20 text-red-400 rounded-xs text-[10px]">
                {matchState?.errors.length}
              </span>
            )}
          </button>

          <button
            onClick={() => setTab("combat")}
            className={`flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono rounded-xs ${
              activeTab === "combat"
                ? "bg-slate-800 text-cyan-300 border border-slate-700"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Swords className="w-3.5 h-3.5" />
            Combat Feed ({matchState?.events.length ?? 0})
          </button>

          <button
            onClick={() => setTab("results")}
            className={`flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono rounded-xs ${
              activeTab === "results"
                ? "bg-slate-800 text-cyan-300 border border-slate-700"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Trophy className="w-3.5 h-3.5" />
            Match Results
            {results && (
              <span className="px-1 bg-emerald-500/20 text-emerald-400 rounded-xs text-[10px]">
                READY
              </span>
            )}
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2.5 font-mono text-xs">
        {activeTab === "console" && (
          <div className="space-y-1">
            {systemLogs.map((line, i) => (
              <div key={`sys-${i}`} className="text-slate-400">
                {line}
              </div>
            ))}
            {matchState?.logs.map((line, i) => (
              <div key={`log-${i}`} className="text-cyan-200">
                {line}
              </div>
            ))}
            {matchState?.errors.map((err, i) => (
              <div key={`err-${i}`} className="text-red-400 bg-red-950/30 px-1.5 py-0.5 rounded-xs">
                {err}
              </div>
            ))}
            {systemLogs.length === 0 &&
              (matchState?.logs.length ?? 0) === 0 &&
              (matchState?.errors.length ?? 0) === 0 && (
                <div className="text-slate-500">
                  Agent stdout logs, validation diagnostics, and runtime errors will appear here.
                </div>
              )}
          </div>
        )}

        {activeTab === "combat" && (
          <div className="space-y-1">
            {matchState?.events.slice().reverse().map((evt, i) => (
              <div
                key={i}
                className={`flex items-center gap-2 px-1.5 py-0.5 rounded-xs ${
                  evt.type === "elimination"
                    ? "bg-red-950/40 text-red-300"
                    : evt.type === "astra"
                    ? "bg-orange-950/30 text-orange-300"
                    : evt.type === "error"
                    ? "text-red-400"
                    : "text-slate-300"
                }`}
              >
                <span className="text-slate-500 w-10 shrink-0">[T{evt.tick}]</span>
                <span>{evt.message}</span>
              </div>
            ))}
            {(!matchState || matchState.events.length === 0) && (
              <div className="text-slate-500">No combat events yet.</div>
            )}
          </div>
        )}

        {activeTab === "results" && (
          <div>
            {!results ? (
              <div className="text-slate-500">
                Run a match to completion to inspect detailed combat statistics.
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3 p-2.5 bg-[#0F141B] border border-slate-700 rounded-xs">
                  <div>
                    <div className="text-sm font-bold text-slate-100">
                      WINNER:{" "}
                      <span
                        className={
                          results.winner === "blue"
                            ? "text-cyan-400"
                            : results.winner === "red"
                            ? "text-orange-400"
                            : "text-slate-300"
                        }
                      >
                        {results.winner?.toUpperCase()}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {results.reason} // Duration: {results.duration_ticks} ticks
                    </div>
                  </div>
                  <div className="flex items-center gap-4 text-[11px]">
                    <div className="text-cyan-300">
                      BLUE HP: {results.blue_remaining_hp} | DMG: {results.blue_damage_dealt}
                    </div>
                    <div className="text-orange-300">
                      RED HP: {results.red_remaining_hp} | DMG: {results.red_damage_dealt}
                    </div>
                    <button
                      onClick={onRunAgain}
                      className="flex items-center gap-1 px-2.5 py-1 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold rounded-xs"
                    >
                      <Play className="w-3 h-3" /> Run Again
                    </button>
                  </div>
                </div>

                <table className="w-full text-left border-collapse text-[11px]">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-1 px-2">Bot</th>
                      <th className="py-1 px-2">Status</th>
                      <th className="py-1 px-2">HP</th>
                      <th className="py-1 px-2">DMG Dealt</th>
                      <th className="py-1 px-2">DMG Taken</th>
                      <th className="py-1 px-2">Actions</th>
                      <th className="py-1 px-2">Invalid</th>
                      <th className="py-1 px-2">Astras</th>
                    </tr>
                  </thead>
                  <tbody>
                    {results.bots.map((b) => (
                      <tr key={b.id} className="border-b border-slate-800/60">
                        <td
                          className={`py-1 px-2 font-semibold ${
                            b.team === "blue" ? "text-cyan-300" : "text-orange-300"
                          }`}
                        >
                          {b.id}
                        </td>
                        <td className="py-1 px-2">
                          {b.alive ? (
                            <span className="text-emerald-400">SURVIVED</span>
                          ) : (
                            <span className="text-red-400">ELIMINATED</span>
                          )}
                        </td>
                        <td className="py-1 px-2">{b.hp}</td>
                        <td className="py-1 px-2">{b.damage_dealt}</td>
                        <td className="py-1 px-2">{b.damage_received}</td>
                        <td className="py-1 px-2">{b.actions_executed}</td>
                        <td className="py-1 px-2 text-red-400">{b.invalid_actions}</td>
                        <td className="py-1 px-2">{b.astras_used}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

