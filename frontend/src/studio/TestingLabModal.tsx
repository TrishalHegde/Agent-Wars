import React, { useEffect, useState } from "react";
import { FlaskConical, Play, X, ChevronDown, ChevronRight, BarChart3 } from "lucide-react";
import { api } from "../services/api";
import {
  BatchMatchResponse,
  MapDefinition,
  OpponentInfo,
  SubmissionRecord,
  TeamStats,
} from "../types/game";

interface TestingLabModalProps {
  open: boolean;
  onClose: () => void;
  maps: MapDefinition[];
  opponents: OpponentInfo[];
  blueSubmissions: SubmissionRecord[];
  redSubmissions: SubmissionRecord[];
  blueWorkspace: Record<string, string>;
  redWorkspace: Record<string, string>;
  defaultMapId: string;
  defaultOpponentId: string;
}

export const TestingLabModal: React.FC<TestingLabModalProps> = ({
  open,
  onClose,
  maps,
  opponents,
  blueSubmissions,
  redSubmissions,
  blueWorkspace,
  redWorkspace,
  defaultMapId,
  defaultOpponentId,
}) => {
  const [mapId, setMapId] = useState(defaultMapId);
  const [opponentId, setOpponentId] = useState(defaultOpponentId);
  const [blueSubId, setBlueSubId] = useState<string>("");
  const [redSubId, setRedSubId] = useState<string>("");
  const [numMatches, setNumMatches] = useState<number>(5);
  const [seedStart, setSeedStart] = useState<string>("");
  const [batch, setBatch] = useState<BatchMatchResponse | null>(null);
  const [teamStats, setTeamStats] = useState<TeamStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [expandedMatch, setExpandedMatch] = useState<number | null>(null);

  useEffect(() => {
    if (!open) return;
    api.getTeamStats("team_blue").then(setTeamStats).catch(() => {});
  }, [open]);

  // Poll running batch without blocking UI
  useEffect(() => {
    if (!batch || batch.status !== "running") return;
    const timer = setInterval(() => {
      api
        .getBatch(batch.batch_id)
        .then((next) => {
          setBatch(next);
          if (next.status !== "running") {
            api.getTeamStats("team_blue").then(setTeamStats).catch(() => {});
          }
        })
        .catch(() => {});
    }, 450);
    return () => clearInterval(timer);
  }, [batch]);

  if (!open) return null;

  const handleRunBatch = async () => {
    setError(null);
    setStarting(true);
    setExpandedMatch(null);
    try {
      const parsedSeed = seedStart.trim() ? Number(seedStart.trim()) : undefined;
      if (parsedSeed !== undefined && Number.isNaN(parsedSeed)) {
        throw new Error("Starting seed must be an integer.");
      }
      const res = await api.startBatch({
        team_id: "team_blue",
        red_team_id: "team_red",
        opponent_id: opponentId,
        map_id: mapId,
        num_matches: Math.max(1, Math.min(50, numMatches)),
        seed_start: parsedSeed,
        blue_submission_id: blueSubId || undefined,
        red_submission_id: opponentId === "custom_red" && redSubId ? redSubId : undefined,
        files: blueSubId ? undefined : blueWorkspace,
        red_files: opponentId === "custom_red" && !redSubId ? redWorkspace : undefined,
      });
      setBatch(res);
    } catch (err: unknown) {
      setError((err as Error).message);
    } finally {
      setStarting(false);
    }
  };

  const pct = batch
    ? Math.round((batch.completed / Math.max(1, batch.num_matches)) * 100)
    : 0;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="bg-[#0F141B] border border-slate-700 rounded-xs max-w-5xl w-full max-h-[90vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-2.5 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-cyan-400" />
            <h3 className="text-sm font-bold font-mono text-slate-100">
              STRATEGY TESTING LAB // BATCH RUNNER &amp; STATS
            </h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 text-slate-400 hover:text-slate-100 bg-slate-900 border border-slate-700 rounded-xs"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {/* Configuration Grid */}
          <div className="grid grid-cols-2 md:grid-cols-6 gap-2.5 bg-slate-900/60 border border-slate-800 p-3 rounded-xs">
            <label className="flex flex-col gap-1 text-[11px] font-mono text-slate-400">
              BLUE AGENT
              <select
                value={blueSubId}
                onChange={(e) => setBlueSubId(e.target.value)}
                className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-cyan-300 rounded-xs"
              >
                <option value="">Current Workspace</option>
                {blueSubmissions.map((s) => (
                  <option key={s.submission_id} value={s.submission_id}>
                    v{s.version} ({s.submission_id.slice(0, 8)})
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-[11px] font-mono text-slate-400">
              OPPONENT
              <select
                value={opponentId}
                onChange={(e) => setOpponentId(e.target.value)}
                className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-slate-200 rounded-xs"
              >
                {opponents.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.name}
                  </option>
                ))}
              </select>
            </label>

            {opponentId === "custom_red" && (
              <label className="flex flex-col gap-1 text-[11px] font-mono text-slate-400">
                RED AGENT
                <select
                  value={redSubId}
                  onChange={(e) => setRedSubId(e.target.value)}
                  className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-orange-300 rounded-xs"
                >
                  <option value="">Red Workspace</option>
                  {redSubmissions.map((s) => (
                    <option key={s.submission_id} value={s.submission_id}>
                      v{s.version} ({s.submission_id.slice(0, 8)})
                    </option>
                  ))}
                </select>
              </label>
            )}

            <label className="flex flex-col gap-1 text-[11px] font-mono text-slate-400">
              MAP
              <select
                value={mapId}
                onChange={(e) => setMapId(e.target.value)}
                className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-slate-200 rounded-xs"
              >
                {maps.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-[11px] font-mono text-slate-400">
              MATCHES (1-50)
              <input
                type="number"
                min={1}
                max={50}
                value={numMatches}
                onChange={(e) => setNumMatches(Number(e.target.value))}
                className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-slate-200 rounded-xs"
              />
            </label>

            <label className="flex flex-col gap-1 text-[11px] font-mono text-slate-400">
              START SEED (OPT)
              <input
                type="text"
                placeholder="Random"
                value={seedStart}
                onChange={(e) => setSeedStart(e.target.value)}
                className="bg-slate-950 border border-slate-700 px-2 py-1 text-xs text-slate-200 rounded-xs"
              />
            </label>

            <div className="flex items-end">
              <button
                onClick={handleRunBatch}
                disabled={starting || batch?.status === "running"}
                className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-slate-950 font-mono font-bold text-xs rounded-xs"
              >
                <Play className="w-3.5 h-3.5" />
                {batch?.status === "running" ? "RUNNING..." : "RUN BATCH"}
              </button>
            </div>
          </div>

          {error && (
            <div className="p-2.5 bg-red-950/60 border border-red-700 text-red-200 text-xs font-mono rounded-xs">
              {error}
            </div>
          )}

          {/* Progress Bar */}
          {batch && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="text-slate-300">
                  Batch {batch.batch_id} //{" "}
                  <span
                    className={
                      batch.status === "completed"
                        ? "text-emerald-400"
                        : batch.status === "error"
                        ? "text-red-400"
                        : "text-cyan-400"
                    }
                  >
                    {batch.status.toUpperCase()}
                  </span>
                </span>
                <span className="text-slate-400">
                  {batch.completed} / {batch.num_matches} ({pct}%)
                </span>
              </div>
              <div className="w-full h-2 bg-slate-900 border border-slate-800 rounded-xs overflow-hidden">
                <div
                  className="h-full bg-cyan-400 transition-all duration-200"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          )}

          {/* Batch Summary Cards */}
          {batch && (
            <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
              <div className="p-2.5 bg-slate-900/70 border border-slate-800 rounded-xs font-mono">
                <div className="text-[10px] text-slate-500">WIN RATE</div>
                <div className="text-base font-bold text-cyan-300">
                  {(batch.summary.win_rate * 100).toFixed(1)}%
                </div>
              </div>
              <div className="p-2.5 bg-slate-900/70 border border-slate-800 rounded-xs font-mono">
                <div className="text-[10px] text-slate-500">W / L / D</div>
                <div className="text-base font-bold text-slate-100">
                  <span className="text-emerald-400">{batch.summary.wins}</span> /{" "}
                  <span className="text-orange-400">{batch.summary.losses}</span> /{" "}
                  <span className="text-slate-400">{batch.summary.draws}</span>
                </div>
              </div>
              <div className="p-2.5 bg-slate-900/70 border border-slate-800 rounded-xs font-mono">
                <div className="text-[10px] text-slate-500">AVG TICKS</div>
                <div className="text-base font-bold text-slate-100">
                  {batch.summary.avg_duration_ticks}
                </div>
              </div>
              <div className="p-2.5 bg-slate-900/70 border border-slate-800 rounded-xs font-mono">
                <div className="text-[10px] text-slate-500">BLUE / RED DMG</div>
                <div className="text-sm font-bold text-slate-100">
                  <span className="text-cyan-300">{batch.summary.total_blue_damage ?? 0}</span> /{" "}
                  <span className="text-orange-300">{batch.summary.total_red_damage ?? 0}</span>
                </div>
              </div>
              <div className="p-2.5 bg-slate-900/70 border border-slate-800 rounded-xs font-mono">
                <div className="text-[10px] text-slate-500">ASTRAS (B / R)</div>
                <div className="text-base font-bold text-slate-100">
                  {batch.summary.total_blue_astras ?? 0} / {batch.summary.total_red_astras ?? 0}
                </div>
              </div>
              <div className="p-2.5 bg-slate-900/70 border border-slate-800 rounded-xs font-mono">
                <div className="text-[10px] text-slate-500">BLUE SURVIVAL</div>
                <div className="text-base font-bold text-emerald-300">
                  {((batch.summary.blue_survival_rate ?? 0) * 100).toFixed(0)}%
                </div>
              </div>
            </div>
          )}

          {/* Match-by-Match Results Table */}
          {batch && batch.results.length > 0 && (
            <div className="border border-slate-800 rounded-xs overflow-hidden">
              <table className="w-full text-left text-xs font-mono">
                <thead className="bg-slate-900 text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-3 py-2">#</th>
                    <th className="px-3 py-2">SEED</th>
                    <th className="px-3 py-2">WINNER</th>
                    <th className="px-3 py-2">TICKS</th>
                    <th className="px-3 py-2">BLUE HP</th>
                    <th className="px-3 py-2">RED HP</th>
                    <th className="px-3 py-2">DMG (B / R)</th>
                    <th className="px-3 py-2">ASTRAS</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {batch.results.map((r) => {
                    const isOpen = expandedMatch === r.match_index;
                    return (
                      <React.Fragment key={r.match_index}>
                        <tr
                          onClick={() =>
                            setExpandedMatch(isOpen ? null : r.match_index)
                          }
                          className="hover:bg-slate-900/60 cursor-pointer"
                        >
                          <td className="px-3 py-1.5 text-slate-400 flex items-center gap-1">
                            {isOpen ? (
                              <ChevronDown className="w-3 h-3" />
                            ) : (
                              <ChevronRight className="w-3 h-3" />
                            )}
                            {r.match_index + 1}
                          </td>
                          <td className="px-3 py-1.5 text-slate-300">{r.seed}</td>
                          <td className="px-3 py-1.5 font-bold">
                            <span
                              className={
                                r.winner === "blue"
                                  ? "text-cyan-400"
                                  : r.winner === "red"
                                  ? "text-orange-400"
                                  : "text-slate-400"
                              }
                            >
                              {(r.winner ?? "ERROR").toUpperCase()}
                            </span>
                          </td>
                          <td className="px-3 py-1.5 text-slate-300">{r.duration_ticks}</td>
                          <td className="px-3 py-1.5 text-cyan-300">{r.blue_hp}</td>
                          <td className="px-3 py-1.5 text-orange-300">{r.red_hp}</td>
                          <td className="px-3 py-1.5 text-slate-300">
                            {r.blue_damage_dealt} / {r.red_damage_dealt}
                          </td>
                          <td className="px-3 py-1.5 text-slate-300">
                            {r.blue_astras_used} / {r.red_astras_used}
                          </td>
                        </tr>
                        {isOpen && r.bots && r.bots.length > 0 && (
                          <tr className="bg-slate-950/80">
                            <td colSpan={8} className="px-4 py-2">
                              <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                                {r.bots.map((b) => (
                                  <div
                                    key={b.id}
                                    className="p-2 bg-slate-900 border border-slate-800 rounded-xs text-[11px]"
                                  >
                                    <div className="flex justify-between font-bold">
                                      <span
                                        className={
                                          b.team === "blue" ? "text-cyan-300" : "text-orange-300"
                                        }
                                      >
                                        {b.id}
                                      </span>
                                      <span className={b.alive ? "text-emerald-400" : "text-red-400"}>
                                        {b.alive ? `${b.hp} HP` : "ELIMINATED"}
                                      </span>
                                    </div>
                                    <div className="text-slate-400 mt-1">
                                      DMG: {b.damage_dealt} | Taken: {b.damage_received}
                                    </div>
                                    <div className="text-slate-400">
                                      Actions: {b.actions_executed} | Invalid: {b.invalid_actions}
                                    </div>
                                    <div className="text-slate-500">
                                      Astra: {b.astra_used ?? "unused"}
                                    </div>
                                  </div>
                                ))}
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {/* Cumulative Team History Stats */}
          {teamStats && (
            <div className="bg-slate-900/40 border border-slate-800 p-3 rounded-xs space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-mono text-slate-300 font-bold">
                <BarChart3 className="w-3.5 h-3.5 text-cyan-400" />
                CUMULATIVE BLUE TEAM HISTORY ({teamStats.total_matches} MATCHES)
              </div>
              <div className="grid grid-cols-3 md:grid-cols-6 gap-2 text-[11px] font-mono text-slate-400">
                <div>
                  W/L/D:{" "}
                  <span className="text-slate-200">
                    {teamStats.wins}/{teamStats.losses}/{teamStats.draws}
                  </span>
                </div>
                <div>
                  Win Rate:{" "}
                  <span className="text-cyan-300">
                    {(teamStats.win_rate * 100).toFixed(1)}%
                  </span>
                </div>
                <div>
                  Avg HP: <span className="text-slate-200">{teamStats.avg_remaining_hp}</span>
                </div>
                <div>
                  Dmg Dealt:{" "}
                  <span className="text-slate-200">{teamStats.total_damage_dealt}</span>
                </div>
                <div>
                  Eliminations:{" "}
                  <span className="text-emerald-300">{teamStats.total_eliminations}</span>
                </div>
                <div>
                  Astras Used:{" "}
                  <span className="text-slate-200">{teamStats.total_astras_used}</span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

