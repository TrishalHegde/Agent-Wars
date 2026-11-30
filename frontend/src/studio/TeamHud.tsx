import React from "react";
import { BotState, MapDefinition, MatchState } from "../types/game";

interface TeamHudProps {
  mapDef: MapDefinition | null;
  matchState: MatchState | null;
  onFocusBot?: (botId: string) => void;
}

const BotMiniCard: React.FC<{ bot: BotState; onClick?: () => void }> = ({ bot, onClick }) => {
  const isBlue = bot.team === "blue";
  const accent = isBlue ? "bg-cyan-400" : "bg-orange-500";
  const border = isBlue ? "border-cyan-500/30" : "border-orange-500/30";

  return (
    <div
      onClick={onClick}
      title={onClick ? `Click to focus camera on ${bot.id}` : undefined}
      className={`px-2 py-1.5 bg-[#0F141B] border ${border} rounded-xs text-[11px] font-mono ${
        onClick ? "cursor-pointer hover:border-cyan-400/70" : ""
      } ${!bot.alive ? "opacity-45" : ""}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className={isBlue ? "text-cyan-300 font-semibold" : "text-orange-300 font-semibold"}>
          {bot.id}
        </span>
        <span className="text-[10px] text-slate-400">
          {bot.alive ? `${bot.hp}/${bot.max_hp} HP` : "ELIMINATED"}
        </span>
      </div>
      <div className="w-full h-1.5 bg-slate-800 rounded-xs overflow-hidden mt-1">
        <div
          className={`h-full ${bot.hp > 35 ? accent : "bg-red-500"} transition-all`}
          style={{ width: `${Math.max(0, (bot.hp / bot.max_hp) * 100)}%` }}
        />
      </div>
      <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1">
        <span>EN: {bot.energy}</span>
        {bot.astra_available ? (
          <span className="px-1 py-0.2 bg-amber-500/15 text-amber-300 border border-amber-500/40 rounded-xs font-semibold">
            ASTRA: AVAILABLE
          </span>
        ) : (
          <span className="px-1 py-0.2 bg-slate-800 text-slate-500 border border-slate-700 rounded-xs line-through">
            ASTRA: USED
          </span>
        )}
      </div>
    </div>
  );
};

export const TeamHud: React.FC<TeamHudProps> = ({ mapDef, matchState, onFocusBot }) => {
  const blueBots = matchState?.bots.filter((b) => b.team === "blue") ?? [];
  const redBots = matchState?.bots.filter((b) => b.team === "red") ?? [];

  return (
    <div className="bg-[#0F141B] border border-slate-800 rounded-xs p-2 space-y-2">
      <div className="flex items-center justify-between text-xs font-mono border-b border-slate-800 pb-1.5">
        <div className="flex items-center gap-2">
          <span className="text-slate-400">MAP:</span>
          <span className="text-slate-100 font-semibold">
            {mapDef?.name ?? "Loading..."}
          </span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-cyan-300">
            TICK {matchState?.tick ?? 0} / {matchState?.max_ticks ?? 120}
          </span>
          <span
            className={`px-1.5 py-0.5 text-[10px] uppercase rounded-xs border ${
              matchState?.status === "running"
                ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                : matchState?.status === "completed"
                ? "bg-cyan-500/10 text-cyan-300 border-cyan-500/30"
                : "bg-slate-800 text-slate-300 border-slate-700"
            }`}
          >
            {matchState?.status ?? "IDLE"}
          </span>
        </div>
      </div>

      {matchState ? (
        <div className="grid grid-cols-2 gap-2">
          <div className="space-y-1">
            <div className="text-[10px] font-mono uppercase text-cyan-400">
              Blue Team (Custom Agent)
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {blueBots.map((b) => (
                <BotMiniCard
                  key={b.id}
                  bot={b}
                  onClick={onFocusBot ? () => onFocusBot(b.id) : undefined}
                />
              ))}
            </div>
          </div>
          <div className="space-y-1">
            <div className="text-[10px] font-mono uppercase text-orange-400">
              Red Team (
              {matchState.opponent_id === "custom_red"
                ? "Custom Agent"
                : matchState.opponent_id === "baseline_aggressive"
                ? "Vanguard AI"
                : "Sentinel AI"}
              )
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {redBots.map((b) => (
                <BotMiniCard
                  key={b.id}
                  bot={b}
                  onClick={onFocusBot ? () => onFocusBot(b.id) : undefined}
                />
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="text-[11px] font-mono text-slate-400 py-1">
          Click <span className="text-cyan-300 font-semibold">RUN TEST</span> to execute your TeamAgent against the selected opponent.
        </div>
      )}
    </div>
  );
};

