import React, { useState, useEffect } from "react";
import {
  Swords,
  Users,
  PlusCircle,
  LogIn,
  Radio,
  Play,
  X,
  AlertCircle,
  Copy,
  Check,
  Shield,
  Zap,
} from "lucide-react";
import { api } from "../services/api";
import { MapDefinition, MatchState, PvPRoomInfo, UserProfile } from "../types/game";

interface PvPMatchModalProps {
  isOpen: boolean;
  onClose: () => void;
  user: UserProfile | null;
  maps: MapDefinition[];
  onStartPvPMatch: (state: MatchState, room: PvPRoomInfo) => void;
  onOpenAuth: () => void;
}

export const PvPMatchModal: React.FC<PvPMatchModalProps> = ({
  isOpen,
  onClose,
  user,
  maps,
  onStartPvPMatch,
  onOpenAuth,
}) => {
  const [tab, setTab] = useState<"lobby" | "create" | "join">("lobby");
  const [rooms, setRooms] = useState<PvPRoomInfo[]>([]);
  const [selectedMapId, setSelectedMapId] = useState("open_arena");
  const [joinCode, setJoinCode] = useState("");
  const [activeRoom, setActiveRoom] = useState<PvPRoomInfo | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  // Poll active room when waiting
  useEffect(() => {
    let timer: any = null;
    if (activeRoom && (activeRoom.status === "waiting" || activeRoom.status === "ready")) {
      timer = setInterval(async () => {
        try {
          const fresh = await api.getPvPRoom(activeRoom.room_code);
          setActiveRoom(fresh);
        } catch {
          // ignore
        }
      }, 1500);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [activeRoom]);

  // Load rooms on open
  useEffect(() => {
    if (isOpen) {
      loadRooms();
    }
  }, [isOpen]);

  const loadRooms = async () => {
    try {
      const list = await api.listPvPRooms();
      setRooms(list);
    } catch {
      // ignore
    }
  };

  if (!isOpen) return null;

  if (!user) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4">
        <div className="bg-[#0A0E14] border border-cyan-500/40 rounded-xl max-w-md w-full p-6 text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-cyan-500/10 border border-cyan-400 mx-auto flex items-center justify-center text-cyan-400">
            <Swords className="w-6 h-6" />
          </div>
          <h2 className="text-base font-mono font-bold text-slate-100">
            COMMANDER AUTHENTICATION REQUIRED
          </h2>
          <p className="text-xs font-mono text-slate-400">
            You must log in or register your tactical squad to host or join player-to-player matches.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <button
              onClick={onClose}
              className="px-4 py-2 border border-slate-700 text-xs font-mono text-slate-400 rounded hover:bg-slate-800"
            >
              CANCEL
            </button>
            <button
              onClick={() => {
                onClose();
                onOpenAuth();
              }}
              className="px-6 py-2 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono font-bold text-xs rounded"
            >
              LOGIN / REGISTER
            </button>
          </div>
        </div>
      </div>
    );
  }

  const handleCreateRoom = async () => {
    setError(null);
    setLoading(true);
    try {
      const room = await api.createPvPRoom({
        map_id: selectedMapId,
        astra: user.allotted_astra,
      });
      setActiveRoom(room);
      setTab("lobby");
    } catch (err: any) {
      setError(err?.message || "Failed to create room.");
    } finally {
      setLoading(false);
    }
  };

  const handleJoinRoom = async (codeToJoin?: string) => {
    const code = (codeToJoin || joinCode).trim().toUpperCase();
    if (!code) return;
    setError(null);
    setLoading(true);
    try {
      const room = await api.joinPvPRoom({
        room_code: code,
        astra: user.allotted_astra,
      });
      setActiveRoom(room);
    } catch (err: any) {
      setError(err?.message || "Failed to join room.");
    } finally {
      setLoading(false);
    }
  };

  const handleStartMatch = async () => {
    if (!activeRoom) return;
    setError(null);
    setLoading(true);
    try {
      const state = await api.startPvPMatch(activeRoom.room_code);
      onStartPvPMatch(state, activeRoom);
      onClose();
    } catch (err: any) {
      setError(err?.message || "Failed to start match.");
    } finally {
      setLoading(false);
    }
  };

  const handleCopyCode = (code: string) => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4">
      <div className="bg-[#0A0E14] border border-cyan-500/40 rounded-xl max-w-2xl w-full shadow-[0_0_50px_rgba(6,182,212,0.2)] overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-[#0F141C] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/20 border border-cyan-400 flex items-center justify-center text-cyan-400">
              <Swords className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-mono font-bold text-slate-100 flex items-center gap-2">
                PLAYER VS PLAYER ARENA LOBBY
                <span className="text-[11px] font-normal px-2 py-0.5 bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 rounded">
                  HEAD-TO-HEAD
                </span>
              </h2>
              <p className="text-xs text-slate-400 font-mono">
                Challenge registered commanders to live tactical combat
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

        {/* Navigation Tabs */}
        <div className="flex border-b border-slate-800 bg-[#0B0F14]">
          <button
            onClick={() => {
              setTab("lobby");
              loadRooms();
            }}
            className={`flex-1 py-3 text-xs font-mono font-bold flex items-center justify-center gap-2 border-b-2 transition ${
              tab === "lobby"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <Radio className="w-4 h-4" />
            ACTIVE ROOMS ({rooms.length})
          </button>
          <button
            onClick={() => setTab("create")}
            className={`flex-1 py-3 text-xs font-mono font-bold flex items-center justify-center gap-2 border-b-2 transition ${
              tab === "create"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <PlusCircle className="w-4 h-4" />
            CREATE ROOM
          </button>
          <button
            onClick={() => setTab("join")}
            className={`flex-1 py-3 text-xs font-mono font-bold flex items-center justify-center gap-2 border-b-2 transition ${
              tab === "join"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <LogIn className="w-4 h-4" />
            JOIN BY CODE
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto flex-1 space-y-4">
          {error && (
            <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-xs font-mono text-red-400 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {/* Active room card if user is currently in a room */}
          {activeRoom && (
            <div className="bg-[#0F141C] border-2 border-cyan-500/60 rounded-xl p-5 space-y-4 shadow-[0_0_30px_rgba(6,182,212,0.15)]">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <div className="flex items-center gap-3">
                  <span className="text-xs font-mono text-slate-400">ROOM CODE:</span>
                  <span className="text-base font-mono font-extrabold text-cyan-400 tracking-widest bg-slate-900 px-3 py-1 rounded border border-cyan-500/30">
                    {activeRoom.room_code}
                  </span>
                  <button
                    onClick={() => handleCopyCode(activeRoom.room_code)}
                    className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-slate-100 transition"
                    title="Copy Room Code"
                  >
                    {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4" />}
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`inline-block w-2.5 h-2.5 rounded-full ${
                      activeRoom.status === "ready"
                        ? "bg-emerald-400 animate-pulse"
                        : "bg-amber-400 animate-ping"
                    }`}
                  />
                  <span className="text-xs font-mono font-bold uppercase text-slate-300">
                    STATUS: {activeRoom.status}
                  </span>
                </div>
              </div>

              {/* Both Fighters display */}
              <div className="grid grid-cols-2 gap-4">
                {/* Host Blue */}
                <div className="p-3 bg-blue-950/30 border border-blue-500/40 rounded-lg space-y-1">
                  <div className="text-[10px] font-mono text-blue-400 font-bold uppercase">
                    BLUE SQUAD // HOST
                  </div>
                  <div className="text-sm font-mono font-bold text-slate-100">
                    {activeRoom.host_username}
                  </div>
                  <div className="text-xs font-mono text-slate-400">
                    {activeRoom.host_team_name}
                  </div>
                  <div className="text-[11px] font-mono text-cyan-300 pt-1 flex items-center gap-1">
                    <Shield className="w-3 h-3" />
                    ASTRA: {activeRoom.host_astra.toUpperCase()}
                  </div>
                </div>

                {/* Guest Red */}
                <div className="p-3 bg-red-950/30 border border-red-500/40 rounded-lg space-y-1">
                  <div className="text-[10px] font-mono text-red-400 font-bold uppercase">
                    RED SQUAD // CHALLENGER
                  </div>
                  {activeRoom.guest_username ? (
                    <>
                      <div className="text-sm font-mono font-bold text-slate-100">
                        {activeRoom.guest_username}
                      </div>
                      <div className="text-xs font-mono text-slate-400">
                        {activeRoom.guest_team_name}
                      </div>
                      <div className="text-[11px] font-mono text-orange-400 pt-1 flex items-center gap-1">
                        <Zap className="w-3 h-3" />
                        ASTRA: {activeRoom.guest_astra?.toUpperCase()}
                      </div>
                    </>
                  ) : (
                    <div className="h-full flex flex-col justify-center text-xs font-mono text-slate-500 italic">
                      Waiting for challenger to connect...
                    </div>
                  )}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center justify-between pt-2">
                <button
                  onClick={() => setActiveRoom(null)}
                  className="px-3 py-1.5 border border-slate-700 text-xs font-mono text-slate-400 hover:text-slate-200 rounded"
                >
                  LEAVE ROOM
                </button>
                {activeRoom.status === "ready" ? (
                  <button
                    onClick={handleStartMatch}
                    disabled={loading}
                    className="flex items-center gap-2 px-6 py-2 bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500 text-slate-950 font-mono font-bold text-xs uppercase tracking-wider rounded shadow-lg shadow-emerald-500/30"
                  >
                    <Play className="w-4 h-4 fill-current" />
                    LAUNCH LIVE MATCH
                  </button>
                ) : (
                  <div className="text-xs font-mono text-amber-400 flex items-center gap-2">
                    <Radio className="w-4 h-4 animate-spin" />
                    Share code <span className="font-bold underline">{activeRoom.room_code}</span> with your opponent...
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Lobby List Tab */}
          {tab === "lobby" && !activeRoom && (
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs font-mono text-slate-400">
                <span>AVAILABLE ARENAS</span>
                <button onClick={loadRooms} className="hover:text-cyan-300 underline">
                  REFRESH
                </button>
              </div>

              {rooms.length === 0 ? (
                <div className="p-8 text-center bg-[#0F141C] border border-slate-800 rounded-lg space-y-2">
                  <Users className="w-8 h-8 text-slate-600 mx-auto" />
                  <p className="text-xs font-mono text-slate-400">
                    No open challenges currently waiting in queue.
                  </p>
                  <button
                    onClick={() => setTab("create")}
                    className="px-4 py-2 bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-500/40 text-cyan-300 font-mono text-xs rounded"
                  >
                    CREATE THE FIRST ROOM
                  </button>
                </div>
              ) : (
                <div className="space-y-2">
                  {rooms.map((r) => (
                    <div
                      key={r.room_code}
                      className="p-4 bg-[#0F141C] border border-slate-800 hover:border-cyan-500/40 rounded-lg flex items-center justify-between transition"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-mono font-bold text-cyan-400">
                            {r.room_code}
                          </span>
                          <span className="text-[10px] font-mono px-2 py-0.5 bg-slate-800 text-slate-400 rounded">
                            {r.map_id.toUpperCase()}
                          </span>
                        </div>
                        <div className="text-xs font-mono text-slate-300">
                          HOST: <span className="font-bold text-slate-100">{r.host_username}</span> ({r.host_team_name})
                        </div>
                        <div className="text-[11px] font-mono text-amber-400">
                          ASTRA: {r.host_astra.toUpperCase()}
                        </div>
                      </div>

                      {r.host_user_id === user.user_id ? (
                        <button
                          onClick={() => setActiveRoom(r)}
                          className="px-4 py-1.5 bg-slate-800 hover:bg-slate-700 text-xs font-mono text-cyan-300 rounded border border-slate-600"
                        >
                          RESUME ROOM
                        </button>
                      ) : (
                        <button
                          onClick={() => handleJoinRoom(r.room_code)}
                          disabled={loading || r.status !== "waiting"}
                          className="px-5 py-2 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono font-bold text-xs rounded transition"
                        >
                          CHALLENGE
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Create Room Tab */}
          {tab === "create" && !activeRoom && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-mono text-slate-400 mb-2">
                  SELECT BATTLEFIELD ARENA
                </label>
                <div className="grid grid-cols-2 gap-3">
                  {maps.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setSelectedMapId(m.id)}
                      className={`p-3 text-left rounded-lg border transition ${
                        selectedMapId === m.id
                          ? "bg-cyan-500/10 border-cyan-400 shadow-[0_0_15px_rgba(6,182,212,0.2)]"
                          : "bg-slate-900 border-slate-800 hover:border-slate-700"
                      }`}
                    >
                      <div className="text-xs font-mono font-bold text-slate-100">
                        {m.name}
                      </div>
                      <div className="text-[11px] font-mono text-slate-400">
                        {m.width}x{m.height} // {m.difficulty}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              <div className="p-3 bg-slate-900 border border-slate-800 rounded-lg space-y-1">
                <div className="text-xs font-mono text-slate-400">
                  EQUIPPED ASTRA LOADOUT:
                </div>
                <div className="text-sm font-mono font-bold text-cyan-300">
                  {user.allotted_astra.toUpperCase()} ({user.title})
                </div>
              </div>

              <button
                onClick={handleCreateRoom}
                disabled={loading}
                className="w-full py-3 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-slate-950 font-mono font-bold text-xs uppercase tracking-wider rounded transition shadow-lg shadow-cyan-500/20"
              >
                {loading ? "INITIALIZING SECURE BATTLE ROOM..." : "HOST BATTLE ROOM"}
              </button>
            </div>
          )}

          {/* Join By Code Tab */}
          {tab === "join" && !activeRoom && (
            <div className="space-y-4 max-w-md mx-auto py-4">
              <div>
                <label className="block text-xs font-mono text-slate-400 mb-2 text-center">
                  ENTER 6-CHARACTER ROOM CODE
                </label>
                <input
                  type="text"
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value)}
                  placeholder="e.g. WAR-XYZ123"
                  className="w-full text-center text-lg tracking-widest font-mono font-bold uppercase py-3 bg-slate-900 border border-slate-700 focus:border-cyan-400 rounded-lg text-slate-100 outline-none"
                />
              </div>

              <button
                onClick={() => handleJoinRoom()}
                disabled={loading || !joinCode.trim()}
                className="w-full py-3 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono font-bold text-xs uppercase tracking-wider rounded transition disabled:opacity-50"
              >
                {loading ? "CONNECTING SQUAD..." : "JOIN ARENA ROOM"}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
