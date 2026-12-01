import React, { useEffect, useState } from "react";
import {
  Bell,
  BookOpen,
  CheckCircle2,
  Eye,
  Lock,
  ShieldCheck,
  Swords,
  User,
  X,
} from "lucide-react";
import { api } from "../services/api";
import {
  EventConfig,
  ManagedMatchRecord,
  NotificationRecord,
  SubmissionRecord,
  UserProfile,
} from "../types/game";

interface ParticipantHubModalProps {
  isOpen: boolean;
  onClose: () => void;
  user: UserProfile | null;
  onSpectateMatch: (matchId: string) => void;
  onOpenAuth: () => void;
  initialTab?: "dashboard" | "docs";
}

export const ParticipantHubModal: React.FC<ParticipantHubModalProps> = ({
  isOpen,
  onClose,
  user,
  onSpectateMatch,
  onOpenAuth,
  initialTab = "dashboard",
}) => {
  const [tab, setTab] = useState<"dashboard" | "docs">(initialTab);
  const [eventCfg, setEventCfg] = useState<EventConfig | null>(null);
  const [submissions, setSubmissions] = useState<SubmissionRecord[]>([]);
  const [matches, setMatches] = useState<ManagedMatchRecord[]>([]);
  const [notifications, setNotifications] = useState<NotificationRecord[]>([]);
  const [upcoming, setUpcoming] = useState<
    Array<{
      tournament_name: string;
      round_number: number;
      status: string;
      opponent_username?: string | null;
      match_id?: string | null;
    }>
  >([]);
  const [guide, setGuide] = useState<any>(null);

  useEffect(() => {
    if (!isOpen) return;
    setTab(initialTab);
    api.getEventGuide().then(setGuide).catch(() => {});
    if (user) {
      api
        .getParticipantDashboard()
        .then((d) => {
          setEventCfg(d.event_config);
          setSubmissions(d.submissions);
          setMatches(d.matches);
          setNotifications(d.notifications);
          setUpcoming(d.upcoming_fixtures);
        })
        .catch(() => {});
    }
  }, [isOpen, user, initialTab]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-[#070B12] border border-cyan-500/40 rounded-xl max-w-5xl w-full h-[86vh] flex flex-col shadow-[0_0_50px_rgba(6,182,212,0.2)] overflow-hidden">
        <div className="px-6 py-4 bg-[#0A101B] border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/15 border border-cyan-400/50 flex items-center justify-center text-cyan-300">
              <User className="w-4 h-4" />
            </div>
            <div>
              <h2 className="font-display text-base font-extrabold text-white tracking-wider">
                PARTICIPANT COMMAND HUB &amp; EVENT MANUAL
              </h2>
              <p className="text-[11px] font-mono-tech text-slate-400">
                Squad Readiness, Submission Lock Status, Notifications &amp; SDK Reference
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
          <button
            onClick={() => setTab("dashboard")}
            className={`flex-1 py-3 text-xs font-display font-bold tracking-wider flex items-center justify-center gap-2 border-b-2 transition ${
              tab === "dashboard"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            MY SQUAD DASHBOARD
          </button>
          <button
            onClick={() => setTab("docs")}
            className={`flex-1 py-3 text-xs font-display font-bold tracking-wider flex items-center justify-center gap-2 border-b-2 transition ${
              tab === "docs"
                ? "border-amber-400 text-amber-300 bg-amber-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <BookOpen className="w-4 h-4" />
            BOT SDK, RULES &amp; POLICIES
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {tab === "dashboard" && !user && (
            <div className="p-10 text-center bg-[#0B111E] border border-slate-800 rounded-xl space-y-4">
              <User className="w-10 h-10 text-cyan-400 mx-auto" />
              <div className="font-display text-sm font-bold text-white">
                LOGIN TO ACCESS YOUR PARTICIPANT DASHBOARD
              </div>
              <button
                onClick={() => {
                  onClose();
                  onOpenAuth();
                }}
                className="px-6 py-2.5 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-display font-bold text-xs rounded"
              >
                LOGIN / REGISTER
              </button>
            </div>
          )}

          {tab === "dashboard" && user && (
            <div className="space-y-6">
              {eventCfg?.announcement && (
                <div className="p-3.5 rounded-lg bg-amber-500/10 border border-amber-400/40 text-xs font-mono-tech text-amber-200">
                  <span className="font-bold text-amber-300 uppercase mr-2">EVENT NOTICE:</span>
                  {eventCfg.announcement}
                </div>
              )}

              {/* Status Cards */}
              <div className="grid sm:grid-cols-4 gap-3 font-mono-tech">
                <div className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800">
                  <div className="text-[10px] text-slate-400">ELIGIBILITY</div>
                  <div className="font-display text-sm font-bold text-emerald-400 uppercase mt-1">
                    {user.status}
                  </div>
                </div>
                <div className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800">
                  <div className="text-[10px] text-slate-400">ALLOTTED ASTRA</div>
                  <div className="font-display text-sm font-bold text-amber-300 uppercase mt-1">
                    {user.allotted_astra}
                  </div>
                </div>
                <div className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800">
                  <div className="text-[10px] text-slate-400">SUBMISSION LOCK</div>
                  <div className="font-display text-sm font-bold text-cyan-300 mt-1 flex items-center gap-1">
                    {user.submission_locked || eventCfg?.submissions_locked ? (
                      <>
                        <Lock className="w-3.5 h-3.5 text-amber-400" /> LOCKED
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> OPEN
                      </>
                    )}
                  </div>
                </div>
                <div className="p-3.5 rounded-lg bg-[#0B111E] border border-slate-800">
                  <div className="text-[10px] text-slate-400">RATING / RECORD</div>
                  <div className="font-display text-sm font-bold text-white mt-1">
                    {user.stats.rating} ({user.stats.wins}W-{user.stats.losses}L)
                  </div>
                </div>
              </div>

              <div className="grid md:grid-cols-2 gap-5">
                {/* Notifications */}
                <div className="p-4 rounded-xl bg-[#0B111E] border border-slate-800 space-y-3">
                  <h3 className="font-display text-xs font-bold text-cyan-300 flex items-center gap-2">
                    <Bell className="w-4 h-4" />
                    NOTIFICATIONS ({notifications.length})
                  </h3>
                  <div className="space-y-2 max-h-60 overflow-y-auto">
                    {notifications.map((n) => (
                      <div
                        key={n.notification_id}
                        className="p-2.5 rounded bg-slate-950 border border-slate-800 text-xs font-mono-tech"
                      >
                        <div className="font-bold text-white">{n.title}</div>
                        <div className="text-slate-400 text-[11px] mt-0.5">{n.message}</div>
                      </div>
                    ))}
                    {notifications.length === 0 && (
                      <div className="text-xs font-mono-tech text-slate-500">No notifications yet.</div>
                    )}
                  </div>
                </div>

                {/* Upcoming & Match History */}
                <div className="p-4 rounded-xl bg-[#0B111E] border border-slate-800 space-y-3">
                  <h3 className="font-display text-xs font-bold text-amber-300 flex items-center gap-2">
                    <Swords className="w-4 h-4" />
                    OFFICIAL MATCHES &amp; FIXTURES ({matches.length + upcoming.length})
                  </h3>
                  <div className="space-y-2 max-h-60 overflow-y-auto">
                    {upcoming.map((u, idx) => (
                      <div
                        key={`up-${idx}`}
                        className="p-2.5 rounded bg-amber-950/20 border border-amber-500/30 text-xs font-mono-tech flex justify-between items-center"
                      >
                        <div>
                          <div className="text-amber-300 font-bold">
                            {u.tournament_name} (R{u.round_number})
                          </div>
                          <div className="text-[11px] text-slate-300">
                            vs {u.opponent_username ?? "TBD"} • {u.status.toUpperCase()}
                          </div>
                        </div>
                        {u.match_id && (
                          <button
                            onClick={() => onSpectateMatch(u.match_id!)}
                            className="px-2 py-1 rounded bg-cyan-500/20 text-cyan-300 text-[10px]"
                          >
                            WATCH
                          </button>
                        )}
                      </div>
                    ))}
                    {matches.map((m) => (
                      <div
                        key={m.match_id}
                        className="p-2.5 rounded bg-slate-950 border border-slate-800 text-xs font-mono-tech flex justify-between items-center"
                      >
                        <div>
                          <div className="text-white font-bold">
                            {m.blue_username} vs {m.red_username}
                          </div>
                          <div className="text-[11px] text-slate-400">
                            {m.map_id} • {m.status.toUpperCase()}{" "}
                            {m.winner ? `• WIN: ${m.winner.toUpperCase()}` : ""}
                          </div>
                        </div>
                        <button
                          onClick={() => onSpectateMatch(m.match_id)}
                          className="px-2 py-1 rounded bg-cyan-500/15 text-cyan-300 text-[10px] flex items-center gap-1"
                        >
                          <Eye className="w-3 h-3" /> VIEW
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Submissions */}
              <div className="p-4 rounded-xl bg-[#0B111E] border border-slate-800 space-y-2.5">
                <h3 className="font-display text-xs font-bold text-white">
                  MY SUBMISSION HISTORY ({submissions.length})
                </h3>
                {submissions.slice(0, 5).map((s) => (
                  <div
                    key={s.submission_id}
                    className="p-2.5 rounded bg-slate-950 border border-slate-800 flex items-center justify-between text-xs font-mono-tech"
                  >
                    <div>
                      <span className="text-cyan-300 font-bold">v{s.version}</span> •{" "}
                      <span className="text-slate-300">{s.submission_id}</span>
                      <div className="text-[11px] text-slate-400">{s.validation_report}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-[10px] text-amber-300">
                      {s.lifecycle_status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* DOCS & POLICIES */}
          {tab === "docs" && guide && (
            <div className="space-y-6 font-mono-tech text-xs">
              <div className="p-5 rounded-xl bg-[#0B111E] border border-cyan-500/30 space-y-3">
                <h3 className="font-display text-sm font-bold text-cyan-300">
                  BOT SDK &amp; ACTION SCHEMA (v{guide.version})
                </h3>
                <div className="text-slate-300">
                  Entry Point: <code className="text-amber-300">{guide.bot_api.entry_point}</code>
                </div>
                <div className="text-slate-400">
                  Sandbox: {guide.bot_api.sandbox_limits.isolation} (timeout{" "}
                  {guide.bot_api.sandbox_limits.timeout_seconds}s)
                </div>
                <div className="grid sm:grid-cols-2 gap-2 pt-2">
                  {guide.bot_api.action_schema.map((a: any) => (
                    <div key={a.type} className="p-3 rounded bg-slate-950 border border-slate-800">
                      <div className="font-display font-bold text-white">{a.type}</div>
                      <div className="text-cyan-300 text-[11px] mt-0.5">{JSON.stringify(a.fields)}</div>
                      <div className="text-slate-400 text-[11px] mt-1">{a.notes}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="p-5 rounded-xl bg-[#0B111E] border border-amber-500/30 space-y-3">
                <h3 className="font-display text-sm font-bold text-amber-300">
                  EVENT CONDUCT, PRIVACY &amp; DATA LIFECYCLE POLICY
                </h3>
                <ul className="list-disc pl-5 space-y-1 text-slate-300">
                  {guide.policies.conduct.map((c: string, i: number) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
                <div className="p-3 rounded bg-slate-950 border border-slate-800 text-slate-400 space-y-1">
                  <div><strong className="text-slate-200">Data Collected:</strong> {guide.policies.privacy_and_retention.data_collected}</div>
                  <div><strong className="text-slate-200">Access Control:</strong> {guide.policies.privacy_and_retention.access_control}</div>
                  <div><strong className="text-slate-200">Retention:</strong> {guide.policies.privacy_and_retention.retention}</div>
                  <div><strong className="text-slate-200">Disputes:</strong> {guide.policies.dispute_resolution}</div>
                </div>
              </div>

              <div className="p-5 rounded-xl bg-[#0B111E] border border-slate-800 space-y-2">
                <h3 className="font-display text-sm font-bold text-emerald-300">
                  ORGANIZER DAY-OF RUNBOOK
                </h3>
                {guide.organizer_runbook.map((step: string, i: number) => (
                  <div key={i} className="text-slate-300">{step}</div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
