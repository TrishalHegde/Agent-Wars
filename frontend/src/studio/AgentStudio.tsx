import React, { useCallback, useEffect, useRef, useState } from "react";
import Editor from "@monaco-editor/react";
import {
  Play,
  Pause,
  Square,
  RotateCcw,
  Save,
  Upload,
  CheckCircle2,
  Eye,
  Map as MapIcon,
  ShieldAlert,
  ArrowLeft,
  FlaskConical,
  Sparkles,
  SlidersHorizontal,
  Swords,
  User,
  Trophy,
} from "lucide-react";
import { api } from "../services/api";
import {
  AstraDefinition,
  MapDefinition,
  MatchState,
  MovementRulesConfig,
  OpponentInfo,
  PvPRoomInfo,
  SubmissionRecord,
  UserProfile,
} from "../types/game";
import { ThreeArena } from "../arena/ThreeArena";
import { MapPreview } from "../components/MapPreview";
import { FileExplorer } from "./FileExplorer";
import { TeamHud } from "./TeamHud";
import { BottomPanel } from "./BottomPanel";
import { TestingLabModal } from "./TestingLabModal";
import { AstraSelectorModal } from "./AstraSelectorModal";
import { MovementRulesModal } from "./MovementRulesModal";

interface AgentStudioProps {
  onNavigateHome: () => void;
  initialMapId?: string;
  user?: UserProfile | null;
  initialMatchState?: MatchState | null;
  initialRoom?: PvPRoomInfo | null;
  onOpenAuth?: () => void;
  onOpenAstraAllotment?: () => void;
  onOpenPvP?: () => void;
  onOpenAdmin?: () => void;
  onOpenTournaments?: () => void;
  onOpenParticipantHub?: () => void;
}

export const AgentStudio: React.FC<AgentStudioProps> = ({
  onNavigateHome,
  initialMapId,
  user,
  initialMatchState,
  initialRoom,
  onOpenAuth,
  onOpenAstraAllotment,
  onOpenPvP,
  onOpenAdmin,
  onOpenTournaments,
  onOpenParticipantHub,
}) => {
  const blueTeamId = user?.user_id ?? "team_blue";
  const resolveTeamId = useCallback(
    (slot: "team_blue" | "team_red") => (slot === "team_blue" ? blueTeamId : "team_red"),
    [blueTeamId]
  );
  const [maps, setMaps] = useState<MapDefinition[]>([]);
  const [opponents, setOpponents] = useState<OpponentInfo[]>([]);
  const [astras, setAstras] = useState<AstraDefinition[]>([]);
  const [blueAstra, setBlueAstra] = useState<string>(
    user?.allotted_astra ?? "agneyastra"
  );
  const [redAstra, setRedAstra] = useState<string>(
    initialRoom?.guest_astra ?? "agneyastra"
  );
  const [selectedMapId, setSelectedMapId] = useState<string>(initialMapId ?? "open_arena");
  const [selectedOpponentId, setSelectedOpponentId] = useState<string>("baseline_tactical");
  const [speed, setSpeed] = useState<number>(1);
  const [seedInput, setSeedInput] = useState<string>("");
  const [showVision, setShowVision] = useState<boolean>(true);
  const [showMapModal, setShowMapModal] = useState<boolean>(false);
  const [showTestingLab, setShowTestingLab] = useState<boolean>(false);
  const [showAstraModal, setShowAstraModal] = useState<boolean>(false);
  const [showMoveRulesModal, setShowMoveRulesModal] = useState<boolean>(false);
  const [editorWidthPct, setEditorWidthPct] = useState<number>(42);
  const [isDraggingSplit, setIsDraggingSplit] = useState<boolean>(false);
  const [isEditorFullscreen, setIsEditorFullscreen] = useState<boolean>(false);
  const splitContainerRef = useRef<HTMLDivElement | null>(null);
  const [movementRules, setMovementRules] = useState<MovementRulesConfig>({
    base_move_range: 2,
    slowed_move_range: 1,
    distance_metric: "chebyshev",
    allow_occupied_tile: false,
    enforce_status_restrictions: true,
  });

  const [editingTeam, setEditingTeam] = useState<"team_blue" | "team_red">("team_blue");
  const [workspaces, setWorkspaces] = useState<Record<"team_blue" | "team_red", Record<string, string>>>({
    team_blue: {},
    team_red: {},
  });
  const [activeFile, setActiveFile] = useState<string>("agent.py");
  const [dirtyByTeam, setDirtyByTeam] = useState<Record<"team_blue" | "team_red", boolean>>({
    team_blue: false,
    team_red: false,
  });
  const [submissionsByTeam, setSubmissionsByTeam] = useState<
    Record<"team_blue" | "team_red", SubmissionRecord[]>
  >({
    team_blue: [],
    team_red: [],
  });
  const [matchState, setMatchState] = useState<MatchState | null>(null);
  const [focusBotRequest, setFocusBotRequest] = useState<{ botId: string; seq: number } | null>(
    null
  );
  const [systemLogs, setSystemLogs] = useState<string[]>([]);
  const [busy, setBusy] = useState<boolean>(false);

  const files = workspaces[editingTeam];
  const dirty = dirtyByTeam[editingTeam];
  const submissions = submissionsByTeam[editingTeam];

  const wsRef = useRef<WebSocket | null>(null);

  const pushLog = useCallback((msg: string) => {
    const ts = new Date().toLocaleTimeString();
    setSystemLogs((prev) => [...prev.slice(-100), `[${ts}] ${msg}`]);
  }, []);

  useEffect(() => {
    Promise.all([
      api.listMaps(),
      api.listOpponents(),
      api.listAstras(),
      api.getWorkspace(blueTeamId),
      api.getWorkspace("team_red"),
      api.listSubmissions(blueTeamId),
      api.listSubmissions("team_red"),
    ])
      .then(([m, o, aList, blueWs, redWs, blueSubs, redSubs]) => {
        setMaps(m);
        setOpponents(o);
        setAstras(aList);
        setWorkspaces({ team_blue: blueWs.files, team_red: redWs.files });
        setSubmissionsByTeam({ team_blue: blueSubs, team_red: redSubs });
        if (initialMapId && m.some((x) => x.id === initialMapId)) {
          setSelectedMapId(initialMapId);
        } else if (m.length > 0 && !m.some((x) => x.id === selectedMapId)) {
          setSelectedMapId(m[0].id);
        }
        pushLog(
          `Agent Studio initialized (${user ? `Squad: ${user.team_name}` : "Guest Sandbox"}).`
        );
      })
      .catch((err) => {
        pushLog(`Initialization error: ${err.message}`);
      });

    return () => {
      wsRef.current?.close();
    };
  }, [initialMapId, blueTeamId, user, pushLog]);

  useEffect(() => {
    if (user?.allotted_astra) {
      setBlueAstra(user.allotted_astra);
    }
  }, [user?.allotted_astra]);

  useEffect(() => {
    if (!initialMatchState) return;
    setMatchState(initialMatchState);
    if (initialRoom) {
      setBlueAstra(initialRoom.host_astra);
      if (initialRoom.guest_astra) setRedAstra(initialRoom.guest_astra);
      pushLog(
        `PvP Room ${initialRoom.room_code}: ${initialRoom.host_username} (${initialRoom.host_astra}) vs ${initialRoom.guest_username ?? "Red"} (${initialRoom.guest_astra ?? "agneyastra"}).`
      );
    }
    wsRef.current?.close();
    wsRef.current = api.connectMatchWs(
      initialMatchState.match_id,
      (nextState) => setMatchState(nextState),
      () => pushLog(`Match stream closed (${initialMatchState.match_id}).`)
    );
  }, [initialMatchState, initialRoom, pushLog]);

  const handleSave = useCallback(async () => {
    try {
      await api.saveWorkspace(workspaces[editingTeam], resolveTeamId(editingTeam));
      setDirtyByTeam((prev) => ({ ...prev, [editingTeam]: false }));
      pushLog(`${editingTeam === "team_blue" ? "Blue" : "Red"} workspace saved.`);
    } catch (err: unknown) {
      pushLog(`Save failed: ${(err as Error).message}`);
    }
  }, [editingTeam, workspaces, resolveTeamId, pushLog]);

  // Ctrl+S shortcut
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        handleSave();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleSave]);

  // Debounced autosave for active team
  useEffect(() => {
    if (!dirty || Object.keys(files).length === 0) return;
    const targetSlot = editingTeam;
    const targetBackendId = resolveTeamId(targetSlot);
    const targetFiles = files;
    const timer = setTimeout(() => {
      api
        .saveWorkspace(targetFiles, targetBackendId)
        .then(() => setDirtyByTeam((prev) => ({ ...prev, [targetSlot]: false })))
        .catch(() => {});
    }, 1500);
    return () => clearTimeout(timer);
  }, [dirty, editingTeam, files, resolveTeamId]);

  const handleResetCode = async () => {
    try {
      const res = await api.resetWorkspace(resolveTeamId(editingTeam));
      setWorkspaces((prev) => ({ ...prev, [editingTeam]: res.files }));
      setDirtyByTeam((prev) => ({ ...prev, [editingTeam]: false }));
      pushLog(
        `${editingTeam === "team_blue" ? "Blue" : "Red"} workspace reset to starter TeamAgent code.`
      );
    } catch (err: unknown) {
      pushLog(`Reset failed: ${(err as Error).message}`);
    }
  };

  const handleValidate = async () => {
    try {
      const res = await api.validateAgent(files, resolveTeamId(editingTeam));
      if (res.valid) {
        pushLog(
          `[${editingTeam === "team_blue" ? "BLUE" : "RED"}] Validation PASSED: Syntax, TeamAgent interface, and smoke test OK.`
        );
      } else {
        pushLog(
          `[${editingTeam === "team_blue" ? "BLUE" : "RED"}] Validation FAILED: ${res.errors.join(" | ")}`
        );
      }
    } catch (err: unknown) {
      pushLog(`Validation error: ${(err as Error).message}`);
    }
  };

  const handleRunTest = async () => {
    setBusy(true);
    try {
      wsRef.current?.close();
      await Promise.all([
        api.saveWorkspace(workspaces.team_blue, blueTeamId),
        api.saveWorkspace(workspaces.team_red, "team_red"),
      ]);
      setDirtyByTeam({ team_blue: false, team_red: false });

      const parsedSeed = seedInput.trim() ? Number(seedInput.trim()) : undefined;
      if (parsedSeed !== undefined && Number.isNaN(parsedSeed)) {
        pushLog("Invalid seed: must be an integer.");
        setBusy(false);
        return;
      }

      const state = await api.startMatch({
        team_id: blueTeamId,
        red_team_id: "team_red",
        map_id: selectedMapId,
        opponent_id: selectedOpponentId,
        speed,
        seed: parsedSeed,
        blue_astra: blueAstra,
        red_astra: redAstra,
        movement_rules: movementRules,
        files: workspaces.team_blue,
        red_files: selectedOpponentId === "custom_red" ? workspaces.team_red : undefined,
      });
      setMatchState(state);
      pushLog(
        `Match ${state.match_id} started on '${selectedMapId}' (seed=${state.seed ?? "auto"}, ${
          selectedOpponentId === "custom_red"
            ? "Blue Custom vs Red Custom"
            : `Blue Custom vs ${selectedOpponentId}`
        }).`
      );
      wsRef.current = api.connectMatchWs(
        state.match_id,
        (nextState) => setMatchState(nextState),
        () => pushLog(`Match stream closed (${state.match_id}).`)
      );
    } catch (err: unknown) {
      pushLog(`Failed to start match: ${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleControl = async (action: "pause" | "resume" | "stop") => {
    if (!matchState) return;
    try {
      const updated = await api.controlMatch(matchState.match_id, action);
      setMatchState(updated);
      pushLog(`Match ${action.toUpperCase()} sent.`);
    } catch (err: unknown) {
      pushLog(`Control failed: ${(err as Error).message}`);
    }
  };

  const handleSpeedChange = async (nextSpeed: number) => {
    setSpeed(nextSpeed);
    if (matchState && (matchState.status === "running" || matchState.status === "paused")) {
      try {
        const updated = await api.controlMatch(matchState.match_id, "speed", nextSpeed);
        setMatchState(updated);
      } catch {
        // Ignore if match ended
      }
    }
  };

  const handleResetMatch = async () => {
    if (matchState && (matchState.status === "running" || matchState.status === "paused")) {
      await handleControl("stop");
    }
    await handleRunTest();
  };

  const handleSubmit = async () => {
    setBusy(true);
    try {
      const rec = await api.submitAgent(files, resolveTeamId(editingTeam));
      setSubmissionsByTeam((prev) => ({
        ...prev,
        [editingTeam]: [rec, ...prev[editingTeam]],
      }));
      pushLog(
        `[${editingTeam === "team_blue" ? "BLUE" : "RED"}] Submitted TeamAgent v${rec.version} (${rec.submission_id}) — immutable snapshot created.`
      );
    } catch (err: unknown) {
      pushLog(`Submission failed: ${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  const selectedMap = maps.find((m) => m.id === selectedMapId) ?? null;
  const isRunning = matchState?.status === "running";
  const isPaused = matchState?.status === "paused";

  return (
    <div className="flex flex-col h-screen w-screen bg-[#04070D] text-slate-100 overflow-hidden">
      {/* Top Command Bar */}
      <header className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 bg-[#060A13]/95 backdrop-blur-md border-b border-cyan-500/20 shrink-0">
        <div className="flex items-center gap-3">
          <button
            onClick={onNavigateHome}
            className="flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono-tech text-slate-300 hover:text-cyan-300 bg-slate-900/90 border border-slate-700 hover:border-cyan-500/40 rounded transition"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            HOME
          </button>
          <div className="text-sm font-bold tracking-widest font-display text-slate-100 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
            AGENT<span className="text-cyan-400">WARS</span>
            <span className="text-[10px] font-mono-tech font-normal px-1.5 py-0.5 bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 rounded">
              COMMAND STUDIO
            </span>
          </div>
          {user && (
            <button
              onClick={onOpenAstraAllotment}
              className="hidden 2xl:flex items-center gap-2 px-2.5 py-1 rounded bg-slate-900/90 border border-amber-500/30 text-[11px] font-mono-tech hover:border-amber-400 transition"
              title="Open Astra Allotment Chamber"
            >
              <User className="w-3 h-3 text-cyan-400" />
              <span className="text-slate-200 font-semibold">{user.username}</span>
              <span className="text-amber-300 uppercase font-bold">• {user.allotted_astra}</span>
            </button>
          )}
          {!user && onOpenAuth && (
            <button
              onClick={onOpenAuth}
              className="hidden 2xl:flex items-center gap-1.5 px-2.5 py-1 rounded bg-slate-900/90 border border-slate-700 hover:border-cyan-400 text-[11px] font-mono-tech text-slate-300 transition"
            >
              <User className="w-3 h-3 text-cyan-400" />
              LOGIN
            </button>
          )}
        </div>

        {/* Map & Opponent Selection */}
        <div className="flex flex-wrap items-center gap-1.5">
          <div className="flex items-center gap-1">
            <select
              value={selectedMapId}
              onChange={(e) => setSelectedMapId(e.target.value)}
              className="bg-slate-900 border border-slate-700 text-xs font-mono-tech px-2 py-1 rounded text-slate-200 focus:outline-none focus:border-cyan-500"
            >
              {maps.map((m) => (
                <option key={m.id} value={m.id}>
                  Map: {m.name} ({m.difficulty})
                </option>
              ))}
            </select>
            <button
              onClick={() => setShowMapModal(true)}
              title="Inspect Map Preview"
              className="p-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-700 rounded text-slate-300"
            >
              <MapIcon className="w-3.5 h-3.5" />
            </button>
          </div>

          <select
            value={selectedOpponentId}
            onChange={(e) => setSelectedOpponentId(e.target.value)}
            className="bg-slate-900 border border-slate-700 text-xs font-mono-tech px-2 py-1 rounded text-slate-200 focus:outline-none focus:border-cyan-500"
          >
            {opponents.map((o) => (
              <option key={o.id} value={o.id}>
                vs {o.name}
              </option>
            ))}
          </select>

          <select
            value={speed}
            onChange={(e) => handleSpeedChange(Number(e.target.value))}
            title="Spectator Playback Speed"
            className="bg-slate-900 border border-slate-700 text-xs font-mono-tech px-2 py-1 rounded text-cyan-300 focus:outline-none"
          >
            <option value={0.5}>0.5x</option>
            <option value={1}>1x</option>
            <option value={2}>2x</option>
            <option value={4}>4x</option>
          </select>

          <button
            onClick={() => setShowVision((v) => !v)}
            title="Toggle Blue Team Vision Radius"
            className={`flex items-center gap-1 px-2 py-1 text-xs font-mono-tech border rounded transition ${
              showVision
                ? "bg-cyan-500/15 border-cyan-500/40 text-cyan-300"
                : "bg-slate-900 border-slate-700 text-slate-400"
            }`}
          >
            <Eye className="w-3.5 h-3.5" />
            Vision
          </button>

          <input
            type="text"
            value={seedInput}
            onChange={(e) => setSeedInput(e.target.value)}
            placeholder="Seed"
            title="Optional deterministic match seed"
            className="w-20 bg-slate-900 border border-slate-700 text-xs font-mono-tech px-2 py-1 rounded text-slate-200 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
          />

          <button
            onClick={() => setShowAstraModal(true)}
            title="Select Pre-Match Astras for Blue & Red Teams"
            className="flex items-center gap-1 px-2.5 py-1 text-xs font-mono-tech bg-slate-900 hover:bg-slate-800 border border-amber-500/40 text-amber-300 rounded transition"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {blueAstra.slice(0, 5).toUpperCase()} / {redAstra.slice(0, 5).toUpperCase()}
          </button>

          {onOpenPvP && (
            <button
              onClick={onOpenPvP}
              title="Open 1v1 Player vs Player Lobby"
              className="flex items-center gap-1 px-2.5 py-1 text-xs font-mono-tech bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/40 text-cyan-300 rounded transition"
            >
              <Swords className="w-3.5 h-3.5" />
              PVP
            </button>
          )}

          {onOpenTournaments && (
            <button
              onClick={onOpenTournaments}
              title="Open Brackets & Leaderboard"
              className="flex items-center gap-1 px-2 py-1 text-xs font-mono-tech bg-slate-900 hover:bg-slate-800 border border-slate-700 text-amber-300 rounded transition"
            >
              <Trophy className="w-3.5 h-3.5" />
              BRACKETS
            </button>
          )}

          {onOpenParticipantHub && (
            <button
              onClick={onOpenParticipantHub}
              title="Open Squad Hub & SDK Docs"
              className="flex items-center gap-1 px-2 py-1 text-xs font-mono-tech bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 rounded transition"
            >
              <User className="w-3.5 h-3.5 text-cyan-400" />
              HUB
            </button>
          )}

          {user?.role === "admin" && onOpenAdmin && (
            <button
              onClick={onOpenAdmin}
              title="Open Organizer Admin Command Center"
              className="flex items-center gap-1 px-2.5 py-1 text-xs font-display font-bold bg-amber-500 hover:bg-amber-400 text-slate-950 rounded transition"
            >
              ADMIN
            </button>
          )}

          <button
            onClick={() => setShowMoveRulesModal(true)}
            title="Configure Organizer Movement Rules"
            className="flex items-center gap-1 px-2 py-1 text-xs font-mono-tech bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300 rounded"
          >
            <SlidersHorizontal className="w-3.5 h-3.5 text-cyan-400" />
            RULES
          </button>

          <button
            onClick={() => setShowTestingLab(true)}
            title="Open Batch Testing Lab & Match Statistics"
            className="flex items-center gap-1 px-2.5 py-1 text-xs font-mono-tech bg-slate-900 hover:bg-slate-800 border border-cyan-500/40 text-cyan-300 rounded"
          >
            <FlaskConical className="w-3.5 h-3.5" />
            LAB
          </button>
        </div>

        {/* Simulation & Code Controls */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            onClick={handleRunTest}
            disabled={busy}
            className="flex items-center gap-1.5 px-3.5 py-1 bg-gradient-to-r from-cyan-400 to-blue-500 hover:from-cyan-300 hover:to-blue-400 disabled:opacity-50 text-slate-950 font-display font-bold text-xs rounded shadow-lg shadow-cyan-500/20 transition"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            RUN TEST
          </button>

          {isRunning && (
            <button
              onClick={() => handleControl("pause")}
              className="flex items-center gap-1 px-2.5 py-1 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-xs font-mono rounded-xs"
            >
              <Pause className="w-3.5 h-3.5" />
              PAUSE
            </button>
          )}

          {isPaused && (
            <button
              onClick={() => handleControl("resume")}
              className="flex items-center gap-1 px-2.5 py-1 bg-emerald-600 hover:bg-emerald-500 text-xs font-mono rounded-xs"
            >
              <Play className="w-3.5 h-3.5" />
              RESUME
            </button>
          )}

          {(isRunning || isPaused) && (
            <button
              onClick={() => handleControl("stop")}
              className="flex items-center gap-1 px-2.5 py-1 bg-red-600/80 hover:bg-red-500 text-xs font-mono rounded-xs"
            >
              <Square className="w-3.5 h-3.5" />
              STOP
            </button>
          )}

          <button
            onClick={handleResetMatch}
            title="Restart Match"
            className="flex items-center gap-1 px-2 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono rounded-xs text-slate-300"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            RESET
          </button>

          <div className="h-5 w-px bg-slate-700 mx-1" />

          <button
            onClick={handleSave}
            className="flex items-center gap-1 px-2.5 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono rounded-xs"
          >
            <Save className="w-3.5 h-3.5 text-cyan-400" />
            {dirty ? "SAVE*" : "SAVE"}
          </button>

          <button
            onClick={handleValidate}
            className="flex items-center gap-1 px-2.5 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono rounded-xs"
          >
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
            VALIDATE
          </button>

          <button
            onClick={handleResetCode}
            title="Reset Code to Starter Template"
            className="flex items-center gap-1 px-2 py-1 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono rounded-xs text-slate-400 hover:text-orange-300"
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            STARTER
          </button>

          <button
            onClick={handleSubmit}
            disabled={busy}
            className="flex items-center gap-1.5 px-3 py-1 bg-orange-500 hover:bg-orange-400 disabled:opacity-50 text-slate-950 font-mono font-bold text-xs rounded-xs"
          >
            <Upload className="w-3.5 h-3.5" />
            SUBMIT
          </button>
        </div>
      </header>

      {/* Main Studio Flex */}
      <div className="flex-1 flex min-h-0">
        {/* Left: File Explorer */}
        <div className="w-56 shrink-0 min-h-0">
          <FileExplorer
            editingTeam={editingTeam}
            onSwitchTeam={(team) => {
              setEditingTeam(team);
              pushLog(
                `Switched editor to ${
                  team === "team_blue" ? "BLUE TEAM WORKSPACE" : "RED TEAM WORKSPACE"
                }.`
              );
            }}
            files={files}
            activeFile={activeFile}
            onSelectFile={setActiveFile}
            submissions={submissions}
            onLoadSnapshot={(snap) => {
              setWorkspaces((prev) => ({ ...prev, [editingTeam]: snap }));
              setDirtyByTeam((prev) => ({ ...prev, [editingTeam]: true }));
              pushLog(
                `Loaded submission snapshot into ${
                  editingTeam === "team_blue" ? "Blue" : "Red"
                } editor.`
              );
            }}
          />
        </div>

        {/* Resizable Split: Monaco Editor + 3D Arena */}
        <div ref={splitContainerRef} className="flex-1 flex min-w-0 min-h-0">
          {/* Center: Monaco Editor */}
          <div
            style={isEditorFullscreen ? undefined : { width: `${editorWidthPct}%` }}
            className={
              isEditorFullscreen
                ? "fixed inset-0 z-50 flex flex-col bg-[#060A13]"
                : `flex flex-col min-w-[240px] min-h-0 ${isDraggingSplit ? "pointer-events-none select-none" : ""}`
            }
          >
          <div className="px-3 py-1.5 bg-[#060A13] border-b border-slate-800/80 flex items-center justify-between text-xs font-mono-tech">
            <div className="flex items-center gap-2">
              <span
                className={`px-1.5 py-0.5 text-[10px] font-bold rounded border ${
                  editingTeam === "team_blue"
                    ? "bg-cyan-500/15 text-cyan-300 border-cyan-500/40"
                    : "bg-orange-500/15 text-orange-300 border-orange-500/40"
                }`}
              >
                {editingTeam === "team_blue" ? "BLUE TEAM" : "RED TEAM"}
              </span>
              <span className="text-slate-200">{activeFile}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[11px] text-slate-500">
                {activeFile.endsWith(".md") ? "Markdown" : "Python 3.11 // TeamAgent SDK"}
              </span>
              <button
                onClick={() => setIsEditorFullscreen((v) => !v)}
                className="px-2 py-0.5 bg-slate-800 hover:bg-cyan-500/20 border border-slate-700 hover:border-cyan-500/40 text-cyan-300 rounded text-[10px] font-mono cursor-pointer"
              >
                {isEditorFullscreen ? "✕ EXIT" : "FULL"}
              </button>
            </div>
          </div>
          <div className="flex-1 min-h-0">
            <Editor
              height="100%"
              theme="vs-dark"
              language={activeFile.endsWith(".md") ? "markdown" : "python"}
              value={files[activeFile] ?? ""}
              onChange={(val) => {
                setWorkspaces((prev) => ({
                  ...prev,
                  [editingTeam]: { ...prev[editingTeam], [activeFile]: val ?? "" },
                }));
                setDirtyByTeam((prev) => ({ ...prev, [editingTeam]: true }));
              }}
              options={{
                fontSize: 13,
                minimap: { enabled: false },
                scrollBeyondLastLine: false,
                automaticLayout: true,
                tabSize: 4,
              }}
            />
          </div>
          </div>

          {/* Draggable Divider */}
          <div
            onMouseDown={(e) => {
              e.preventDefault();
              const container = splitContainerRef.current;
              if (!container) return;
              setIsDraggingSplit(true);
              const onMove = (ev: MouseEvent) => {
                const rect = container.getBoundingClientRect();
                const pct = ((ev.clientX - rect.left) / rect.width) * 100;
                setEditorWidthPct(Math.max(20, Math.min(78, pct)));
              };
              const onUp = () => {
                setIsDraggingSplit(false);
                window.removeEventListener("mousemove", onMove);
                window.removeEventListener("mouseup", onUp);
              };
              window.addEventListener("mousemove", onMove);
              window.addEventListener("mouseup", onUp);
            }}
            title="Drag to resize"
            className="w-2 shrink-0 cursor-col-resize bg-slate-800/90 hover:bg-cyan-400/80 active:bg-cyan-400 transition-colors"
          />

          {/* Right: Broadcast HUD + 3D Arena + Console */}
          <div className={`flex-1 flex flex-col min-w-[260px] min-h-0 bg-[#04070D] ${isDraggingSplit ? "pointer-events-none select-none" : ""}`}>
          <div className="shrink-0">
            <TeamHud
              mapDef={selectedMap}
              matchState={matchState}
              onFocusBot={(botId) =>
                setFocusBotRequest((prev) => ({ botId, seq: (prev?.seq ?? 0) + 1 }))
              }
            />
          </div>
          <div className="flex-1 min-h-0">
            <ThreeArena
              mapDef={selectedMap}
              matchState={matchState}
              showVision={showVision}
              focusBotRequest={focusBotRequest}
            />
          </div>
          <div className="h-48 shrink-0">
            <BottomPanel
              matchState={matchState}
              systemLogs={systemLogs}
              onRunAgain={handleRunTest}
            />
          </div>
        </div>
        </div>
      </div>

      {/* Organizer Movement Rules Modal */}
      <MovementRulesModal
        open={showMoveRulesModal}
        onClose={() => setShowMoveRulesModal(false)}
        rules={movementRules}
        onChange={setMovementRules}
      />

      {/* Pre-Match Astra Arsenal Selector */}
      <AstraSelectorModal
        open={showAstraModal}
        onClose={() => setShowAstraModal(false)}
        astras={astras}
        blueAstra={blueAstra}
        redAstra={redAstra}
        onSelectBlue={setBlueAstra}
        onSelectRed={setRedAstra}
      />

      {/* Strategy Testing Lab Modal */}
      <TestingLabModal
        open={showTestingLab}
        onClose={() => setShowTestingLab(false)}
        maps={maps}
        opponents={opponents}
        blueSubmissions={submissionsByTeam.team_blue}
        redSubmissions={submissionsByTeam.team_red}
        blueWorkspace={workspaces.team_blue}
        redWorkspace={workspaces.team_red}
        defaultMapId={selectedMapId}
        defaultOpponentId={selectedOpponentId}
      />

      {/* Map Preview Modal */}
      {showMapModal && selectedMap && (
        <div
          className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4"
          onClick={() => setShowMapModal(false)}
        >
          <div
            className="bg-[#0F141B] border border-slate-700 rounded-xs max-w-2xl w-full p-4 space-y-3"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <div>
                <h3 className="text-base font-bold font-mono text-cyan-300">
                  {selectedMap.name} // {selectedMap.width}x{selectedMap.height}
                </h3>
                <p className="text-xs text-slate-400">
                  Difficulty: {selectedMap.difficulty}
                </p>
              </div>
              <button
                onClick={() => setShowMapModal(false)}
                className="px-2.5 py-1 text-xs font-mono bg-slate-800 hover:bg-slate-700 rounded-xs"
              >
                CLOSE
              </button>
            </div>
            <MapPreview map={selectedMap} />
            <p className="text-xs text-slate-300">{selectedMap.description}</p>
            <p className="text-xs font-mono text-orange-300">
              TACTICAL NOTE: {selectedMap.tactical_notes}
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

