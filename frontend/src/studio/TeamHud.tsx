import React from "react";
import { Shield, Zap, Skull, Sparkles, Crosshair } from "lucide-react";
import { BotState, MapDefinition, MatchState } from "../types/game";

interface TeamHudProps {
  mapDef: MapDefinition | null;
  matchState: MatchState | null;
  onFocusBot?: (botId: string) => void;
}

const HERO_PORTRAITS: Record<string, { img: string; title: string }> = {
  bot_alpha: { img: "/assets/heroes/alpha_striker.jpg", title: "ARJUNA STRIKER" },
  bot_beta: { img: "/assets/heroes/beta_weaver.jpg", title: "ASTRA WEAVER" },
  bot_gamma: { img: "/assets/heroes/gamma_enforcer.jpg", title: "KARNA ENFORCER" },
  bot_delta: { img: "/assets/heroes/delta_recon.jpg", title: "VAYU PHANTOM" },
};

const BotHeroCard: React.FC<{ bot: BotState; onClick?: () => void }> = ({ bot, onClick }) => {
  const isBlue = bot.team === "blue";
  const hero = HERO_PORTRAITS[bot.variant] ?? HERO_PORTRAITS.bot_alpha;
  const hpPct = Math.max(0, Math.min(100, (bot.hp / Math.max(1, bot.max_hp)) * 100));
  const enPct = Math.max(0, Math.min(100, (bot.energy / Math.max(1, bot.max_energy)) * 100));

  return (
    <button
      type="button"
      onClick={onClick}
      title={onClick ? `Focus camera on ${bot.id}` : undefined}
      className={`group relative text-left flex items-center gap-2.5 p-2 rounded-md border transition-all overflow-hidden ${
        isBlue
          ? "bg-gradient-to-r from-[#071526]/95 to-[#0B1220]/90 border-cyan-500/30 hover:border-cyan-400/80 shadow-[0_0_15px_rgba(6,182,212,0.08)]"
          : "bg-gradient-to-r from-[#220B0E]/95 to-[#120B12]/90 border-orange-500/30 hover:border-orange-400/80 shadow-[0_0_15px_rgba(249,115,22,0.08)]"
      } ${!bot.alive ? "opacity-45 grayscale" : "cursor-pointer"}`}
    >
      {/* Team Left Neon Accent Bar */}
      <div
        className={`absolute left-0 top-0 bottom-0 w-1 ${
          !bot.alive ? "bg-slate-600" : isBlue ? "bg-cyan-400" : "bg-orange-500"
        }`}
      />

      {/* Character Portrait Frame */}
      <div className="relative w-11 h-11 rounded overflow-hidden shrink-0 border border-white/15 bg-slate-950">
        <img
          src={hero.img}
          alt={hero.title}
          className="w-full h-full object-cover group-hover:scale-110 transition-transform duration-300"
        />
        {!bot.alive && (
          <div className="absolute inset-0 bg-black/70 flex items-center justify-center">
            <Skull className="w-5 h-5 text-red-500" />
          </div>
        )}
      </div>

      {/* Telemetry & Segmented Bars */}
      <div className="flex-1 min-w-0 space-y-1.5">
        <div className="flex items-center justify-between gap-1.5">
          <div className="flex items-center gap-1 min-w-0">
            <span
              className={`font-display text-[11px] font-bold tracking-wide whitespace-nowrap ${
                isBlue ? "text-cyan-300" : "text-orange-300"
              }`}
            >
              {bot.id.toUpperCase()}
            </span>
            <Crosshair className="w-3 h-3 text-slate-500 opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
          </div>
          <span className="font-mono-tech text-[10px] font-bold text-slate-200 whitespace-nowrap shrink-0">
            {bot.alive ? `${bot.hp}/${bot.max_hp}` : "KIA"}
          </span>
        </div>

        {/* Health Bar */}
        <div className="w-full h-1.5 bg-slate-950/90 rounded-full overflow-hidden border border-white/5">
          <div
            className={`h-full transition-all duration-300 ${
              hpPct <= 30
                ? "bg-gradient-to-r from-red-600 to-rose-400"
                : isBlue
                ? "bg-gradient-to-r from-cyan-500 to-sky-300"
                : "bg-gradient-to-r from-orange-600 to-amber-400"
            }`}
            style={{ width: `${hpPct}%` }}
          />
        </div>

        {/* Bottom Meta Row (Energy + Astra Pill) */}
        <div className="flex items-center justify-between gap-2 pt-0.5">
          <div className="flex items-center gap-1 flex-1 min-w-0">
            <Zap className="w-2.5 h-2.5 text-amber-400 shrink-0" />
            <div className="flex-1 min-w-[20px] h-1 bg-slate-900 rounded-full overflow-hidden">
              <div
                className="h-full bg-amber-400 transition-all duration-300"
                style={{ width: `${enPct}%` }}
              />
            </div>
            <span className="font-mono-tech text-[9px] text-slate-300 whitespace-nowrap shrink-0">
              {bot.energy}
            </span>
          </div>

          {bot.astra_available ? (
            <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-400/40 text-amber-300 font-mono-tech text-[9px] font-bold whitespace-nowrap shrink-0">
              <Sparkles className="w-2.5 h-2.5 shrink-0" />
              ASTRA
            </span>
          ) : (
            <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700/80 text-slate-500 font-mono-tech text-[9px] line-through whitespace-nowrap shrink-0">
              USED
            </span>
          )}
        </div>
      </div>
    </button>
  );
};

export const TeamHud: React.FC<TeamHudProps> = ({ mapDef, matchState, onFocusBot }) => {
  const blueBots = matchState?.bots.filter((b) => b.team === "blue") ?? [];
  const redBots = matchState?.bots.filter((b) => b.team === "red") ?? [];
  const tick = matchState?.tick ?? 0;
  const maxTicks = matchState?.max_ticks ?? 120;
  const tickPct = Math.min(100, (tick / Math.max(1, maxTicks)) * 100);

  return (
    <div className="bg-[#060A13]/95 border-b border-cyan-500/20 px-3 py-2.5 space-y-2 backdrop-blur-md">
      {/* Top Broadcast Match Bar */}
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <span className="px-2 py-0.5 rounded bg-cyan-500/10 border border-cyan-500/30 font-mono-tech text-[10px] text-cyan-300 font-bold tracking-widest uppercase">
            ARENA // {mapDef?.name ?? "CONNECTING"}
          </span>
          {matchState?.equipped_astras && (
            <span className="hidden xl:inline-flex items-center gap-1.5 text-[10px] font-mono-tech text-slate-400">
              <span className="text-cyan-300 uppercase">{matchState.equipped_astras.blue}</span>
              <span className="text-slate-600">vs</span>
              <span className="text-orange-300 uppercase">{matchState.equipped_astras.red}</span>
            </span>
          )}
        </div>

        {/* Center Tick Progress Gauge */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="font-display text-xs font-bold text-cyan-300 tracking-wider whitespace-nowrap">
              TICK {tick} <span className="text-slate-500 font-normal">/ {maxTicks}</span>
            </span>
            <div className="w-24 h-1.5 bg-slate-900 rounded-full overflow-hidden border border-slate-800 hidden sm:block">
              <div
                className="h-full bg-gradient-to-r from-cyan-400 to-amber-400 transition-all duration-300"
                style={{ width: `${tickPct}%` }}
              />
            </div>
          </div>

          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[10px] font-display font-bold tracking-widest uppercase rounded border whitespace-nowrap ${
              matchState?.status === "running"
                ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/40"
                : matchState?.status === "completed"
                ? "bg-cyan-500/15 text-cyan-300 border-cyan-400/40"
                : "bg-slate-900 text-slate-400 border-slate-700"
            }`}
          >
            {matchState?.status === "running" && (
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
            )}
            {matchState?.status ?? "STANDBY"}
          </span>
        </div>
      </div>

      {/* Squad Versus Cards */}
      {matchState ? (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-2.5">
          <div className="space-y-1">
            <div className="flex items-center justify-between text-[10px] font-mono-tech uppercase tracking-wider text-cyan-400 px-0.5">
              <span className="flex items-center gap-1 font-bold">
                <Shield className="w-3 h-3" /> BLUE SQUAD // PLAYER
              </span>
              <span className="text-slate-500">
                {blueBots.filter((b) => b.alive).length}/{blueBots.length} ACTIVE
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {blueBots.map((b) => (
                <BotHeroCard
                  key={b.id}
                  bot={b}
                  onClick={onFocusBot ? () => onFocusBot(b.id) : undefined}
                />
              ))}
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex items-center justify-between text-[10px] font-mono-tech uppercase tracking-wider text-orange-400 px-0.5">
              <span className="flex items-center gap-1 font-bold">
                <Shield className="w-3 h-3" /> RED SQUAD //{" "}
                {matchState.opponent_id === "custom_red"
                  ? "OPPONENT AGENT"
                  : matchState.opponent_id === "baseline_aggressive"
                  ? "VANGUARD AI"
                  : "SENTINEL AI"}
              </span>
              <span className="text-slate-500">
                {redBots.filter((b) => b.alive).length}/{redBots.length} ACTIVE
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {redBots.map((b) => (
                <BotHeroCard
                  key={b.id}
                  bot={b}
                  onClick={onFocusBot ? () => onFocusBot(b.id) : undefined}
                />
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="flex items-center justify-between px-3 py-2 rounded-md bg-slate-900/60 border border-slate-800/80">
          <div className="flex items-center gap-3">
            <div className="flex -space-x-2">
              <img src="/assets/heroes/alpha_striker.jpg" alt="Alpha" className="w-7 h-7 rounded-full border border-cyan-400/60 object-cover" />
              <img src="/assets/heroes/beta_weaver.jpg" alt="Beta" className="w-7 h-7 rounded-full border border-cyan-400/60 object-cover" />
            </div>
            <span className="font-mono-tech text-[11px] text-slate-300">
              Squad initialized & ready for deployment. Click <span className="text-cyan-300 font-bold">RUN TEST</span> to engage.
            </span>
          </div>
          <div className="hidden sm:flex -space-x-2">
            <img src="/assets/heroes/gamma_enforcer.jpg" alt="Gamma" className="w-7 h-7 rounded-full border border-orange-400/60 object-cover" />
            <img src="/assets/heroes/delta_recon.jpg" alt="Delta" className="w-7 h-7 rounded-full border border-orange-400/60 object-cover" />
          </div>
        </div>
      )}
    </div>
  );
};
