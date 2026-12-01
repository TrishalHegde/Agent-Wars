import React, { useEffect, useState } from "react";
import {
  Code2,
  Cpu,
  Play,
  Shield,
  Sparkles,
  Swords,
  User,
  LogOut,
  RotateCw,
  Zap,
  Target,
  ChevronRight,
  Crosshair,
  Flame,
  Trophy,
  ShieldAlert,
  BookOpen,
} from "lucide-react";
import { api } from "../services/api";
import { EventConfig, MapDefinition, UserProfile } from "../types/game";
import { MapPreview } from "../components/MapPreview";

interface LandingPageProps {
  onOpenStudio: (mapId?: string) => void;
  user: UserProfile | null;
  onOpenAuth: (mode?: "login" | "register") => void;
  onLogout: () => void;
  onOpenAstraAllotment: () => void;
  onOpenPvP: () => void;
  onOpenAdmin: () => void;
  onOpenTournaments: (tab?: "brackets" | "leaderboard" | "live") => void;
  onOpenParticipantHub: (tab?: "dashboard" | "docs") => void;
}

const HERO_WARRIORS = [
  {
    id: "bot_alpha",
    codename: "ALPHA // ARJUNA",
    archetype: "Cyber Striker",
    weapon: "Gandiva Plasma Bow",
    team: "BLUE VANGUARD",
    color: "#00F0FF",
    portrait: "/assets/heroes/alpha_striker.jpg",
    sprite: "/assets/bots/bot_alpha/blue.svg",
    stats: { offense: 92, mobility: 78, control: 65 },
    desc: "Precision long-range rail archer. Punishes exposed flanks with high-velocity plasma volleys.",
  },
  {
    id: "bot_beta",
    codename: "BETA // MAYA WEAVER",
    archetype: "Astra Technomancer",
    weapon: "Cosmic Yantra Orb",
    team: "BLUE VANGUARD",
    color: "#38BDF8",
    portrait: "/assets/heroes/beta_weaver.jpg",
    sprite: "/assets/bots/bot_beta/blue.svg",
    stats: { offense: 76, mobility: 72, control: 96 },
    desc: "Tactical divine-weapon specialist. Shapes battlefield zones, shields allies, and disrupts AI targeting.",
  },
  {
    id: "bot_gamma",
    codename: "GAMMA // KARNA",
    archetype: "Solar Enforcer",
    weapon: "Molten Plasma Gada",
    team: "RED LEGION",
    color: "#FF4500",
    portrait: "/assets/heroes/gamma_enforcer.jpg",
    sprite: "/assets/bots/bot_gamma/red.svg",
    stats: { offense: 88, mobility: 60, control: 82 },
    desc: "Heavy frontline solar juggernaut built to absorb fire, hold chokepoints, and crush armor.",
  },
  {
    id: "bot_delta",
    codename: "DELTA // VAYU",
    archetype: "Phantom Recon",
    weapon: "Twin Plasma Chakrams",
    team: "RED LEGION",
    color: "#FB923C",
    portrait: "/assets/heroes/delta_recon.jpg",
    sprite: "/assets/bots/bot_delta/red.svg",
    stats: { offense: 85, mobility: 95, control: 70 },
    desc: "High-speed cyber assassin specializing in flanking maneuvers, fog-of-war ambushes, and rapid finishes.",
  },
];

const TEN_ASTRAS = [
  { id: "agneyastra", name: "Agneyastra", sanskrit: "आग्नेयास्त्र", color: "#FF4500", cost: "35 EN", cd: "4T", role: "3x3 Fire AoE & Burn" },
  { id: "varunastra", name: "Varunastra", sanskrit: "वरुणास्त्र", color: "#00D2FF", cost: "30 EN", cd: "4T", role: "Flood Dousing & Slow" },
  { id: "mohanastra", name: "Mohanastra", sanskrit: "मोहनास्त्र", color: "#D946EF", cost: "40 EN", cd: "5T", role: "2 Decoy Holograms" },
  { id: "vayavyastra", name: "Vayavyastra", sanskrit: "वायव्यास्त्र", color: "#10B981", cost: "35 EN", cd: "4T", role: "3-Tile Push Kinetic" },
  { id: "nagapasha", name: "Nagapasha", sanskrit: "नागपाश", color: "#8B5CF6", cost: "45 EN", cd: "5T", role: "3-Tick Stun Bind" },
  { id: "brahmadanda", name: "Brahmadanda", sanskrit: "ब्रह्मदण्ड", color: "#EAB308", cost: "40 EN", cd: "6T", role: "60 HP Absorb Shield" },
  { id: "manavastra", name: "Manavastra", sanskrit: "मानवास्त्र", color: "#EC4899", cost: "40 EN", cd: "5T", role: "4-Tile Quantum Warp" },
  { id: "bhaumastra", name: "Bhaumastra", sanskrit: "भौमास्त्र", color: "#B45309", cost: "35 EN", cd: "5T", role: "Earth Wall Barrier" },
  { id: "praswapastra", name: "Praswapastra", sanskrit: "प्रस्वापास्त्र", color: "#6366F1", cost: "40 EN", cd: "6T", role: "3-Tick Sleep Stun" },
  { id: "brahmastra", name: "Brahmastra", sanskrit: "ब्रह्मास्त्र", color: "#EF4444", cost: "70 EN", cd: "8T", role: "Cosmic Quadrant Nuke" },
];

export const LandingPage: React.FC<LandingPageProps> = ({
  onOpenStudio,
  user,
  onOpenAuth,
  onLogout,
  onOpenAstraAllotment,
  onOpenPvP,
  onOpenAdmin,
  onOpenTournaments,
  onOpenParticipantHub,
}) => {
  const [maps, setMaps] = useState<MapDefinition[]>([]);
  const [selectedHeroIdx, setSelectedHeroIdx] = useState(0);
  const [eventCfg, setEventCfg] = useState<EventConfig | null>(null);

  useEffect(() => {
    api.listMaps().then(setMaps).catch(() => {});
    api.getPublicEventInfo().then(setEventCfg).catch(() => {});
  }, []);

  const activeHero = HERO_WARRIORS[selectedHeroIdx];

  return (
    <div className="min-h-screen bg-[#04070D] text-slate-100 bg-cyber-grid relative selection:bg-cyan-400 selection:text-slate-950">
      {/* Floating Glass Top Navigation */}
      <nav className="border-b border-cyan-500/20 bg-[#04070D]/85 backdrop-blur-xl sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded bg-gradient-to-br from-cyan-400 to-blue-600 flex items-center justify-center shadow-[0_0_15px_rgba(0,240,255,0.4)]">
              <Crosshair className="w-4 h-4 text-slate-950" />
            </div>
            <div>
              <div className="font-display font-extrabold tracking-widest text-base leading-none">
                AGENT<span className="text-cyan-400">WARS</span>
              </div>
              <div className="text-[9px] font-mono-tech text-amber-400/90 tracking-[0.25em] mt-0.5">
                KURUKSHETRA PROTOCOL
              </div>
            </div>
          </div>

          <div className="hidden lg:flex items-center gap-5 text-xs font-tactical font-semibold tracking-wider uppercase">
            <a href="#heroes" className="text-slate-300 hover:text-cyan-300 transition">
              WARRIORS
            </a>
            <a href="#astras" className="text-slate-300 hover:text-amber-300 transition">
              10 ASTRAS
            </a>
            <a href="#maps" className="text-slate-300 hover:text-cyan-300 transition">
              ARENAS
            </a>
            <button
              onClick={() => onOpenTournaments("brackets")}
              className="text-slate-300 hover:text-cyan-300 transition flex items-center gap-1"
            >
              <Trophy className="w-3.5 h-3.5 text-amber-400" />
              BRACKETS
            </button>
            <button
              onClick={() => onOpenParticipantHub("docs")}
              className="text-slate-300 hover:text-cyan-300 transition flex items-center gap-1"
            >
              <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
              DOCS &amp; HUB
            </button>
          </div>

          <div className="flex items-center gap-2 text-xs font-mono-tech">
            {user?.role === "admin" && (
              <button
                onClick={onOpenAdmin}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-display font-extrabold text-[11px] rounded shadow-[0_0_18px_rgba(245,158,11,0.4)] transition"
              >
                <ShieldAlert className="w-3.5 h-3.5" />
                ADMIN HQ
              </button>
            )}

            <button
              onClick={() => onOpenTournaments("live")}
              className="lg:hidden flex items-center gap-1 px-2.5 py-1.5 bg-slate-900 border border-slate-700 text-slate-200 rounded"
            >
              <Trophy className="w-3.5 h-3.5 text-amber-400" />
            </button>

            <button
              onClick={onOpenAstraAllotment}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-400/40 text-amber-300 rounded transition font-semibold"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">ASTRA</span>
            </button>

            <button
              onClick={onOpenPvP}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-400/40 text-cyan-300 rounded transition font-semibold"
            >
              <Swords className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">1v1 PVP</span>
            </button>

            <button
              onClick={() => onOpenStudio()}
              className="flex items-center gap-1.5 px-3.5 py-1.5 bg-gradient-to-r from-cyan-400 to-blue-500 hover:from-cyan-300 hover:to-blue-400 text-slate-950 font-display font-bold text-[11px] tracking-wider rounded shadow-[0_0_20px_rgba(0,240,255,0.3)] transition"
            >
              <Code2 className="w-3.5 h-3.5" />
              STUDIO
            </button>

            {user ? (
              <div className="flex items-center gap-2 pl-2 border-l border-slate-800">
                <button
                  onClick={() => onOpenParticipantHub("dashboard")}
                  title="Open Participant Dashboard"
                  className="text-right hover:opacity-85 transition"
                >
                  <div className="text-[11px] font-bold text-slate-100 flex items-center justify-end gap-1">
                    <User className="w-3 h-3 text-cyan-400" />
                    {user.username}
                  </div>
                  <div className="text-[10px] text-amber-300 font-bold uppercase tracking-wider">
                    {user.role === "admin" ? "ORGANIZER" : user.allotted_astra}
                  </div>
                </button>
                <button
                  onClick={onLogout}
                  title="Logout"
                  className="p-1.5 bg-slate-900 hover:bg-red-950/50 hover:text-red-400 border border-slate-800 rounded text-slate-400 transition"
                >
                  <LogOut className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-1.5 pl-2 border-l border-slate-800">
                <button
                  onClick={() => onOpenAuth("login")}
                  className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 rounded transition"
                >
                  LOGIN
                </button>
                <button
                  onClick={() => onOpenAuth("register")}
                  className="px-3 py-1.5 bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-400/60 text-cyan-200 font-bold rounded transition"
                >
                  REGISTER
                </button>
              </div>
            )}
          </div>
        </div>
      </nav>

      {/* Live Organizer Event Banner */}
      {eventCfg?.announcement && (
        <div className="bg-gradient-to-r from-cyan-950/80 via-[#0A1324] to-amber-950/60 border-b border-cyan-500/25 px-6 py-2">
          <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono-tech">
            <div className="flex items-center gap-2 text-cyan-100">
              <span className="px-1.5 py-0.5 rounded bg-amber-500/20 border border-amber-400/40 text-amber-300 font-bold uppercase text-[9px]">
                {eventCfg.event_name}
              </span>
              <span>{eventCfg.announcement}</span>
            </div>
            <div className="flex items-center gap-3 text-[10px]">
              <span className={eventCfg.submissions_locked ? "text-amber-300" : "text-emerald-300"}>
                SUBMISSIONS: {eventCfg.submissions_locked ? "LOCKED" : "OPEN"}
              </span>
              <button
                onClick={() => onOpenTournaments("leaderboard")}
                className="text-cyan-300 hover:underline font-bold"
              >
                VIEW STANDINGS →
              </button>
            </div>
          </div>
        </div>
      )}

      {/* CINEMATIC HERO SECTION */}
      <section className="relative overflow-hidden border-b border-cyan-500/20">
        {/* Background Key Art with Gradient Scrim */}
        <div className="absolute inset-0 pointer-events-none">
          <img
            src="/assets/heroes/arena_banner.jpg"
            alt="Agent Wars Key Art"
            className="w-full h-full object-cover opacity-35 scale-105"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#04070D] via-[#04070D]/85 to-[#04070D]/60" />
          <div className="absolute inset-0 bg-gradient-to-t from-[#04070D] via-transparent to-[#04070D]/80" />
        </div>

        {/* Rotating Sacred Cyber Mandala Watermark */}
        <div className="pointer-events-none absolute -right-32 -top-32 w-[560px] h-[560px] opacity-15 animate-slow-spin">
          <svg viewBox="0 0 200 200" className="w-full h-full stroke-cyan-400 fill-none">
            <circle cx="100" cy="100" r="92" strokeWidth="0.6" strokeDasharray="4 4" />
            <circle cx="100" cy="100" r="70" strokeWidth="0.8" />
            <circle cx="100" cy="100" r="45" strokeWidth="0.6" strokeDasharray="2 3" />
            <polygon points="100,10 178,55 178,145 100,190 22,145 22,55" strokeWidth="0.5" />
            <polygon points="100,190 178,145 178,55 100,10 22,55 22,145" strokeWidth="0.5" />
          </svg>
        </div>

        <div className="relative max-w-7xl mx-auto px-6 py-16 lg:py-20 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 bg-cyan-500/10 border border-cyan-400/40 text-cyan-300 text-xs font-mono-tech rounded-full backdrop-blur-md">
              <Cpu className="w-3.5 h-3.5 animate-pulse" />
              2v2 AUTONOMOUS PYTHON COMBAT // VEDIC CYBERNETIC ARENA
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight text-white leading-[1.08]">
              CODE YOUR WARRIORS. <br />
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 via-sky-300 to-amber-400">
                UNLEASH THE ASTRAS.
              </span>
            </h1>

            <p className="text-slate-300 text-base sm:text-lg max-w-xl leading-relaxed font-tactical font-medium">
              Deploy intelligent Python <code className="text-cyan-300 font-mono-tech text-sm">TeamAgent</code> squads
              onto a real-time tactical battlefield. Discover your destined celestial Astra through the Trial Quiz or
              Divine Wheel, challenge rival commanders in 1v1 PvP, and dominate the arena.
            </p>

            {/* Primary Gaming CTAs */}
            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <button
                onClick={() => onOpenStudio()}
                className="clip-hex-btn flex items-center gap-2.5 px-7 py-3.5 bg-gradient-to-r from-cyan-400 to-blue-500 hover:from-cyan-300 hover:to-blue-400 text-slate-950 font-display font-extrabold text-xs tracking-wider shadow-[0_0_25px_rgba(0,240,255,0.4)] transition"
              >
                <Play className="w-4 h-4 fill-current" />
                ENTER BATTLE STUDIO
              </button>

              <button
                onClick={onOpenAstraAllotment}
                className="clip-hex-btn flex items-center gap-2 px-6 py-3.5 bg-[#0C1322]/90 hover:bg-[#131E35] border border-amber-400/50 text-amber-300 font-display font-bold text-xs tracking-wider backdrop-blur-md transition"
              >
                <Sparkles className="w-4 h-4 text-amber-400" />
                CLAIM YOUR ASTRA
              </button>

              <button
                onClick={onOpenPvP}
                className="flex items-center gap-2 px-5 py-3.5 bg-slate-900/80 hover:bg-slate-800 border border-slate-700 hover:border-cyan-400/50 text-slate-200 font-display font-bold text-xs tracking-wider rounded transition backdrop-blur-md"
              >
                <Swords className="w-4 h-4 text-cyan-400" />
                1v1 PVP MATCH
              </button>
            </div>

            {/* Quick Telemetry Strip */}
            <div className="grid grid-cols-3 gap-3 max-w-lg pt-3">
              <div className="bg-[#080E1A]/90 border border-cyan-500/20 px-3 py-2 rounded">
                <div className="text-[10px] font-mono-tech text-slate-500">UNIT ROSTER</div>
                <div className="font-display text-sm font-bold text-cyan-300">4 HERO CLASSES</div>
              </div>
              <div className="bg-[#080E1A]/90 border border-amber-500/20 px-3 py-2 rounded">
                <div className="text-[10px] font-mono-tech text-slate-500">DIVINE ARSENAL</div>
                <div className="font-display text-sm font-bold text-amber-300">10 ASTRAS</div>
              </div>
              <div className="bg-[#080E1A]/90 border border-emerald-500/20 px-3 py-2 rounded">
                <div className="text-[10px] font-mono-tech text-slate-500">MULTIPLAYER</div>
                <div className="font-display text-sm font-bold text-emerald-300">LIVE 1v1 PVP</div>
              </div>
            </div>
          </div>

          {/* Right: Live Tactical Hologram Arena Module */}
          <div className="lg:col-span-5">
            <div className="clip-cyber bg-[#070C16]/90 backdrop-blur-xl border border-cyan-500/35 p-4 space-y-3 shadow-[0_0_50px_rgba(0,240,255,0.12)]">
              <div className="flex items-center justify-between text-[11px] font-mono-tech border-b border-white/10 pb-2.5">
                <span className="flex items-center gap-2 text-cyan-300 font-bold tracking-wider">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                  TACTICAL FEED // {maps[0]?.name.toUpperCase() ?? "OPEN ARENA"}
                </span>
                <span className="text-emerald-400 font-bold">ENGINE READY</span>
              </div>

              {maps[0] ? (
                <MapPreview map={maps[0]} />
              ) : (
                <div className="h-56 bg-slate-950 border border-slate-800 flex items-center justify-center text-xs font-mono-tech text-slate-500">
                  Establishing Neural Link...
                </div>
              )}

              <div className="flex items-center justify-between pt-1 text-[11px] font-mono-tech text-slate-400">
                <span>FOG OF WAR: 5 TILES + LOS</span>
                <button
                  onClick={() => onOpenStudio(maps[0]?.id)}
                  className="text-cyan-300 hover:text-cyan-200 font-bold flex items-center gap-1"
                >
                  DEPLOY NOW <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* REAL IN-GAME WARRIOR CHARACTER ROSTER */}
      <section id="heroes" className="max-w-7xl mx-auto px-6 py-16 space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 text-cyan-400 text-xs font-mono-tech uppercase tracking-widest mb-1">
              <Shield className="w-3.5 h-3.5" />
              // AUTONOMOUS CYBER-VEDIC CHAMPIONS
            </div>
            <h2 className="font-display text-2xl sm:text-3xl font-extrabold text-white">
              Meet the Arena Warriors
            </h2>
          </div>
          <p className="text-xs font-mono-tech text-slate-400 max-w-md">
            Every bot in your 2v2 squad is an armored cybernetic champion with custom top-down visuals, directional weapons, and Astra channeling.
          </p>
        </div>

        {/* Interactive Hero Roster Showcase */}
        <div className="grid lg:grid-cols-12 gap-6 items-stretch">
          {/* Hero Portrait Cards Grid */}
          <div className="lg:col-span-7 grid sm:grid-cols-2 gap-4">
            {HERO_WARRIORS.map((hero, idx) => {
              const isSelected = idx === selectedHeroIdx;
              return (
                <button
                  key={hero.id}
                  type="button"
                  onClick={() => setSelectedHeroIdx(idx)}
                  className={`group relative text-left rounded-xl overflow-hidden border transition-all duration-300 ${
                    isSelected
                      ? "border-cyan-400 shadow-[0_0_30px_rgba(0,240,255,0.2)] scale-[1.01]"
                      : "border-slate-800 hover:border-slate-600"
                  } bg-[#080D17]`}
                >
                  <div className="relative h-48 overflow-hidden">
                    <img
                      src={hero.portrait}
                      alt={hero.codename}
                      className="w-full h-full object-cover object-top group-hover:scale-105 transition-transform duration-500"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-[#080D17] via-[#080D17]/30 to-transparent" />
                    <div
                      className="absolute top-3 left-3 px-2 py-0.5 rounded text-[9px] font-display font-bold tracking-widest uppercase border backdrop-blur-md"
                      style={{
                        color: hero.color,
                        borderColor: `${hero.color}55`,
                        backgroundColor: "rgba(4, 7, 13, 0.75)",
                      }}
                    >
                      {hero.team}
                    </div>
                    <img
                      src={hero.sprite}
                      alt="In-game sprite"
                      className="absolute bottom-2 right-2 w-12 h-12 rounded-full bg-slate-950/80 border border-white/15 p-1 backdrop-blur-md"
                    />
                  </div>
                  <div className="p-3.5 space-y-1">
                    <div className="font-display text-sm font-bold text-white tracking-wide">
                      {hero.codename}
                    </div>
                    <div className="text-[11px] font-mono-tech text-slate-400">
                      {hero.archetype} • <span className="text-amber-300">{hero.weapon}</span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Selected Hero Detailed Telemetry Spotlight */}
          <div className="lg:col-span-5 clip-cyber bg-gradient-to-b from-[#0A1120] to-[#060A13] border border-cyan-500/30 p-6 flex flex-col justify-between space-y-5">
            <div className="space-y-4">
              <div className="flex items-center justify-between border-b border-white/10 pb-3">
                <div>
                  <div className="text-[10px] font-mono-tech text-cyan-400 tracking-widest uppercase">
                    WARRIOR DOSSIER // {activeHero.archetype}
                  </div>
                  <h3 className="font-display text-xl font-extrabold text-white mt-0.5">
                    {activeHero.codename}
                  </h3>
                </div>
                <img
                  src={activeHero.sprite}
                  alt="Unit Token"
                  className="w-14 h-14 rounded-lg bg-slate-950 border border-cyan-500/30 p-1"
                />
              </div>

              <div className="flex items-center gap-4">
                <img
                  src={activeHero.portrait}
                  alt={activeHero.codename}
                  className="w-24 h-24 rounded-lg object-cover border border-white/15 shrink-0"
                />
                <p className="text-sm text-slate-300 font-tactical leading-relaxed">
                  {activeHero.desc}
                </p>
              </div>

              {/* Stat Bars */}
              <div className="space-y-3 pt-2">
                {[
                  { label: "FIREPOWER & STRIKE", val: activeHero.stats.offense, bar: "from-cyan-400 to-blue-500" },
                  { label: "MOBILITY & FLANKING", val: activeHero.stats.mobility, bar: "from-emerald-400 to-teal-500" },
                  { label: "ASTRA SYNERGY", val: activeHero.stats.control, bar: "from-amber-400 to-orange-500" },
                ].map((s) => (
                  <div key={s.label} className="space-y-1">
                    <div className="flex justify-between text-[10px] font-mono-tech">
                      <span className="text-slate-400">{s.label}</span>
                      <span className="text-white font-bold">{s.val}/100</span>
                    </div>
                    <div className="w-full h-2 bg-slate-900 rounded-full overflow-hidden border border-white/5">
                      <div
                        className={`h-full bg-gradient-to-r ${s.bar} transition-all duration-500`}
                        style={{ width: `${s.val}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={() => onOpenStudio()}
              className="w-full py-3 bg-gradient-to-r from-cyan-400 to-blue-500 hover:from-cyan-300 hover:to-blue-400 text-slate-950 font-display font-extrabold text-xs tracking-widest rounded transition shadow-lg shadow-cyan-500/20"
            >
              COMMAND THIS SQUAD IN STUDIO
            </button>
          </div>
        </div>
      </section>

      {/* 10 SUPREME ASTRAS CODEX */}
      <section id="astras" className="border-y border-cyan-500/15 bg-[#060A13]/85 py-16">
        <div className="max-w-7xl mx-auto px-6 space-y-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-2 text-amber-400 text-xs font-mono-tech uppercase tracking-widest mb-1">
                <Flame className="w-3.5 h-3.5" />
                // CELESTIAL WEAPON MATRIX
              </div>
              <h2 className="font-display text-2xl sm:text-3xl font-extrabold text-white">
                10 Legendary Astras
              </h2>
            </div>
            <button
              onClick={onOpenAstraAllotment}
              className="px-5 py-2.5 bg-amber-500/15 hover:bg-amber-500/25 border border-amber-400/50 text-amber-300 font-display text-xs rounded font-bold tracking-wider transition flex items-center gap-2"
            >
              <RotateCw className="w-3.5 h-3.5" />
              TAKE QUIZ OR SPIN WHEEL
            </button>
          </div>

          <div className="grid sm:grid-cols-2 md:grid-cols-5 gap-3.5">
            {TEN_ASTRAS.map((a) => (
              <div
                key={a.id}
                onClick={onOpenAstraAllotment}
                className="cursor-pointer clip-cyber-sm p-4 bg-[#0A101D] border border-slate-800 hover:border-cyan-400/50 space-y-2.5 transition-all hover:-translate-y-0.5 group"
              >
                <div className="flex items-center justify-between">
                  <div
                    className="w-3 h-3 rounded-full"
                    style={{ backgroundColor: a.color, boxShadow: `0 0 12px ${a.color}` }}
                  />
                  <span className="text-xs font-serif text-amber-300/80">{a.sanskrit}</span>
                </div>
                <div className="font-display text-sm font-bold text-white group-hover:text-cyan-300 transition">
                  {a.name.toUpperCase()}
                </div>
                <div className="text-[11px] font-tactical font-semibold text-slate-300">
                  {a.role}
                </div>
                <div className="flex items-center justify-between pt-1.5 border-t border-white/5 text-[10px] font-mono-tech text-slate-500">
                  <span className="text-cyan-400">{a.cost}</span>
                  <span>CD: {a.cd}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* PLAYABLE ARENAS */}
      <section id="maps" className="max-w-7xl mx-auto px-6 py-16 space-y-8">
        <div>
          <div className="inline-flex items-center gap-2 text-cyan-400 text-xs font-mono-tech uppercase tracking-widest mb-1">
            <Target className="w-3.5 h-3.5" />
            // BATTLEFIELD SECTORS
          </div>
          <h2 className="font-display text-2xl sm:text-3xl font-extrabold text-white">
            4 Cyber-Vedic Tactical Arenas
          </h2>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-5">
          {maps.map((m) => (
            <div
              key={m.id}
              className="clip-cyber-sm p-4 bg-[#080D17] border border-slate-800 hover:border-cyan-500/40 flex flex-col justify-between space-y-4 transition"
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs font-mono-tech">
                  <span className="font-display font-bold text-white">{m.name}</span>
                  <span className="text-cyan-400">{m.width}x{m.height}</span>
                </div>
                <MapPreview map={m} />
                <div className="inline-block px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-[10px] font-mono-tech text-amber-300 font-bold uppercase">
                  {m.difficulty}
                </div>
                <p className="text-xs text-slate-400 font-sans leading-relaxed">
                  {m.description}
                </p>
              </div>
              <button
                onClick={() => onOpenStudio(m.id)}
                className="w-full py-2.5 bg-slate-900 hover:bg-cyan-400 hover:text-slate-950 text-cyan-300 font-display text-[11px] font-bold tracking-wider rounded border border-cyan-500/30 transition"
              >
                DEPLOY TO {m.name.toUpperCase()}
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
