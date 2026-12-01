import React, { useEffect, useState } from "react";
import { Award, Eye, Radio, Trophy, Users, X, Crown } from "lucide-react";
import { api } from "../services/api";
import { ManagedMatchRecord, TournamentResponse, UserProfile } from "../types/game";

interface TournamentAndSpectatorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSpectateMatch: (matchId: string) => void;
  initialTab?: "brackets" | "leaderboard" | "live";
}

export const TournamentAndSpectatorModal: React.FC<TournamentAndSpectatorModalProps> = ({
  isOpen,
  onClose,
  onSpectateMatch,
  initialTab = "brackets",
}) => {
  const [tab, setTab] = useState<"brackets" | "leaderboard" | "live">(initialTab);
  const [tournaments, setTournaments] = useState<TournamentResponse[]>([]);
  const [leaderboard, setLeaderboard] = useState<UserProfile[]>([]);
  const [matches, setMatches] = useState<ManagedMatchRecord[]>([]);

  const loadData = async () => {
    try {
      const [trns, lb, ms] = await Promise.all([
        api.listTournaments(),
        api.getLeaderboard(),
        api.listSpectatorMatches(),
      ]);
      setTournaments(trns);
      setLeaderboard(lb);
      setMatches(ms);
    } catch {
      // ignore transient errors
    }
  };

  useEffect(() => {
    if (isOpen) {
      setTab(initialTab);
      loadData();
    }
  }, [isOpen, initialTab]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-[#070B12] border border-cyan-500/40 rounded-xl max-w-5xl w-full h-[86vh] flex flex-col shadow-[0_0_50px_rgba(6,182,212,0.2)] overflow-hidden">
        <div className="px-6 py-4 bg-[#0A101B] border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/15 border border-cyan-400/50 flex items-center justify-center text-cyan-300">
              <Trophy className="w-4 h-4" />
            </div>
            <div>
              <h2 className="font-display text-base font-extrabold text-white tracking-wider">
                CHAMPIONSHIP ARENA // BRACKETS &amp; LIVE MATCHES
              </h2>
              <p className="text-[11px] font-mono-tech text-slate-400">
                Official Knockout Brackets, Ranked Standings &amp; Spectator Broadcasts
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex border-b border-slate-800 bg-[#05080E]">
          {[
            { id: "brackets", label: `TOURNAMENTS (${tournaments.length})`, icon: Trophy },
            { id: "leaderboard", label: `LEADERBOARD (${leaderboard.length})`, icon: Award },
            { id: "live", label: `SPECTATOR FEED (${matches.length})`, icon: Radio },
          ].map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as "brackets" | "leaderboard" | "live")}
                className={`flex-1 py-3 text-xs font-display font-bold tracking-wider flex items-center justify-center gap-2 border-b-2 transition ${
                  active
                    ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className="w-4 h-4" />
                {t.label}
              </button>
            );
          })}
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {/* BRACKETS */}
          {tab === "brackets" && (
            <>
              {tournaments.length === 0 ? (
                <div className="p-10 text-center bg-[#0B111E] border border-slate-800 rounded-xl space-y-2">
                  <Trophy className="w-10 h-10 text-slate-600 mx-auto" />
                  <div className="font-display text-sm font-bold text-slate-300">
                    NO ACTIVE TOURNAMENT BRACKETS YET
                  </div>
                  <p className="text-xs font-mono-tech text-slate-500">
                    Organizers generate the official Knockout Bracket once team check-ins and submission locks complete.
                  </p>
                </div>
              ) : (
                tournaments.map((trn) => {
                  const rounds = Array.from(
                    new Set(trn.fixtures.map((f) => f.round_number))
                  ).sort((a, b) => a - b);

                  return (
                    <div
                      key={trn.tournament_id}
                      className="p-5 rounded-xl bg-[#0B111E] border border-cyan-500/25 space-y-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-3">
                        <div>
                          <h3 className="font-display text-base font-extrabold text-white">
                            {trn.name}
                          </h3>
                          <div className="text-[11px] font-mono-tech text-slate-400">
                            ARENA: {trn.map_id.toUpperCase()} • {trn.format.toUpperCase()} •{" "}
                            <span className="text-cyan-300">{trn.status.toUpperCase()}</span>
                          </div>
                        </div>
                        {trn.champion_username && (
                          <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-amber-500/20 border border-amber-400 text-amber-300 font-display text-xs font-bold">
                            <Crown className="w-4 h-4" />
                            CHAMPION: {trn.champion_username} ({trn.champion_team_name})
                          </div>
                        )}
                      </div>

                      <div className="grid md:grid-cols-3 gap-4 overflow-x-auto">
                        {rounds.map((rnd) => (
                          <div key={rnd} className="space-y-3">
                            <div className="text-[11px] font-display font-bold text-amber-400 tracking-widest uppercase">
                              ROUND {rnd}
                            </div>
                            {trn.fixtures
                              .filter((f) => f.round_number === rnd)
                              .map((fx) => (
                                <div
                                  key={fx.fixture_id}
                                  className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5 text-xs font-mono-tech"
                                >
                                  <div className="flex justify-between text-[10px] text-slate-500">
                                    <span>MATCH #{fx.match_index + 1}</span>
                                    <span className="text-cyan-400 uppercase">{fx.status}</span>
                                  </div>
                                  <div
                                    className={`px-2 py-1 rounded ${
                                      fx.winner_user_id && fx.winner_user_id === fx.blue_user_id
                                        ? "bg-cyan-500/20 text-cyan-200 border border-cyan-500/40 font-bold"
                                        : "bg-slate-900 text-slate-300"
                                    }`}
                                  >
                                    {fx.blue_username ?? "TBD"}
                                  </div>
                                  <div
                                    className={`px-2 py-1 rounded ${
                                      fx.winner_user_id && fx.winner_user_id === fx.red_user_id
                                        ? "bg-orange-500/20 text-orange-200 border border-orange-500/40 font-bold"
                                        : "bg-slate-900 text-slate-300"
                                    }`}
                                  >
                                    {fx.red_username ?? (fx.status === "bye" ? "BYE" : "TBD")}
                                  </div>
                                  {fx.match_id && (
                                    <button
                                      onClick={() => onSpectateMatch(fx.match_id!)}
                                      className="w-full mt-1 py-1 rounded bg-cyan-500/15 hover:bg-cyan-500/30 border border-cyan-500/40 text-cyan-300 text-[10px] font-bold flex items-center justify-center gap-1"
                                    >
                                      <Eye className="w-3 h-3" /> WATCH MATCH
                                    </button>
                                  )}
                                </div>
                              ))}
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })
              )}
            </>
          )}

          {/* LEADERBOARD */}
          {tab === "leaderboard" && (
            <div className="overflow-x-auto rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs font-mono-tech">
                <thead className="bg-[#0B111E] text-slate-400">
                  <tr>
                    <th className="p-3">#</th>
                    <th className="p-3">COMMANDER</th>
                    <th className="p-3">SQUAD</th>
                    <th className="p-3">ASTRA</th>
                    <th className="p-3">RECORD (W-L-D)</th>
                    <th className="p-3">RATING</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 bg-[#080C15]">
                  {leaderboard.map((u, idx) => (
                    <tr key={u.user_id} className="hover:bg-slate-900/50">
                      <td className="p-3 font-display font-bold text-amber-400">#{idx + 1}</td>
                      <td className="p-3 font-bold text-white">{u.username}</td>
                      <td className="p-3 text-slate-300">{u.team_name}</td>
                      <td className="p-3 text-cyan-300 uppercase">{u.allotted_astra}</td>
                      <td className="p-3 text-slate-200">
                        {u.stats.wins}-{u.stats.losses}-{u.stats.draws}
                      </td>
                      <td className="p-3 font-display font-bold text-emerald-400">
                        {u.stats.rating}
                      </td>
                    </tr>
                  ))}
                  {leaderboard.length === 0 && (
                    <tr>
                      <td colSpan={6} className="p-8 text-center text-slate-500">
                        <Users className="w-6 h-6 mx-auto mb-2" />
                        No registered players yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {/* LIVE SPECTATOR FEED */}
          {tab === "live" && (
            <div className="space-y-3">
              {matches.map((m) => (
                <div
                  key={m.match_id}
                  className="p-4 rounded-xl bg-[#0B111E] border border-slate-800 flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1 font-mono-tech">
                    <div className="flex items-center gap-2">
                      <span
                        className={`w-2 h-2 rounded-full ${
                          m.status === "running"
                            ? "bg-emerald-400 animate-ping"
                            : "bg-slate-500"
                        }`}
                      />
                      <span className="text-xs font-bold text-cyan-300 uppercase">
                        {m.match_type} • {m.status}
                      </span>
                      <span className="text-[11px] text-slate-500">{m.map_id}</span>
                    </div>
                    <div className="text-sm font-display font-bold text-white">
                      {m.blue_username}{" "}
                      <span className="text-xs text-cyan-400">({m.blue_astra})</span>{" "}
                      <span className="text-slate-500 mx-1">VS</span>
                      {m.red_username}{" "}
                      <span className="text-xs text-orange-400">({m.red_astra})</span>
                    </div>
                    {m.winner && (
                      <div className="text-[11px] text-amber-300">
                        Winner: {m.winner.toUpperCase()} ({m.reason})
                      </div>
                    )}
                  </div>
                  <button
                    onClick={() => onSpectateMatch(m.match_id)}
                    className="px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-display font-bold text-xs flex items-center gap-1.5"
                  >
                    <Eye className="w-4 h-4" />
                    SPECTATE
                  </button>
                </div>
              ))}
              {matches.length === 0 && (
                <div className="p-10 text-center text-xs font-mono-tech text-slate-500 bg-[#0B111E] border border-slate-800 rounded-xl">
                  No official or PvP matches recorded yet.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
