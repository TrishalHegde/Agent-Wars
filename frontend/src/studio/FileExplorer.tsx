import React from "react";
import { FileCode2, FileText, History, CheckCircle2 } from "lucide-react";
import { SubmissionRecord } from "../types/game";

interface FileExplorerProps {
  editingTeam: "team_blue" | "team_red";
  onSwitchTeam: (team: "team_blue" | "team_red") => void;
  files: Record<string, string>;
  activeFile: string;
  onSelectFile: (name: string) => void;
  submissions: SubmissionRecord[];
  onLoadSnapshot: (snapshot: Record<string, string>) => void;
}

export const FileExplorer: React.FC<FileExplorerProps> = ({
  editingTeam,
  onSwitchTeam,
  files,
  activeFile,
  onSelectFile,
  submissions,
  onLoadSnapshot,
}) => {
  const isBlue = editingTeam === "team_blue";
  // Official starter files: agent.py + strategy.py + INSTRUCTIONS.md
  // All three are restored when the STARTER button is pressed
  const FILE_ORDER = ["agent.py", "strategy.py", "INSTRUCTIONS.md"];
  const FILE_DESCRIPTIONS: Record<string, string> = {
    "agent.py": "TeamAgent entry point — edit this",
    "strategy.py": "Helper module — geometry & tactics (edit freely)",
    "INSTRUCTIONS.md": "API & competition rules (reference)",
  };
  const fileNames = Object.keys(files)
    .filter((name) => FILE_ORDER.includes(name))
    .sort((a, b) => FILE_ORDER.indexOf(a) - FILE_ORDER.indexOf(b));

  return (
    <div className="flex flex-col h-full bg-[#0F141B] border-r border-slate-800 select-none">
      {/* Team Workspace Switcher */}
      <div className="p-2 border-b border-slate-800 space-y-1.5">
        <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
          Team Workspace
        </div>
        <div className="grid grid-cols-2 gap-1">
          <button
            onClick={() => onSwitchTeam("team_blue")}
            className={`py-1 px-1.5 text-[10px] font-mono font-bold rounded-xs border transition-colors ${
              isBlue
                ? "bg-cyan-500/20 text-cyan-300 border-cyan-400"
                : "bg-slate-900 text-slate-400 border-slate-700 hover:text-slate-200"
            }`}
          >
            BLUE TEAM
          </button>
          <button
            onClick={() => onSwitchTeam("team_red")}
            className={`py-1 px-1.5 text-[10px] font-mono font-bold rounded-xs border transition-colors ${
              !isBlue
                ? "bg-orange-500/20 text-orange-300 border-orange-400"
                : "bg-slate-900 text-slate-400 border-slate-700 hover:text-slate-200"
            }`}
          >
            RED TEAM
          </button>
        </div>
      </div>

      <div className="px-3 py-1.5 border-b border-slate-800 flex items-center justify-between">
        <span
          className={`text-[11px] font-mono uppercase tracking-wider ${
            isBlue ? "text-cyan-400" : "text-orange-400"
          }`}
        >
          {isBlue ? "blue_agent/" : "red_agent/"}
        </span>
      </div>

      <div className="p-1.5 space-y-0.5">
        {fileNames.map((name) => {
          const isActive = name === activeFile;
          const isMd = name.endsWith(".md");
          return (
            <button
              key={name}
              onClick={() => onSelectFile(name)}
              title={FILE_DESCRIPTIONS[name] || name}
              className={`w-full flex items-start gap-2 px-2.5 py-1.5 text-left text-xs font-mono rounded-xs transition-colors ${
                isActive
                  ? "bg-cyan-500/15 text-cyan-300 border-l-2 border-cyan-400"
                  : "text-slate-300 hover:bg-slate-800/70"
              }`}
            >
              {isMd ? (
                <FileText className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
              ) : (
                <FileCode2 className="w-3.5 h-3.5 text-cyan-400 shrink-0 mt-0.5" />
              )}
              <div className="min-w-0">
                <div className="truncate">{name}</div>
                {FILE_DESCRIPTIONS[name] && (
                  <div className="text-[10px] text-slate-500 truncate">
                    {FILE_DESCRIPTIONS[name]}
                  </div>
                )}
              </div>
            </button>
          );
        })}
      </div>

      <div className="mt-4 px-3 py-2 border-y border-slate-800 flex items-center gap-1.5">
        <History className="w-3.5 h-3.5 text-slate-400" />
        <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
          Submissions ({submissions.length})
        </span>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1.5">
        {submissions.length === 0 ? (
          <p className="text-[11px] text-slate-500 font-mono px-1">
            No submissions yet. Validate &amp; submit your TeamAgent.
          </p>
        ) : (
          submissions.map((sub) => (
            <div
              key={sub.submission_id}
              className="p-2 bg-slate-900/70 border border-slate-800 rounded-xs text-[11px] font-mono space-y-1"
            >
              <div className="flex items-center justify-between">
                <span className="text-cyan-300 font-semibold">v{sub.version}</span>
                <span className="inline-flex items-center gap-1 text-emerald-400">
                  <CheckCircle2 className="w-3 h-3" />
                  {sub.validation_status}
                </span>
              </div>
              <div className="text-[10px] text-slate-500 truncate">
                {new Date(sub.created_at).toLocaleTimeString()} // {sub.submission_id}
              </div>
              <button
                onClick={() => onLoadSnapshot(sub.code_snapshot)}
                className="w-full mt-1 py-0.5 text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xs border border-slate-700"
              >
                Load into Editor
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
};

