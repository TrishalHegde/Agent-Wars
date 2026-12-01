import React, { useEffect, useState } from "react";
import {
  ShieldAlert,
  Swords,
  Trophy,
  Users,
  FileCode2,
  Activity,
  History,
  Lock,
  Unlock,
  Play,
  Pause,
  Square,
  RotateCcw,
  CheckCircle2,
  XCircle,
  Eye,
  X,
  AlertTriangle,
  Megaphone,
} from "lucide-react";
import { api } from "../services/api";
import {
  AdminAuditLogEntry,
  AdminSubmissionSummary,
  EventConfig,
  ManagedMatchRecord,
  MapDefinition,
  SubmissionRecord,
  TournamentResponse,
  UserProfile,
} from "../types/game";

interface AdminCommandCenterModalProps {
  isOpen: boolean;
  onClose: () => void;
  maps: MapDefinition[];
  onSpectateMatch: (matchId: string) => void;
}

type AdminTab = "arrange" | "tournaments" | "players" | "matches" | "config" | "audit";

export const AdminCommandCenterModal: React.FC<AdminCommandCenterModalProps> = ({
  isOpen,
  onClose,
  maps,
  onSpectateMatch,
}) => {
  const [tab, setTab] = useState<AdminTab>("arrange");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [overview, setOverview] = useState<{
    event_config: EventConfig;
    health: { backend: boolean; database: boolean; agent_runtime: boolean };
    counts: Record<string, number>;
  } | null>(null);
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [submissions, setSubmissions] = useState<AdminSubmissionSummary[]>([]);
  const [inspectedSub, setInspectedSub] = useState<SubmissionRecord | null>(null);
  const [matches, setMatches] = useState<ManagedMatchRecord[]>([]);
  const [tournaments, setTournaments] = useState<TournamentResponse[]>([]);
  const [auditLogs, setAuditLogs] = useState<AdminAuditLogEntry[]>([]);

  // Arrange Fight state
  const [blueUserId, setBlueUserId] = useState("");
  const [redUserId, setRedUserId] = useState("");
  const [arrangeMapId, setArrangeMapId] = useState("open_arena");
  const [useLocked, setUseLocked] = useState(true);
  const [arrangeReason, setArrangeReason] = useState("Official organizer-scheduled match");

  // Create Tournament state
  const [tournamentName, setTournamentName] = useState("Agent Wars V1 Knockout");
  const [tournamentMapId, setTournamentMapId] = useState("open_arena");

  // Event Config form
  const [cfgEventName, setCfgEventName] = useState("");
  const [cfgAnnouncement, setCfgAnnouncement] = useState("");

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, us, subs, ms, trns, logs] = await Promise.all([
        api.getAdminOverview(),
        api.adminListUsers(),
        api.adminListSubmissions(),
        api.adminListMatches(),
        api.listTournaments(),
        api.adminListAuditLogs(),
      ]);
      setOverview(ov);
      setCfgEventName(ov.event_config.event_name);
      setCfgAnnouncement(ov.event_config.announcement);
      setUsers(us);
      setSubmissions(subs);
      setMatches(ms);
      setTournaments(trns);
      setAuditLogs(logs);

      const activePlayers = us.filter((u) => u.role !== "admin" && u.status === "active");
      if (!blueUserId && activePlayers[0]) setBlueUserId(activePlayers[0].user_id);
      if (!redUserId && activePlayers[1]) setRedUserId(activePlayers[1].user_id);
    } catch (err: any) {
      setError(err?.message || "Failed to load organizer dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadAll();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const players = users.filter((u) => u.role !== "admin");
  const activePlayers = players.filter((u) => u.status === "active");

  const flash = (msg: string) => {
    setNotice(msg);
    setTimeout(() => setNotice(null), 4000);
  };

  const handleArrangeFight = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!blueUserId || !redUserId) return;
    setError(null);
    setLoading(true);
    try {
      const rec = await api.adminArrangeMatch({
        blue_user_id: blueUserId,
        red_user_id: redUserId,
        map_id: arrangeMapId,
        use_locked_submissions: useLocked,
        reason: arrangeReason,
      });
      flash(`Official fight launched: ${rec.blue_username} vs ${rec.red_username} (${rec.match_id})`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || "Failed to arrange match.");
    } finally {
      setLoading(false);
    }
  };

  const handleCreateTournament = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const trn = await api.adminCreateTournament({
        name: tournamentName,
        map_id: tournamentMapId,
      });
      flash(`Tournament bracket '${trn.name}' generated with ${trn.fixtures.length} fixtures.`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || "Failed to create tournament.");
    } finally {
      setLoading(false);
    }
  };

  const handleLockAllSubmissions = async () => {
    if (!window.confirm("Freeze and lock all active players' latest approved submissions?")) return;
    try {
      const res = await api.adminLockAllSubmissions();
      flash(`Locked ${res.locked_players} player submissions globally.`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || "Failed to lock submissions.");
    }
  };

  const handleUserStatus = async (userId: string, status: string) => {
    const reason = window.prompt(`Reason for setting status '${status}':`, "Organizer review");
    if (reason === null) return;
    try {
      await api.adminUpdateUserStatus(userId, { status, reason });
      flash(`Updated player status to ${status}.`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || "Failed to update player.");
    }
  };

  const handleMatchControl = async (matchId: string, action: string) => {
    let winner: string | undefined;
    let reason = `Organizer ${action}`;
    if (action === "resolve") {
      const input = window.prompt("Enter authoritative winner ('blue', 'red', or 'draw'):", "blue");
      if (!input || !["blue", "red", "draw"].includes(input.toLowerCase())) return;
      winner = input.toLowerCase();
      reason = window.prompt("Enter resolution reason for Audit Log:", "Referee decision") || "Referee decision";
    } else if (action === "stop" || action === "restart") {
      if (!window.confirm(`Confirm ${action.toUpperCase()} for match ${matchId}?`)) return;
    }
    try {
      await api.adminMatchAction(matchId, { action, winner, reason });
      flash(`Match ${matchId}: ${action.toUpperCase()} executed.`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || `Failed to ${action} match.`);
    }
  };

  const handleToggleConfigFlag = async (
    key: "registration_open" | "submissions_locked" | "match_creation_paused",
    nextVal: boolean
  ) => {
    try {
      await api.updateEventConfig({
        [key]: nextVal,
        reason: `Organizer toggled ${key} = ${nextVal}`,
      });
      flash(`Updated ${key} to ${nextVal ? "ENABLED" : "DISABLED"}.`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || "Failed to update config.");
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-5">
      <div className="bg-[#070B12] border border-amber-500/40 rounded-xl w-full max-w-6xl h-[90vh] flex flex-col shadow-[0_0_60px_rgba(245,158,11,0.18)] overflow-hidden">
        {/* Header */}
        <div className="px-5 py-3.5 bg-[#0A101B] border-b border-slate-800 flex items-center justify-between gap-4 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-amber-500/15 border border-amber-400/50 flex items-center justify-center text-amber-400">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <h2 className="font-display text-sm sm:text-base font-extrabold text-white tracking-wider">
                ORGANIZER COMMAND CENTER
              </h2>
              <p className="text-[11px] font-mono-tech text-slate-400">
                Match Arranger • Submission Locks • Brackets • Live Operations • Audit Trail
              </p>
            </div>
          </div>

          {/* Health Pills */}
          <div className="hidden lg:flex items-center gap-2 text-[10px] font-mono-tech">
            <span className={`px-2 py-1 rounded border ${overview?.health.backend ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-300" : "bg-red-500/10 border-red-500/40 text-red-300"}`}>
              API: {overview?.health.backend ? "UP" : "DOWN"}
            </span>
            <span className={`px-2 py-1 rounded border ${overview?.health.database ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-300" : "bg-red-500/10 border-red-500/40 text-red-300"}`}>
              DB: {overview?.health.database ? "UP" : "DOWN"}
            </span>
            <span className={`px-2 py-1 rounded border ${overview?.health.agent_runtime ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-300" : "bg-amber-500/10 border-amber-500/40 text-amber-300"}`}>
              SANDBOX: {overview?.health.agent_runtime ? "UP" : "OFFLINE"}
            </span>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation Tabs */}
        <div className="flex flex-wrap border-b border-slate-800 bg-[#05080E] px-2 shrink-0">
          {[
            { id: "arrange", label: "ARRANGE FIGHT", icon: Swords },
            { id: "tournaments", label: `BRACKETS (${tournaments.length})`, icon: Trophy },
            { id: "players", label: `PLAYERS & CODE (${players.length})`, icon: Users },
            { id: "matches", label: `LIVE OPS (${matches.length})`, icon: Activity },
            { id: "config", label: "EVENT & EMERGENCY", icon: AlertTriangle },
            { id: "audit", label: `AUDIT LOG (${auditLogs.length})`, icon: History },
          ].map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as AdminTab)}
                className={`flex items-center gap-1.5 px-4 py-3 text-[11px] font-display font-bold tracking-wider border-b-2 transition ${
                  active
                    ? "border-amber-400 text-amber-300 bg-amber-500/5"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {/* Alerts */}
        {(error || notice) && (
          <div className="px-5 pt-3 shrink-0 space-y-2">
            {error && (
              <div className="p-2.5 rounded bg-red-500/10 border border-red-500/40 text-xs font-mono-tech text-red-300">
                {error}
              </div>
            )}
            {notice && (
              <div className="p-2.5 rounded bg-emerald-500/10 border border-emerald-500/40 text-xs font-mono-tech text-emerald-300">
                {notice}
              </div>
            )}
          </div>
        )}

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6">
          {/* TAB 1: ARRANGE FIGHT */}
          {tab === "arrange" && (
            <div className="grid lg:grid-cols-12 gap-6">
              <form
                onSubmit={handleArrangeFight}
                className="lg:col-span-7 bg-[#0B111E] border border-cyan-500/30 rounded-xl p-5 space-y-4"
              >
                <div className="flex items-center justify-between border-b border-white/10 pb-3">
                  <h3 className="font-display text-sm font-bold text-cyan-300">
                    SCHEDULE &amp; LAUNCH OFFICIAL 1v1 FIGHT
                  </h3>
                  <span className="text-[10px] font-mono-tech text-slate-400">
                    {activePlayers.length} ELIGIBLE PLAYERS
                  </span>
                </div>

                {activePlayers.length < 2 ? (
                  <div className="p-4 rounded bg-amber-500/10 border border-amber-500/30 text-xs font-mono-tech text-amber-300">
                    Need at least 2 active registered players to arrange a player-vs-player fight.
                  </div>
                ) : (
                  <>
                    <div className="grid sm:grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[10px] font-mono-tech text-cyan-400 mb-1">
                          BLUE CORNER (PLAYER A)
                        </label>
                        <select
                          value={blueUserId}
                          onChange={(e) => setBlueUserId(e.target.value)}
                          className="w-full bg-slate-950 border border-cyan-500/40 rounded px-3 py-2 text-xs font-mono-tech text-white"
                        >
                          {activePlayers.map((p) => (
                            <option key={p.user_id} value={p.user_id}>
                              {p.username} ({p.team_name}) • {p.allotted_astra.toUpperCase()}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="block text-[10px] font-mono-tech text-orange-400 mb-1">
                          RED CORNER (PLAYER B)
                        </label>
                        <select
                          value={redUserId}
                          onChange={(e) => setRedUserId(e.target.value)}
                          className="w-full bg-slate-950 border border-orange-500/40 rounded px-3 py-2 text-xs font-mono-tech text-white"
                        >
                          {activePlayers.map((p) => (
                            <option key={p.user_id} value={p.user_id}>
                              {p.username} ({p.team_name}) • {p.allotted_astra.toUpperCase()}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div className="grid sm:grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[10px] font-mono-tech text-slate-400 mb-1">
                          BATTLEFIELD ARENA
                        </label>
                        <select
                          value={arrangeMapId}
                          onChange={(e) => setArrangeMapId(e.target.value)}
                          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-xs font-mono-tech text-white"
                        >
                          {maps.map((m) => (
                            <option key={m.id} value={m.id}>
                              {m.name} ({m.width}x{m.height} - {m.difficulty})
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="block text-[10px] font-mono-tech text-slate-400 mb-1">
                          AUDIT NOTE / ROUND LABEL
                        </label>
                        <input
                          type="text"
                          value={arrangeReason}
                          onChange={(e) => setArrangeReason(e.target.value)}
                          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-xs font-mono-tech text-white"
                        />
                      </div>
                    </div>

                    <label className="flex items-center gap-2 text-xs font-mono-tech text-slate-300 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={useLocked}
                        onChange={(e) => setUseLocked(e.target.checked)}
                        className="accent-cyan-400"
                      />
                      Prefer each player&apos;s locked / approved official submission snapshot
                    </label>

                    <button
                      type="submit"
                      disabled={loading || blueUserId === redUserId}
                      className="w-full py-3 bg-gradient-to-r from-amber-400 to-orange-500 hover:from-amber-300 hover:to-orange-400 disabled:opacity-50 text-slate-950 font-display font-extrabold text-xs tracking-widest rounded shadow-lg"
                    >
                      <Play className="w-4 h-4 inline mr-1.5 fill-current" />
                      LAUNCH OFFICIAL FIGHT
                    </button>
                  </>
                )}
              </form>

              {/* Quick Stats & Recent Arranged Fights */}
              <div className="lg:col-span-5 space-y-4">
                <div className="grid grid-cols-2 gap-3">
                  <div className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800">
                    <div className="text-[10px] font-mono-tech text-slate-400">RUNNING MATCHES</div>
                    <div className="font-display text-2xl font-bold text-emerald-400">
                      {overview?.counts.running_matches ?? 0}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800">
                    <div className="text-[10px] font-mono-tech text-slate-400">COMPLETED OFFICIAL</div>
                    <div className="font-display text-2xl font-bold text-cyan-400">
                      {overview?.counts.completed_matches ?? 0}
                    </div>
                  </div>
                </div>

                <div className="bg-[#0B111E] border border-slate-800 rounded-xl p-4 space-y-2.5">
                  <div className="text-xs font-display font-bold text-slate-200">
                    RECENT ORGANIZER &amp; PVP FIGHTS
                  </div>
                  {matches.slice(0, 5).map((m) => (
                    <div
                      key={m.match_id}
                      className="p-2.5 rounded bg-slate-950/90 border border-slate-800 flex items-center justify-between gap-2 text-xs font-mono-tech"
                    >
                      <div className="min-w-0">
                        <div className="text-slate-100 font-bold truncate">
                          {m.blue_username} <span className="text-slate-500">vs</span> {m.red_username}
                        </div>
                        <div className="text-[10px] text-slate-400">
                          {m.map_id} • {m.status.toUpperCase()} {m.winner ? `• WIN: ${m.winner.toUpperCase()}` : ""}
                        </div>
                      </div>
                      <button
                        onClick={() => onSpectateMatch(m.match_id)}
                        className="px-2.5 py-1 rounded bg-cyan-500/15 hover:bg-cyan-500/30 border border-cyan-500/40 text-cyan-300 text-[10px] font-bold shrink-0 flex items-center gap-1"
                      >
                        <Eye className="w-3 h-3" /> WATCH
                      </button>
                    </div>
                  ))}
                  {matches.length === 0 && (
                    <div className="text-xs font-mono-tech text-slate-500">No managed matches yet.</div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: TOURNAMENT BRACKETS */}
          {tab === "tournaments" && (
            <div className="space-y-6">
              <form
                onSubmit={handleCreateTournament}
                className="p-4 rounded-xl bg-[#0B111E] border border-amber-500/30 flex flex-wrap items-end gap-4"
              >
                <div className="flex-1 min-w-[200px]">
                  <label className="block text-[10px] font-mono-tech text-slate-400 mb-1">
                    TOURNAMENT NAME
                  </label>
                  <input
                    type="text"
                    required
                    value={tournamentName}
                    onChange={(e) => setTournamentName(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-xs font-mono-tech text-white"
                  />
                </div>
                <div className="w-56">
                  <label className="block text-[10px] font-mono-tech text-slate-400 mb-1">
                    ARENA MAP
                  </label>
                  <select
                    value={tournamentMapId}
                    onChange={(e) => setTournamentMapId(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-xs font-mono-tech text-white"
                  >
                    {maps.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 font-display font-bold text-xs rounded"
                >
                  GENERATE KNOCKOUT BRACKET ({activePlayers.length} PLAYERS)
                </button>
              </form>

              {tournaments.map((trn) => (
                <div
                  key={trn.tournament_id}
                  className="p-5 rounded-xl bg-[#0B111E] border border-slate-800 space-y-4"
                >
                  <div className="flex items-center justify-between border-b border-white/10 pb-3">
                    <div>
                      <h4 className="font-display text-sm font-bold text-white">{trn.name}</h4>
                      <div className="text-[11px] font-mono-tech text-slate-400">
                        MAP: {trn.map_id} • FORMAT: {trn.format.toUpperCase()} • STATUS: {trn.status.toUpperCase()}
                      </div>
                    </div>
                    {trn.champion_username && (
                      <div className="px-3 py-1 rounded bg-amber-500/20 border border-amber-400 text-amber-300 text-xs font-display font-bold">
                        CHAMPION: {trn.champion_username} ({trn.champion_team_name})
                      </div>
                    )}
                  </div>

                  <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
                    {trn.fixtures.map((fx) => (
                      <div
                        key={fx.fixture_id}
                        className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2 text-xs font-mono-tech"
                      >
                        <div className="flex items-center justify-between text-[10px] text-slate-400">
                          <span>ROUND {fx.round_number} • MATCH #{fx.match_index + 1}</span>
                          <span className="uppercase text-cyan-300 font-bold">{fx.status}</span>
                        </div>
                        <div className="space-y-1">
                          <div className={`px-2 py-1 rounded ${fx.winner_user_id === fx.blue_user_id && fx.winner_user_id ? "bg-cyan-500/20 text-cyan-200 border border-cyan-500/40" : "bg-slate-900 text-slate-300"}`}>
                            BLUE: {fx.blue_username ?? "TBD"}
                          </div>
                          <div className={`px-2 py-1 rounded ${fx.winner_user_id === fx.red_user_id && fx.winner_user_id ? "bg-orange-500/20 text-orange-200 border border-orange-500/40" : "bg-slate-900 text-slate-300"}`}>
                            RED: {fx.red_username ?? (fx.status === "bye" ? "BYE" : "TBD")}
                          </div>
                        </div>

                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {fx.status === "ready" && (
                            <button
                              onClick={async () => {
                                try {
                                  const m = await api.adminStartTournamentFixture(trn.tournament_id, fx.fixture_id);
                                  flash(`Started bracket match ${m.match_id}`);
                                  await loadAll();
                                } catch (err: any) {
                                  setError(err?.message || "Failed to start fixture.");
                                }
                              }}
                              className="px-2.5 py-1 rounded bg-emerald-500 text-slate-950 font-bold text-[10px]"
                            >
                              LAUNCH FIGHT
                            </button>
                          )}
                          {fx.match_id && (
                            <button
                              onClick={() => onSpectateMatch(fx.match_id!)}
                              className="px-2.5 py-1 rounded bg-cyan-500/20 border border-cyan-500/40 text-cyan-300 text-[10px]"
                            >
                              SPECTATE
                            </button>
                          )}
                          {fx.status === "running" && fx.blue_user_id && fx.red_user_id && (
                            <>
                              <button
                                onClick={async () => {
                                  await api.adminResolveTournamentFixture(trn.tournament_id, fx.fixture_id, {
                                    winner_user_id: fx.blue_user_id!,
                                    reason: "Organizer resolved Blue win",
                                  });
                                  await loadAll();
                                }}
                                className="px-2 py-1 rounded bg-slate-800 text-cyan-300 text-[10px]"
                              >
                                WIN BLUE
                              </button>
                              <button
                                onClick={async () => {
                                  await api.adminResolveTournamentFixture(trn.tournament_id, fx.fixture_id, {
                                    winner_user_id: fx.red_user_id!,
                                    reason: "Organizer resolved Red win",
                                  });
                                  await loadAll();
                                }}
                                className="px-2 py-1 rounded bg-slate-800 text-orange-300 text-[10px]"
                              >
                                WIN RED
                              </button>
                            </>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* TAB 3: PLAYERS & SUBMISSIONS */}
          {tab === "players" && (
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-bold text-white">
                  REGISTERED SQUADS &amp; ELIGIBILITY
                </h3>
                <button
                  onClick={handleLockAllSubmissions}
                  className="flex items-center gap-1.5 px-4 py-2 rounded bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/50 text-amber-300 text-xs font-display font-bold"
                >
                  <Lock className="w-3.5 h-3.5" />
                  LOCK ALL SUBMISSIONS (DEADLINE FREEZE)
                </button>
              </div>

              <div className="overflow-x-auto rounded-lg border border-slate-800">
                <table className="w-full text-left text-xs font-mono-tech">
                  <thead className="bg-slate-900/90 text-slate-400">
                    <tr>
                      <th className="p-3">COMMANDER</th>
                      <th className="p-3">SQUAD</th>
                      <th className="p-3">ASTRA</th>
                      <th className="p-3">W-L-D (RATING)</th>
                      <th className="p-3">SUBMISSION</th>
                      <th className="p-3">STATUS</th>
                      <th className="p-3">ACTIONS</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 bg-[#080C15]">
                    {players.map((p) => (
                      <tr key={p.user_id}>
                        <td className="p-3 font-bold text-white">{p.username}</td>
                        <td className="p-3 text-slate-300">{p.team_name}</td>
                        <td className="p-3 text-amber-300 uppercase">{p.allotted_astra}</td>
                        <td className="p-3 text-cyan-300">
                          {p.stats.wins}-{p.stats.losses}-{p.stats.draws} ({p.stats.rating})
                        </td>
                        <td className="p-3">
                          {p.submission_locked ? (
                            <span className="px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/40 text-amber-300 text-[10px]">
                              LOCKED
                            </span>
                          ) : (
                            <span className="text-slate-400 text-[10px]">OPEN</span>
                          )}
                        </td>
                        <td className="p-3">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] uppercase ${
                              p.status === "active"
                                ? "bg-emerald-500/15 text-emerald-300"
                                : "bg-red-500/15 text-red-300"
                            }`}
                          >
                            {p.status}
                          </span>
                        </td>
                        <td className="p-3 flex items-center gap-1.5">
                          {p.status === "active" ? (
                            <button
                              onClick={() => handleUserStatus(p.user_id, "disqualified")}
                              className="px-2 py-1 rounded bg-red-500/20 hover:bg-red-500/35 text-red-300 text-[10px]"
                            >
                              DQ
                            </button>
                          ) : (
                            <button
                              onClick={() => handleUserStatus(p.user_id, "active")}
                              className="px-2 py-1 rounded bg-emerald-500/20 hover:bg-emerald-500/35 text-emerald-300 text-[10px]"
                            >
                              RESTORE
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Submissions Oversight */}
              <div className="space-y-3">
                <h3 className="font-display text-sm font-bold text-white flex items-center gap-2">
                  <FileCode2 className="w-4 h-4 text-cyan-400" />
                  RECENT BOT SUBMISSIONS ({submissions.length})
                </h3>
                <div className="space-y-2">
                  {submissions.slice(0, 12).map((s) => (
                    <div
                      key={s.submission_id}
                      className="p-3 rounded-lg bg-[#0B111E] border border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs font-mono-tech"
                    >
                      <div>
                        <div className="text-white font-bold">
                          {s.username ?? s.team_id} • v{s.version}{" "}
                          <span className="text-cyan-300">({s.submission_id})</span>
                        </div>
                        <div className="text-[11px] text-slate-400">{s.validation_report}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-[10px] text-amber-300">
                          {s.lifecycle_status}
                        </span>
                        <button
                          onClick={async () => {
                            const full = await api.adminGetSubmission(s.submission_id);
                            setInspectedSub(full);
                          }}
                          className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 text-[10px]"
                        >
                          VIEW CODE
                        </button>
                        <button
                          onClick={async () => {
                            await api.adminReviewSubmission(s.submission_id, {
                              lifecycle_status: "LOCKED",
                              notes: "Locked by organizer",
                            });
                            await loadAll();
                          }}
                          className="px-2.5 py-1 rounded bg-amber-500/20 text-amber-300 text-[10px]"
                        >
                          LOCK
                        </button>
                        <button
                          onClick={async () => {
                            await api.adminReviewSubmission(s.submission_id, {
                              lifecycle_status: "REJECTED",
                              notes: "Rejected by organizer",
                            });
                            await loadAll();
                          }}
                          className="px-2.5 py-1 rounded bg-red-500/20 text-red-300 text-[10px]"
                        >
                          REJECT
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {inspectedSub && (
                <div className="p-4 rounded-xl bg-slate-950 border border-cyan-500/40 space-y-2">
                  <div className="flex items-center justify-between text-xs font-mono-tech">
                    <span className="text-cyan-300 font-bold">
                      INSPECTING {inspectedSub.submission_id} (v{inspectedSub.version})
                    </span>
                    <button onClick={() => setInspectedSub(null)} className="text-slate-400 hover:text-white">
                      CLOSE
                    </button>
                  </div>
                  <pre className="max-h-64 overflow-y-auto p-3 rounded bg-[#05080F] text-[11px] font-mono text-slate-200">
                    {inspectedSub.code_snapshot["agent.py"] ?? ""}
                  </pre>
                </div>
              )}
            </div>
          )}

          {/* TAB 4: LIVE MATCHES & OPERATIONS */}
          {tab === "matches" && (
            <div className="space-y-3">
              {matches.map((m) => (
                <div
                  key={m.match_id}
                  className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs font-mono-tech"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-cyan-300 font-bold">{m.match_id}</span>
                      <span className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-[10px] uppercase">
                        {m.match_type}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 text-[10px] uppercase">
                        {m.status}
                      </span>
                    </div>
                    <div className="text-slate-200">
                      {m.blue_username} ({m.blue_astra}) vs {m.red_username} ({m.red_astra}) on{" "}
                      <span className="text-cyan-300">{m.map_id}</span>
                      {m.winner ? ` • WINNER: ${m.winner.toUpperCase()}` : ""}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      onClick={() => onSpectateMatch(m.match_id)}
                      className="px-2.5 py-1 rounded bg-cyan-500/20 text-cyan-300 text-[10px] flex items-center gap-1"
                    >
                      <Eye className="w-3 h-3" /> SPECTATE
                    </button>
                    {m.status === "running" && (
                      <button
                        onClick={() => handleMatchControl(m.match_id, "pause")}
                        className="px-2 py-1 rounded bg-slate-800 text-amber-300 text-[10px] flex items-center gap-1"
                      >
                        <Pause className="w-3 h-3" /> PAUSE
                      </button>
                    )}
                    {m.status === "paused" && (
                      <button
                        onClick={() => handleMatchControl(m.match_id, "resume")}
                        className="px-2 py-1 rounded bg-emerald-600 text-white text-[10px] flex items-center gap-1"
                      >
                        <Play className="w-3 h-3" /> RESUME
                      </button>
                    )}
                    {(m.status === "running" || m.status === "paused") && (
                      <button
                        onClick={() => handleMatchControl(m.match_id, "stop")}
                        className="px-2 py-1 rounded bg-red-500/20 text-red-300 text-[10px] flex items-center gap-1"
                      >
                        <Square className="w-3 h-3" /> STOP
                      </button>
                    )}
                    <button
                      onClick={() => handleMatchControl(m.match_id, "restart")}
                      className="px-2 py-1 rounded bg-slate-800 text-slate-200 text-[10px] flex items-center gap-1"
                    >
                      <RotateCcw className="w-3 h-3" /> RESTART
                    </button>
                    {m.status !== "completed" && (
                      <button
                        onClick={() => handleMatchControl(m.match_id, "resolve")}
                        className="px-2 py-1 rounded bg-amber-500/20 text-amber-300 text-[10px]"
                      >
                        RESOLVE
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* TAB 5: EVENT & EMERGENCY CONTROLS */}
          {tab === "config" && overview && (
            <div className="grid md:grid-cols-2 gap-6">
              <div className="p-5 rounded-xl bg-[#0B111E] border border-slate-800 space-y-4">
                <h3 className="font-display text-sm font-bold text-amber-300 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4" />
                  EMERGENCY &amp; PHASE GATES
                </h3>

                {[
                  {
                    key: "registration_open" as const,
                    label: "Player Registration Open",
                    val: overview.event_config.registration_open,
                  },
                  {
                    key: "submissions_locked" as const,
                    label: "Global Submission Freeze (Locked)",
                    val: overview.event_config.submissions_locked,
                  },
                  {
                    key: "match_creation_paused" as const,
                    label: "Emergency Pause All New Matches",
                    val: overview.event_config.match_creation_paused,
                  },
                ].map((item) => (
                  <div
                    key={item.key}
                    className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between"
                  >
                    <span className="text-xs font-mono-tech text-slate-200">{item.label}</span>
                    <button
                      onClick={() => handleToggleConfigFlag(item.key, !item.val)}
                      className={`px-3 py-1 rounded text-[11px] font-display font-bold ${
                        item.val
                          ? "bg-emerald-500/20 border border-emerald-400/50 text-emerald-300"
                          : "bg-slate-800 border border-slate-700 text-slate-400"
                      }`}
                    >
                      {item.val ? "ENABLED" : "DISABLED"}
                    </button>
                  </div>
                ))}
              </div>

              <div className="p-5 rounded-xl bg-[#0B111E] border border-slate-800 space-y-4">
                <h3 className="font-display text-sm font-bold text-cyan-300 flex items-center gap-2">
                  <Megaphone className="w-4 h-4" />
                  EVENT SETTINGS &amp; BROADCAST ANNOUNCEMENT
                </h3>
                <div>
                  <label className="block text-[10px] font-mono-tech text-slate-400 mb-1">
                    EVENT TITLE
                  </label>
                  <input
                    type="text"
                    value={cfgEventName}
                    onChange={(e) => setCfgEventName(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-xs font-mono-tech text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-mono-tech text-slate-400 mb-1">
                    LIVE ANNOUNCEMENT BANNER
                  </label>
                  <textarea
                    rows={3}
                    value={cfgAnnouncement}
                    onChange={(e) => setCfgAnnouncement(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-xs font-mono-tech text-white"
                  />
                </div>
                <button
                  onClick={async () => {
                    await api.updateEventConfig({
                      event_name: cfgEventName,
                      announcement: cfgAnnouncement,
                      reason: "Updated event announcement",
                    });
                    flash("Announcement broadcast to all participants.");
                    await loadAll();
                  }}
                  className="px-5 py-2 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-display font-bold text-xs rounded"
                >
                  PUBLISH ANNOUNCEMENT
                </button>
              </div>
            </div>
          )}

          {/* TAB 6: AUDIT LOGS */}
          {tab === "audit" && (
            <div className="overflow-x-auto rounded-lg border border-slate-800">
              <table className="w-full text-left text-xs font-mono-tech">
                <thead className="bg-slate-900 text-slate-400">
                  <tr>
                    <th className="p-3">TIME</th>
                    <th className="p-3">ACTOR</th>
                    <th className="p-3">ACTION</th>
                    <th className="p-3">TARGET</th>
                    <th className="p-3">REASON</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 bg-[#080C15]">
                  {auditLogs.map((log) => (
                    <tr key={log.log_id}>
                      <td className="p-3 text-slate-500 whitespace-nowrap">
                        {new Date(log.created_at).toLocaleTimeString()}
                      </td>
                      <td className="p-3 text-amber-300">{log.actor_username}</td>
                      <td className="p-3 text-cyan-300 font-bold">{log.action}</td>
                      <td className="p-3 text-slate-300">
                        {log.target_type}:{log.target_id}
                      </td>
                      <td className="p-3 text-slate-400">{log.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
