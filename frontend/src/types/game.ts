export type TeamId = "blue" | "red";

export type BotVariant = "bot_alpha" | "bot_beta" | "bot_gamma" | "bot_delta";

export interface ObstacleDef {
  id: string;
  type: "wall" | "pillar" | "crate" | "rock" | "ruin";
  x: number;
  y: number;
  width: number;
  height: number;
  blocks_movement: boolean;
  blocks_vision: boolean;
}

export interface TerrainPatch {
  x: number;
  y: number;
  w: number;
  h: number;
  type: string;
}

export interface MapDefinition {
  id: string;
  name: string;
  width: number;
  height: number;
  difficulty: string;
  description: string;
  tactical_notes: string;
  terrain: {
    base: string;
    patches: TerrainPatch[];
  };
  obstacles: ObstacleDef[];
  spawns: {
    blue: [number, number][];
    red: [number, number][];
  };
}

export interface BotState {
  id: string;
  name: string;
  team: TeamId;
  variant: BotVariant;
  x: number;
  y: number;
  facing: number;
  hp: number;
  max_hp: number;
  energy: number;
  max_energy: number;
  alive: boolean;
  defending: boolean;
  slowed_ticks: number;
  immobilized_ticks?: number;
  sleep_ticks?: number;
  shield_hp?: number;
  shield_ticks?: number;
  attack_cooldown: number;
  astra_available: boolean;
  astra_used?: string | null;
  astra_cooldowns: Record<string, number>;
  damage_dealt: number;
  damage_received: number;
  actions_executed: number;
  invalid_actions: number;
  astras_used: number;
  last_action: string;
}

export interface ActiveZone {
  id: string;
  kind: "fire" | "water";
  astra: string;
  owner_team: TeamId;
  tiles: [number, number][];
  remaining_ticks: number;
  damage_per_tick: number;
}

export interface CombatEvent {
  tick: number;
  type: string;
  event_code?: string | null;
  severity?: "low" | "normal" | "major" | "critical";
  actor_id?: string | null;
  target_id?: string | null;
  from_pos?: [number, number] | null;
  to_pos?: [number, number] | null;
  astra_name?: string | null;
  damage: number;
  message: string;
}

export interface MatchStats {
  winner: "blue" | "red" | "draw" | null;
  loser: "blue" | "red" | null;
  reason: string;
  duration_ticks: number;
  blue_remaining_hp: number;
  red_remaining_hp: number;
  blue_damage_dealt: number;
  red_damage_dealt: number;
  bots: BotState[];
}

export interface EarthWall {
  id: string;
  owner_team: TeamId;
  tiles: [number, number][];
  hp: number;
  max_hp: number;
  remaining_ticks: number;
}

export interface PendingExplosion {
  id: string;
  astra: string;
  owner_team: TeamId;
  caster_id: string;
  center: [number, number];
  tiles: [number, number][];
  countdown: number;
  damage: number;
}

export interface IllusionDecoy {
  id: string;
  owner_id: string;
  owner_team: TeamId;
  variant: BotVariant;
  x: number;
  y: number;
  facing: number;
  remaining_ticks: number;
  expires_at_ms: number;
}

export interface MovementRulesConfig {
  base_move_range: number;
  slowed_move_range: number;
  distance_metric: "chebyshev" | "manhattan";
  allow_occupied_tile: boolean;
  enforce_status_restrictions: boolean;
}

export interface AstraDefinition {
  id: string;
  name: string;
  display_name: string;
  description: string;
  icon: string;
  energy_cost: number;
  range: number;
  target_type: "tile" | "self" | "enemy_or_tile";
  target_restrictions: string;
  area_of_effect: string;
  radius: number;
  duration_ticks: number;
  duration_seconds?: number | null;
  cooldown: number;
  burst_damage: number;
  dot_damage: number;
  shield_strength: number;
  push_distance: number;
  wall_hp: number;
  status_effect?: string | null;
  terrain_interaction: string;
  special_rules: string;
  vfx: string;
  available: boolean;
}

export interface MatchState {
  match_id: string;
  map_id: string;
  opponent_id: string;
  seed?: number | null;
  equipped_astras?: Record<string, string>;
  status: "pending" | "running" | "paused" | "completed" | "stopped" | "error";
  tick: number;
  max_ticks: number;
  speed: number;
  bots: BotState[];
  visible_enemy_ids?: string[];
  active_zones: ActiveZone[];
  earth_walls?: EarthWall[];
  pending_explosions?: PendingExplosion[];
  decoys?: IllusionDecoy[];
  events: CombatEvent[];
  logs: string[];
  errors: string[];
  results: MatchStats | null;
}

export interface OpponentInfo {
  id: string;
  name: string;
  difficulty: string;
  description: string;
}

export interface SubmissionRecord {
  submission_id: string;
  team_id: string;
  version: number;
  code_snapshot: Record<string, string>;
  validation_status: string;
  validation_report: string;
  lifecycle_status?: string;
  is_locked?: boolean;
  created_at: string;
}

export interface BatchBotSummary {
  id: string;
  team: TeamId;
  hp: number;
  alive: boolean;
  damage_dealt: number;
  damage_received: number;
  actions_executed: number;
  invalid_actions: number;
  astras_used: number;
  astra_used?: string | null;
  last_action: string;
}

export interface BatchMatchResult {
  match_index: number;
  seed: number;
  winner: "blue" | "red" | "draw" | null;
  duration_ticks: number;
  blue_hp: number;
  red_hp: number;
  blue_damage_dealt: number;
  red_damage_dealt: number;
  blue_astras_used: number;
  red_astras_used: number;
  bots: BatchBotSummary[];
  error?: string | null;
}

export interface BatchSummary {
  total: number;
  wins: number;
  losses: number;
  draws: number;
  win_rate: number;
  avg_duration_ticks: number;
  avg_blue_hp?: number;
  avg_red_hp?: number;
  total_blue_damage?: number;
  total_red_damage?: number;
  total_blue_astras?: number;
  total_red_astras?: number;
  blue_survival_rate?: number;
  error?: string;
}

export interface BatchMatchResponse {
  batch_id: string;
  team_id: string;
  opponent_id: string;
  map_id: string;
  num_matches: number;
  status: "running" | "completed" | "error";
  completed: number;
  results: BatchMatchResult[];
  summary: BatchSummary;
}

export interface TeamStats {
  team_id: string;
  total_matches: number;
  wins: number;
  losses: number;
  draws: number;
  win_rate: number;
  avg_duration_ticks: number;
  avg_remaining_hp: number;
  total_damage_dealt: number;
  total_damage_received: number;
  total_astras_used: number;
  total_eliminations: number;
  total_deaths: number;
}

// ---------------------------------------------------------------------------
// Authentication & User Profile
// ---------------------------------------------------------------------------

export interface UserStats {
  wins: number;
  losses: number;
  draws: number;
  total_matches: number;
  rating: number;
}

export interface UserProfile {
  user_id: string;
  username: string;
  team_name: string;
  callsign: string;
  avatar: string;
  role: "player" | "admin" | string;
  status: "active" | "disqualified" | "suspended" | string;
  submission_locked: boolean;
  locked_submission_id?: string | null;
  allotted_astra: string;
  allotment_method: string;
  title: string;
  stats: UserStats;
  created_at: string;
  token?: string;
}

export interface AuthResponse {
  success: boolean;
  token: string;
  user: UserProfile;
  message: string;
}

// ---------------------------------------------------------------------------
// Astra Allotment: Quiz & Wheel
// ---------------------------------------------------------------------------

export interface QuizOption {
  id: string;
  text: string;
  affinity: string;
}

export interface QuizQuestion {
  id: string;
  prompt: string;
  options: QuizOption[];
}

export interface AstraAllotmentResult {
  astra: string;
  name: string;
  sanskrit_name: string;
  element: string;
  affinity_title: string;
  description: string;
  tactical_role: string;
  method: string;
  allotted_at: string;
}

// ---------------------------------------------------------------------------
// Player-to-Player (PvP) Rooms
// ---------------------------------------------------------------------------

export interface PvPRoomInfo {
  room_code: string;
  host_user_id: string;
  host_username: string;
  host_team_name: string;
  host_astra: string;
  guest_user_id?: string | null;
  guest_username?: string | null;
  guest_team_name?: string | null;
  guest_astra?: string | null;
  map_id: string;
  status: "waiting" | "ready" | "running" | "completed" | "cancelled";
  match_id?: string | null;
  winner?: string | null;
  created_at: string;
  updated_at: string;
}

// ---------------------------------------------------------------------------
// Event Config, Admin Operations, Tournaments & Participant Hub
// ---------------------------------------------------------------------------

export interface EventConfig {
  event_name: string;
  registration_open: boolean;
  submissions_locked: boolean;
  match_creation_paused: boolean;
  tournament_format: string;
  max_players: number;
  announcement: string;
  updated_at: string;
}

export interface ManagedMatchRecord {
  match_id: string;
  match_type: string;
  status: string;
  blue_user_id: string;
  blue_username: string;
  blue_team_name: string;
  red_user_id: string;
  red_username: string;
  red_team_name: string;
  map_id: string;
  blue_astra: string;
  red_astra: string;
  winner?: string | null;
  reason?: string | null;
  duration_ticks: number;
  tournament_id?: string | null;
  fixture_id?: string | null;
  created_at: string;
  completed_at?: string | null;
}

export interface AdminAuditLogEntry {
  log_id: string;
  actor_user_id: string;
  actor_username: string;
  action: string;
  target_type: string;
  target_id: string;
  reason: string;
  outcome: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface TournamentFixture {
  fixture_id: string;
  tournament_id: string;
  round_number: number;
  match_index: number;
  blue_user_id?: string | null;
  blue_username?: string | null;
  blue_team_name?: string | null;
  red_user_id?: string | null;
  red_username?: string | null;
  red_team_name?: string | null;
  status: string;
  match_id?: string | null;
  winner_user_id?: string | null;
  winner_side?: string | null;
  resolution_note?: string | null;
}

export interface TournamentResponse {
  tournament_id: string;
  name: string;
  map_id: string;
  format: string;
  status: string;
  champion_user_id?: string | null;
  champion_username?: string | null;
  champion_team_name?: string | null;
  fixtures: TournamentFixture[];
  created_at: string;
}

export interface NotificationRecord {
  notification_id: string;
  user_id: string;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface AdminSubmissionSummary {
  submission_id: string;
  team_id: string;
  version: number;
  validation_status: string;
  validation_report: string;
  lifecycle_status: string;
  is_locked: boolean;
  created_at: string;
  username?: string | null;
  team_name?: string | null;
}


