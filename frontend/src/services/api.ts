import {
  AstraDefinition,
  BatchMatchResponse,
  MapDefinition,
  MatchState,
  MovementRulesConfig,
  OpponentInfo,
  SubmissionRecord,
  TeamStats,
} from "../types/game";

const DEFAULT_TEAM_ID = "team_blue";

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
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

