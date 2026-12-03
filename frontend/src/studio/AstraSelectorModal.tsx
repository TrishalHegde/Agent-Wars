import React, { useState } from "react";
import {
  Flame,
  Droplets,
  Sparkles,
  Wind,
  Link2,
  Shield,
  Shuffle,
  Mountain,
  Moon,
  Sun,
  Zap,
  X,
  Check,
} from "lucide-react";
import { AstraDefinition } from "../types/game";

interface AstraSelectorModalProps {
  open: boolean;
  onClose: () => void;
  astras: AstraDefinition[];
  blueAstra: string;
  redAstra: string;
  onSelectBlue: (id: string) => void;
  onSelectRed: (id: string) => void;
}

function renderAstraIcon(icon: string, className = "w-4 h-4") {
  switch (icon) {
    case "flame":
      return <Flame className={`${className} text-orange-400`} />;
    case "droplets":
      return <Droplets className={`${className} text-cyan-400`} />;
    case "wind":
      return <Wind className={`${className} text-sky-300`} />;
    case "link":
      return <Link2 className={`${className} text-purple-400`} />;
    case "shield":
      return <Shield className={`${className} text-amber-300`} />;
    case "shuffle":
      return <Shuffle className={`${className} text-fuchsia-400`} />;
    case "mountain":
      return <Mountain className={`${className} text-amber-500`} />;
    case "moon":
      return <Moon className={`${className} text-indigo-300`} />;
    case "sun":
      return <Sun className={`${className} text-yellow-300`} />;
    case "zap":
      return <Zap className={`${className} text-sky-400`} />;
    default:
      return <Sparkles className={`${className} text-cyan-300`} />;
  }
}

export const AstraSelectorModal: React.FC<AstraSelectorModalProps> = ({
  open,
  onClose,
  astras,
  blueAstra,
  redAstra,
  onSelectBlue,
  onSelectRed,
}) => {
  const [activeTeam, setActiveTeam] = useState<"blue" | "red">("blue");

  if (!open) return null;

  const selectedId = activeTeam === "blue" ? blueAstra : redAstra;
  const onSelect = activeTeam === "blue" ? onSelectBlue : onSelectRed;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="bg-[#0F141B] border border-slate-700 rounded-xs max-w-5xl w-full max-h-[90vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-2.5 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <Sparkles className="w-4 h-4 text-amber-400" />
            <h3 className="text-sm font-bold font-mono text-slate-100">
              ASTRA ARSENAL // PRE-MATCH SELECTION ({astras.length} ASTRAS)
            </h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 text-slate-400 hover:text-slate-100 bg-slate-900 border border-slate-700 rounded-xs"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Team Switcher */}
        <div className="flex items-center justify-between px-4 py-2 bg-slate-900/60 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setActiveTeam("blue")}
              className={`px-3 py-1 text-xs font-mono font-bold rounded-xs border ${
                activeTeam === "blue"
                  ? "bg-cyan-500/20 text-cyan-300 border-cyan-400"
                  : "bg-slate-950 text-slate-400 border-slate-700 hover:text-slate-200"
              }`}
            >
              BLUE TEAM: {blueAstra.toUpperCase()}
            </button>
            <button
              onClick={() => setActiveTeam("red")}
              className={`px-3 py-1 text-xs font-mono font-bold rounded-xs border ${
                activeTeam === "red"
                  ? "bg-orange-500/20 text-orange-300 border-orange-400"
                  : "bg-slate-950 text-slate-400 border-slate-700 hover:text-slate-200"
              }`}
            >
              RED TEAM: {redAstra.toUpperCase()}
            </button>
          </div>
          <span className="text-[11px] font-mono text-slate-400">
            Equipped Astra is assigned at match start &amp; locked for the match.
          </span>
        </div>

        {/* 10-Astra Grid */}
        <div className="flex-1 overflow-y-auto p-4 grid grid-cols-1 md:grid-cols-2 gap-3">
          {astras.map((a) => {
            const isSelected = a.id === selectedId;
            const ringClass = isSelected
              ? activeTeam === "blue"
                ? "border-cyan-400 bg-cyan-500/10"
                : "border-orange-400 bg-orange-500/10"
              : "border-slate-800 bg-slate-900/60 hover:border-slate-600";

            return (
              <button
                key={a.id}
                onClick={() => onSelect(a.id)}
                className={`text-left p-3 border rounded-xs transition-colors flex flex-col gap-1.5 ${ringClass}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {renderAstraIcon(a.icon)}
                    <span className="text-sm font-bold font-mono text-slate-100">
                      {a.display_name}
                    </span>
                    <span className="text-[10px] font-mono text-slate-500">
                      ({a.id})
                    </span>
                  </div>
                  {isSelected && (
                    <span
                      className={`inline-flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-mono font-bold rounded-xs ${
                        activeTeam === "blue"
                          ? "bg-cyan-500 text-slate-950"
                          : "bg-orange-500 text-slate-950"
                      }`}
                    >
                      <Check className="w-3 h-3" />
                      EQUIPPED
                    </span>
                  )}
                </div>

                <p className="text-xs text-slate-300 leading-relaxed">
                  {a.description}
                </p>

                <div className="flex flex-wrap gap-1.5 pt-1 text-[10px] font-mono">
                  <span className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-cyan-300 rounded-xs">
                    EN: {a.energy_cost}
                  </span>
                  <span className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-slate-300 rounded-xs">
                    RANGE: {a.range}
                  </span>
                  <span className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-slate-300 rounded-xs">
                    TARGET: {a.target_type.toUpperCase()}
                  </span>
                  <span className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-amber-300 rounded-xs">
                    AOE: {a.area_of_effect}
                  </span>
                  {a.status_effect && (
                    <span className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-emerald-300 rounded-xs">
                      EFFECT: {a.status_effect.toUpperCase()}
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>

        {/* Footer */}
        <div className="px-4 py-2.5 border-t border-slate-800 flex items-center justify-end">
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono font-bold text-xs rounded-xs"
          >
            CONFIRM SELECTION
          </button>
        </div>
      </div>
    </div>
  );
};

