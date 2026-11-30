import React, { useState } from "react";
import { Lock, User, Shield, KeyRound, AlertCircle, CheckCircle2, X } from "lucide-react";
import { api } from "../services/api";
import { UserProfile } from "../types/game";

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAuthenticated: (user: UserProfile) => void;
  initialMode?: "login" | "register";
}

export const AuthModal: React.FC<AuthModalProps> = ({
  isOpen,
  onClose,
  onAuthenticated,
  initialMode = "login",
}) => {
  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [teamName, setTeamName] = useState("");
  const [callsign, setCallsign] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);

    try {
      if (mode === "register") {
        if (!teamName.trim()) {
          throw new Error("Team / Clan name is required.");
        }
        const res = await api.register({
          username: username.trim(),
          password,
          team_name: teamName.trim(),
          callsign: callsign.trim() || undefined,
        });
        setSuccess(res.message);
        setTimeout(() => {
          onAuthenticated(res.user);
          onClose();
        }, 600);
      } else {
        const res = await api.login({
          username: username.trim(),
          password,
        });
        setSuccess("Login successful!");
        setTimeout(() => {
          onAuthenticated(res.user);
          onClose();
        }, 600);
      }
    } catch (err: any) {
      setError(err?.message || "Authentication failed. Please verify credentials.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4">
      <div className="bg-[#0A0E14] border border-cyan-500/40 rounded-xl max-w-md w-full shadow-[0_0_50px_rgba(6,182,212,0.25)] overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-[#0F141C] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/20 border border-cyan-400 flex items-center justify-center text-cyan-400">
              <KeyRound className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-mono font-bold text-slate-100 uppercase tracking-wider">
                {mode === "login" ? "COMMANDER ACCESS // LOGIN" : "RECRUIT REGISTRATION // SQUAD SETUP"}
              </h2>
              <p className="text-[11px] text-slate-400 font-mono">
                Authoritative tactical agent terminal
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-100 p-1.5 rounded-lg hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab switch */}
        <div className="flex border-b border-slate-800 bg-[#0B0F14]">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className={`flex-1 py-3 text-xs font-mono font-bold transition border-b-2 ${
              mode === "login"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            LOGIN
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
            className={`flex-1 py-3 text-xs font-mono font-bold transition border-b-2 ${
              mode === "register"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            REGISTER NEW COMMANDER
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-xs font-mono text-red-400 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 rounded-lg text-xs font-mono text-emerald-400 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">
              COMMANDER USERNAME
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. arjuna_01"
                className="w-full pl-9 pr-3 py-2 bg-slate-900 border border-slate-700 focus:border-cyan-400 rounded text-xs font-mono text-slate-100 placeholder-slate-600 outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">
              SECURITY KEY (PASSWORD)
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full pl-9 pr-3 py-2 bg-slate-900 border border-slate-700 focus:border-cyan-400 rounded text-xs font-mono text-slate-100 placeholder-slate-600 outline-none"
              />
            </div>
          </div>

          {mode === "register" && (
            <>
              <div>
                <label className="block text-[11px] font-mono text-slate-400 mb-1">
                  SQUAD / CLAN NAME
                </label>
                <div className="relative">
                  <Shield className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    required
                    value={teamName}
                    onChange={(e) => setTeamName(e.target.value)}
                    placeholder="e.g. Gandiva Cyber Clan"
                    className="w-full pl-9 pr-3 py-2 bg-slate-900 border border-slate-700 focus:border-cyan-400 rounded text-xs font-mono text-slate-100 placeholder-slate-600 outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-slate-400 mb-1">
                  TACTICAL CALLSIGN (OPTIONAL)
                </label>
                <input
                  type="text"
                  value={callsign}
                  onChange={(e) => setCallsign(e.target.value)}
                  placeholder="e.g. ARCHER-PRIME"
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 focus:border-cyan-400 rounded text-xs font-mono text-slate-100 placeholder-slate-600 outline-none"
                />
              </div>
            </>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-slate-950 font-mono font-bold text-xs uppercase tracking-wider rounded transition shadow-lg shadow-cyan-500/20 disabled:opacity-50"
          >
            {loading ? "AUTHENTICATING MATRIX..." : mode === "login" ? "ACCESS ARENA" : "REGISTER SQUAD"}
          </button>
        </form>
      </div>
    </div>
  );
};
