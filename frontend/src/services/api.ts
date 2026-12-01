import {
  AdminAuditLogEntry,
  AdminSubmissionSummary,
  AstraAllotmentResult,
  AstraDefinition,
  AuthResponse,
  BatchMatchResponse,
  EventConfig,
  ManagedMatchRecord,
  MapDefinition,
  MatchState,
  MovementRulesConfig,
  NotificationRecord,
  OpponentInfo,
  PvPRoomInfo,
  QuizQuestion,
  SubmissionRecord,
  TeamStats,
  TournamentResponse,
  UserProfile,
} from "../types/game";

const DEFAULT_TEAM_ID = "team_blue";
const TOKEN_KEY = "agent_wars_auth_token";

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const resp = await fetch(url, {
    ...init,
    headers,
  });
  if (!resp.ok) {
    const text = await resp.text();
    try {
      const parsed = JSON.parse(text);
      if (parsed?.detail) {
        const msg =
          typeof parsed.detail === "string"
            ? parsed.detail
            : JSON.stringify(parsed.detail);
        throw new Error(msg);
      }
    } catch (e) {
      if (e instanceof Error && e.message !== text && text.startsWith("{")) {
        throw e;
      }
    }
    throw new Error(text || `HTTP ${resp.status}`);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  teamId: DEFAULT_TEAM_ID,

  listMaps: () => jsonFetch<MapDefinition[]>("/api/maps"),

  listOpponents: () => jsonFetch<OpponentInfo[]>("/api/opponents"),

  listAstras: () => jsonFetch<AstraDefinition[]>("/api/astras"),

  getWorkspace: (teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<{ team_id: string; files: Record<string, string> }>(
      `/api/workspace/${teamId}`
    ),

  saveWorkspace: (files: Record<string, string>, teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<{ team_id: string; files: Record<string, string>; saved: boolean }>(
      "/api/workspace",
      {
        method: "PUT",
        body: JSON.stringify({ team_id: teamId, files }),
      }
    ),

  resetWorkspace: (teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<{ team_id: string; files: Record<string, string>; reset: boolean }>(
      `/api/workspace/${teamId}/reset`,
      { method: "POST" }
    ),

  validateAgent: (files: Record<string, string>, teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<{ valid: boolean; errors: string[] }>("/api/agent/validate", {
      method: "POST",
      body: JSON.stringify({ team_id: teamId, files }),
    }),

  startMatch: (params: {
    map_id: string;
    opponent_id: string;
    speed: number;
    seed?: number;
    blue_astra?: string;
    red_astra?: string;
    movement_rules?: MovementRulesConfig;
    files: Record<string, string>;
    team_id?: string;
    red_team_id?: string;
    red_files?: Record<string, string>;
  }) =>
    jsonFetch<MatchState>("/api/matches", {
      method: "POST",
      body: JSON.stringify({
        team_id: params.team_id ?? DEFAULT_TEAM_ID,
        red_team_id: params.red_team_id ?? "team_red",
        map_id: params.map_id,
        opponent_id: params.opponent_id,
        speed: params.speed,
        seed: params.seed,
        blue_astra: params.blue_astra ?? "agneyastra",
        red_astra: params.red_astra ?? "agneyastra",
        movement_rules: params.movement_rules,
        files: params.files,
        red_files: params.red_files,
      }),
    }),

  controlMatch: (matchId: string, action: string, speed?: number) =>
    jsonFetch<MatchState>(`/api/matches/${matchId}/control`, {
      method: "POST",
      body: JSON.stringify({ action, speed }),
    }),

  submitAgent: (files: Record<string, string>, teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<SubmissionRecord>("/api/submissions", {
      method: "POST",
      body: JSON.stringify({ team_id: teamId, files }),
    }),

  listSubmissions: (teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<SubmissionRecord[]>(`/api/submissions/${teamId}`),

  startBatch: (params: {
    team_id?: string;
    red_team_id?: string;
    opponent_id: string;
    map_id: string;
    num_matches: number;
    seed_start?: number;
    blue_astra?: string;
    red_astra?: string;
    blue_submission_id?: string;
    red_submission_id?: string;
    files?: Record<string, string>;
    red_files?: Record<string, string>;
  }) =>
    jsonFetch<BatchMatchResponse>("/api/batch-matches", {
      method: "POST",
      body: JSON.stringify({
        team_id: params.team_id ?? DEFAULT_TEAM_ID,
        red_team_id: params.red_team_id ?? "team_red",
        opponent_id: params.opponent_id,
        map_id: params.map_id,
        num_matches: params.num_matches,
        seed_start: params.seed_start,
        blue_astra: params.blue_astra ?? "agneyastra",
        red_astra: params.red_astra ?? "agneyastra",
        blue_submission_id: params.blue_submission_id,
        red_submission_id: params.red_submission_id,
        files: params.files,
        red_files: params.red_files,
      }),
    }),

  getBatch: (batchId: string) =>
    jsonFetch<BatchMatchResponse>(`/api/batch-matches/${batchId}`),

  getTeamStats: (teamId = DEFAULT_TEAM_ID) =>
    jsonFetch<TeamStats>(`/api/stats/${teamId}`),

  // --- Auth & User Profile ---
  register: (payload: {
    username: string;
    password: string;
    team_name: string;
    callsign?: string;
  }) =>
    jsonFetch<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }).then((res) => {
      if (res.token) setAuthToken(res.token);
      return res;
    }),

  login: (payload: { username: string; password: string }) =>
    jsonFetch<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }).then((res) => {
      if (res.token) setAuthToken(res.token);
      return res;
    }),

  getMe: () => jsonFetch<UserProfile>("/api/auth/me"),

  logout: () =>
    jsonFetch<{ success: boolean; message: string }>("/api/auth/logout", {
      method: "POST",
    }).finally(() => {
      setAuthToken(null);
    }),

  listPlayers: () => jsonFetch<UserProfile[]>("/api/auth/users"),

  // --- Astra Allotment (Quiz & Wheel) ---
  getQuizQuestions: () =>
    jsonFetch<{ questions: QuizQuestion[]; total: number }>(
      "/api/player/quiz-questions"
    ),

  allotAstra: (payload: {
    method: "quiz" | "random";
    selected_astra?: string;
    quiz_answers?: Record<string, string>;
  }) =>
    jsonFetch<AstraAllotmentResult>("/api/player/allot-astra", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getAllotmentInfo: (astraId: string) =>
    jsonFetch<Record<string, unknown>>(`/api/player/allotment-info/${astraId}`),

  // --- Player-to-Player (PvP) Matchmaking ---
  createPvPRoom: (payload: {
    map_id: string;
    astra?: string;
    files?: Record<string, string>;
  }) =>
    jsonFetch<PvPRoomInfo>("/api/pvp/rooms/create", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listPvPRooms: () => jsonFetch<PvPRoomInfo[]>("/api/pvp/rooms"),

  getPvPRoom: (roomCode: string) =>
    jsonFetch<PvPRoomInfo>(`/api/pvp/rooms/${roomCode}`),

  joinPvPRoom: (payload: {
    room_code: string;
    astra?: string;
    files?: Record<string, string>;
  }) =>
    jsonFetch<PvPRoomInfo>(`/api/pvp/rooms/${payload.room_code}/join`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  startPvPMatch: (roomCode: string) =>
    jsonFetch<MatchState>(`/api/pvp/rooms/${roomCode}/start`, {
      method: "POST",
    }),

  getMatch: (matchId: string) => jsonFetch<MatchState>(`/api/matches/${matchId}`),

  // --- Public Event, Leaderboard, Spectator & Docs (WS-05, WS-06, WS-07, WS-08) ---
  getPublicEventInfo: () => jsonFetch<EventConfig>("/api/event/public-info"),

  getLeaderboard: () => jsonFetch<UserProfile[]>("/api/leaderboard"),

  listTournaments: () => jsonFetch<TournamentResponse[]>("/api/tournaments"),

  getTournament: (tournamentId: string) =>
    jsonFetch<TournamentResponse>(`/api/tournaments/${tournamentId}`),

  getParticipantDashboard: () =>
    jsonFetch<{
      profile: UserProfile;
      event_config: EventConfig;
      submissions: SubmissionRecord[];
      matches: ManagedMatchRecord[];
      upcoming_fixtures: Array<{
        tournament_name: string;
        round_number: number;
        status: string;
        opponent_username?: string | null;
        match_id?: string | null;
      }>;
      notifications: NotificationRecord[];
    }>("/api/participant/dashboard"),

  listSpectatorMatches: () =>
    jsonFetch<ManagedMatchRecord[]>("/api/spectator/matches"),

  getEventGuide: () =>
    jsonFetch<{
      version: string;
      bot_api: Record<string, unknown>;
      policies: Record<string, unknown>;
      organizer_runbook: string[];
    }>("/api/docs/event-guide"),

  // --- Organizer / Admin Command Center (WS-04, WS-05) ---
  getAdminOverview: () =>
    jsonFetch<{
      event_config: EventConfig;
      health: { backend: boolean; database: boolean; agent_runtime: boolean };
      counts: Record<string, number>;
    }>("/api/admin/overview"),

  updateEventConfig: (payload: Partial<EventConfig> & { reason?: string }) =>
    jsonFetch<EventConfig>("/api/admin/event-config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  adminListUsers: () => jsonFetch<UserProfile[]>("/api/admin/users"),

  adminUpdateUserStatus: (
    userId: string,
    payload: { status?: string; role?: string; submission_locked?: boolean; reason: string }
  ) =>
    jsonFetch<UserProfile>(`/api/admin/users/${userId}/status`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  adminListSubmissions: () =>
    jsonFetch<AdminSubmissionSummary[]>("/api/admin/submissions"),

  adminGetSubmission: (submissionId: string) =>
    jsonFetch<SubmissionRecord>(`/api/admin/submissions/${submissionId}`),

  adminReviewSubmission: (
    submissionId: string,
    payload: { lifecycle_status: "APPROVED" | "REJECTED" | "LOCKED"; notes?: string; reason?: string }
  ) =>
    jsonFetch<SubmissionRecord>(`/api/admin/submissions/${submissionId}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  adminLockAllSubmissions: () =>
    jsonFetch<{ locked_players: number; submissions_locked: boolean }>(
      "/api/admin/submissions/lock-all",
      { method: "POST" }
    ),

  adminArrangeMatch: (payload: {
    blue_user_id: string;
    red_user_id: string;
    map_id: string;
    blue_astra?: string;
    red_astra?: string;
    use_locked_submissions?: boolean;
    speed?: number;
    seed?: number;
    match_type?: string;
    reason?: string;
  }) =>
    jsonFetch<ManagedMatchRecord>("/api/admin/matches/arrange", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  adminListMatches: (status?: string) =>
    jsonFetch<ManagedMatchRecord[]>(
      status ? `/api/admin/matches?status=${encodeURIComponent(status)}` : "/api/admin/matches"
    ),

  adminMatchAction: (
    matchId: string,
    payload: { action: string; winner?: string; reason: string }
  ) =>
    jsonFetch<ManagedMatchRecord>(`/api/admin/matches/${matchId}/action`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  adminListAuditLogs: () =>
    jsonFetch<AdminAuditLogEntry[]>("/api/admin/audit-logs"),

  adminCreateTournament: (payload: {
    name: string;
    map_id: string;
    format?: string;
    participant_user_ids?: string[];
  }) =>
    jsonFetch<TournamentResponse>("/api/admin/tournaments/create", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  adminStartTournamentFixture: (tournamentId: string, fixtureId: string) =>
    jsonFetch<ManagedMatchRecord>(
      `/api/admin/tournaments/${tournamentId}/fixtures/${fixtureId}/start`,
      { method: "POST" }
    ),

  adminResolveTournamentFixture: (
    tournamentId: string,
    fixtureId: string,
    payload: { winner_user_id: string; reason: string }
  ) =>
    jsonFetch<TournamentResponse>(
      `/api/admin/tournaments/${tournamentId}/fixtures/${fixtureId}/resolve`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  connectMatchWs: (
    matchId: string,
    onState: (state: MatchState) => void,
    onClose?: () => void
  ): WebSocket => {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/matches/${matchId}`);
    ws.onmessage = (evt) => {
      try {
        const state = JSON.parse(evt.data) as MatchState;
        onState(state);
      } catch {
        // Ignore malformed frames
      }
    };
    ws.onclose = () => onClose?.();
    return ws;
  },
};

