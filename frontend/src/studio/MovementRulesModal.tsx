import React from "react";
import { SlidersHorizontal, X } from "lucide-react";
import { MovementRulesConfig } from "../types/game";

interface MovementRulesModalProps {
  open: boolean;
  onClose: () => void;
  rules: MovementRulesConfig;
  onChange: (next: MovementRulesConfig) => void;
}

export const MovementRulesModal: React.FC<MovementRulesModalProps> = ({
  open,
  onClose,
  rules,
  onChange,
}) => {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="bg-[#0F141B] border border-slate-700 rounded-xs max-w-md w-full p-4 space-y-4 font-mono"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-800 pb-2">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-100">
            <SlidersHorizontal className="w-4 h-4 text-cyan-400" />
            ORGANIZER MOVEMENT RULES
          </div>
          <button
            onClick={onClose}
            className="p-1 text-slate-400 hover:text-slate-100 bg-slate-900 border border-slate-700 rounded-xs"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="text-[11px] text-slate-400">
          Backend-enforced movement constraints. Obstacle navigation and pathfinding remain
          team strategy responsibilities.
        </p>

        <div className="space-y-3 text-xs">
          <label className="flex items-center justify-between gap-3">
            <span className="text-slate-300">Base Move Range (1-5)</span>
            <input
              type="number"
              min={1}
              max={5}
              value={rules.base_move_range}
              onChange={(e) =>
                onChange({
                  ...rules,
                  base_move_range: Math.max(1, Math.min(5, Number(e.target.value) || 2)),
                })
              }
              className="w-20 bg-slate-950 border border-slate-700 px-2 py-1 text-cyan-300 rounded-xs"
            />
          </label>

          <label className="flex items-center justify-between gap-3">
            <span className="text-slate-300">Slowed Move Range (0-3)</span>
            <input
              type="number"
              min={0}
              max={3}
              value={rules.slowed_move_range}
              onChange={(e) =>
                onChange({
                  ...rules,
                  slowed_move_range: Math.max(0, Math.min(3, Number(e.target.value) || 0)),
                })
              }
              className="w-20 bg-slate-950 border border-slate-700 px-2 py-1 text-cyan-300 rounded-xs"
            />
          </label>

          <label className="flex items-center justify-between gap-3">
            <span className="text-slate-300">Distance Metric</span>
            <select
              value={rules.distance_metric}
              onChange={(e) =>
                onChange({
                  ...rules,
                  distance_metric: e.target.value as "chebyshev" | "manhattan",
                })
              }
              className="bg-slate-950 border border-slate-700 px-2 py-1 text-slate-200 rounded-xs"
            >
              <option value="chebyshev">Chebyshev (8-dir)</option>
              <option value="manhattan">Manhattan (4-dir)</option>
            </select>
          </label>

          <label className="flex items-center justify-between gap-3">
            <span className="text-slate-300">Enforce Status Restrictions</span>
            <input
              type="checkbox"
              checked={rules.enforce_status_restrictions}
              onChange={(e) =>
                onChange({ ...rules, enforce_status_restrictions: e.target.checked })
              }
              className="accent-cyan-400"
            />
          </label>

          <label className="flex items-center justify-between gap-3">
            <span className="text-slate-300">Allow Shared Tile Occupancy</span>
            <input
              type="checkbox"
              checked={rules.allow_occupied_tile}
              onChange={(e) =>
                onChange({ ...rules, allow_occupied_tile: e.target.checked })
              }
              className="accent-cyan-400"
            />
          </label>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-slate-800">
          <button
            onClick={() =>
              onChange({
                base_move_range: 2,
                slowed_move_range: 1,
                distance_metric: "chebyshev",
                allow_occupied_tile: false,
                enforce_status_restrictions: true,
              })
            }
            className="px-2.5 py-1 text-[11px] bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300 rounded-xs"
          >
            RESET DEFAULTS
          </button>
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs rounded-xs"
          >
            DONE
          </button>
        </div>
      </div>
    </div>
  );
};

