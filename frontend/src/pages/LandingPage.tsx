import React, { useEffect, useState } from "react";
import { Code2, Cpu, Flame, Droplets, Play, Shield } from "lucide-react";
import { api } from "../services/api";
import { MapDefinition } from "../types/game";
import { MapPreview } from "../components/MapPreview";

interface LandingPageProps {
  onOpenStudio: (mapId?: string) => void;
}

const BOTS = [
  {
    id: "bot_alpha",
    name: "Alpha // Striker",
    role: "Twin-Rail Assault",
    team: "blue",
  },
  {
    id: "bot_beta",
    name: "Beta // Astra Weaver",
    role: "Tactical Ability Unit",
    team: "blue",
  },
  {
    id: "bot_gamma",
    name: "Gamma // Enforcer",
    role: "Heavy Frontline Tank",
    team: "red",
  },
  {
    id: "bot_delta",
    name: "Delta // Interceptor",
    role: "High-Mobility Recon",
    team: "red",
  },
];

export const LandingPage: React.FC<LandingPageProps> = ({ onOpenStudio }) => {
  const [maps, setMaps] = useState<MapDefinition[]>([]);

  useEffect(() => {
    api.listMaps().then(setMaps).catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-[#0B0F14] text-slate-100">
      {/* Top Nav */}
      <nav className="border-b border-slate-800 bg-[#0F141B]/90 backdrop-blur-xs sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-6 py-3 flex items-center justify-between">
          <div className="font-mono font-bold tracking-widest text-base">
            AGENT<span className="text-cyan-400">WARS</span>
            <span className="ml-2 text-[11px] font-normal text-slate-500">MVP v0.1</span>
          </div>
          <div className="flex items-center gap-6 text-xs font-mono text-slate-300">
            <a href="#workflow" className="hover:text-cyan-300">HOW IT WORKS</a>
            <a href="#bots" className="hover:text-cyan-300">BOTS &amp; ASTRAS</a>
            <a href="#maps" className="hover:text-cyan-300">ARENAS</a>
            <button
              onClick={() => onOpenStudio()}
              className="flex items-center gap-1.5 px-4 py-1.5 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold rounded-xs"
            >
              <Code2 className="w-3.5 h-3.5" />
              OPEN AGENT STUDIO
            </button>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="max-w-7xl mx-auto px-6 py-14 grid lg:grid-cols-12 gap-8 items-center">
        <div className="lg:col-span-7 space-y-5">
          <div className="inline-flex items-center gap-2 px-2.5 py-1 bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-mono rounded-xs">
            <Cpu className="w-3.5 h-3.5" />
            AUTONOMOUS 2v2 TACTICAL AI COMBAT ARENA
          </div>
          <h1 className="text-4xl lg:text-5xl font-extrabold tracking-tight text-slate-50 leading-tight">
            Program Your Squad. <br />
            <span className="text-cyan-400">Command the Arena.</span>
          </h1>
          <p className="text-slate-400 text-base max-w-2xl leading-relaxed">
            Write Python <code className="text-cyan-300 font-mono">TeamAgent</code> logic
            directly in the browser, test against tactical baseline opponents in a real
            authoritative Phaser 3 battlefield, inspect telemetry, and submit immutable
            agent snapshots.
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              onClick={() => onOpenStudio()}
              className="flex items-center gap-2 px-6 py-3 bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono font-bold text-sm rounded-xs"
            >
              <Play className="w-4 h-4" />
              LAUNCH AGENT STUDIO
            </button>
            <a
              href="#maps"
              className="px-5 py-3 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 font-mono text-sm rounded-xs"
            >
              INSPECT 4 ARENAS
            </a>
          </div>
        </div>

        {/* Tactical Preview Card */}
        <div className="lg:col-span-5 bg-[#0F141B] border border-slate-800 p-4 rounded-xs space-y-3">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400 border-b border-slate-800 pb-2">
            <span>LIVE ARENA PREVIEW // OPEN_ARENA</span>
            <span className="text-emerald-400">ENGINE READY</span>
          </div>
          {maps[0] ? (
            <MapPreview map={maps[0]} />
          ) : (
            <div className="h-48 bg-slate-900 border border-slate-800 flex items-center justify-center text-xs font-mono text-slate-500">
              Connecting to Game Engine...
            </div>
          )}
          <div className="grid grid-cols-3 gap-2 text-[11px] font-mono text-slate-300 pt-1">
            <div className="bg-slate-900/80 border border-slate-800 p-2 rounded-xs">
              <div className="text-slate-500">FORMAT</div>
              <div className="text-cyan-300 font-semibold">2v2 Autonomous</div>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 p-2 rounded-xs">
              <div className="text-slate-500">VISION</div>
              <div className="text-cyan-300 font-semibold">5 Tiles + LOS</div>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 p-2 rounded-xs">
              <div className="text-slate-500">RUNTIME</div>
              <div className="text-cyan-300 font-semibold">Isolated Python</div>
            </div>
          </div>
        </div>
      </section>

      {/* Workflow */}
      <section id="workflow" className="border-y border-slate-800 bg-[#0F141B]/60">
        <div className="max-w-7xl mx-auto px-6 py-10">
          <h2 className="text-sm font-mono uppercase tracking-widest text-cyan-400 mb-6">
            // Integrated Browser Workflow
          </h2>
          <div className="grid md:grid-cols-4 gap-4">
            {[
              {
                step: "01",
                title: "Write TeamAgent",
                desc: "Edit agent.py, strategy.py, and config.py in Monaco Editor with zero local setup.",
              },
              {
                step: "02",
                title: "Select Arena & AI",
                desc: "Pick from 4 balanced tactical maps and test against Sentinel or Vanguard AI.",
              },
              {
                step: "03",
                title: "Observe & Debug",
                desc: "Watch live Phaser 3 combat, vision cones, Astra zones, stdout logs, and errors.",
              },
              {
                step: "04",
                title: "Validate & Submit",
                desc: "Run automated validation and lock in an immutable versioned code snapshot.",
              },
            ].map((item) => (
              <div
                key={item.step}
                className="p-4 bg-[#0B0F14] border border-slate-800 rounded-xs space-y-1.5"
              >
                <div className="text-xs font-mono text-orange-400">STEP {item.step}</div>
                <div className="font-bold text-slate-100 text-sm">{item.title}</div>
                <p className="text-xs text-slate-400 leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Bots & Astras */}
      <section id="bots" className="max-w-7xl mx-auto px-6 py-12 space-y-8">
        <div>
          <h2 className="text-sm font-mono uppercase tracking-widest text-cyan-400 mb-4">
            // Combat Units &amp; Astra Abilities
          </h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {BOTS.map((b) => (
              <div
                key={b.id}
                className="p-4 bg-[#0F141B] border border-slate-800 rounded-xs flex items-center gap-4"
              >
                <img
                  src={`/assets/bots/${b.id}/${b.team}.svg`}
                  alt={b.name}
                  className="w-14 h-14 shrink-0"
                />
                <div>
                  <div className="text-sm font-bold text-slate-100">{b.name}</div>
                  <div className="text-xs font-mono text-slate-400">{b.role}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-4">
          <div className="p-4 bg-[#0F141B] border border-orange-500/30 rounded-xs space-y-2">
            <div className="flex items-center gap-2 text-orange-400 font-mono font-bold text-sm">
              <Flame className="w-4 h-4" /> AGNEYASTRA
            </div>
            <p className="text-xs text-slate-400">
              Ignites a 3x3 fire zone (range 4, 35 energy, 4t CD). Deals 25 burst damage and
              8 burn damage per tick for 3 ticks.
            </p>
          </div>
          <div className="p-4 bg-[#0F141B] border border-cyan-500/30 rounded-xs space-y-2">
            <div className="flex items-center gap-2 text-cyan-400 font-mono font-bold text-sm">
              <Droplets className="w-4 h-4" /> VARUNASTRA
            </div>
            <p className="text-xs text-slate-400">
              Summons a 3x3 hydro surge (range 4, 30 energy, 3t CD). Deals 15 damage, slows
              enemies for 2 ticks, and extinguishes Agneyastra fire zones.
            </p>
          </div>
          <div className="p-4 bg-[#0F141B] border border-slate-700 rounded-xs space-y-2">
            <div className="flex items-center gap-2 text-slate-200 font-mono font-bold text-sm">
              <Shield className="w-4 h-4 text-emerald-400" /> AUTHORITATIVE ENGINE
            </div>
            <p className="text-xs text-slate-400">
              Every MOVE, ATTACK, DEFEND, and USE_ASTRA is validated server-side against
              map bounds, obstacles, energy, cooldowns, and line-of-sight.
            </p>
          </div>
        </div>
      </section>

      {/* Playable Maps */}
      <section id="maps" className="border-t border-slate-800 bg-[#0F141B]/40">
        <div className="max-w-7xl mx-auto px-6 py-12 space-y-6">
          <h2 className="text-sm font-mono uppercase tracking-widest text-cyan-400">
            // Four Playable Tactical Arenas
          </h2>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4">
            {maps.map((m) => (
              <div
                key={m.id}
                className="p-3 bg-[#0B0F14] border border-slate-800 rounded-xs flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs font-mono">
                    <span className="font-bold text-slate-100">{m.name}</span>
                    <span className="text-cyan-400">{m.width}x{m.height}</span>
                  </div>
                  <MapPreview map={m} />
                  <div className="text-[11px] font-mono text-orange-400">
                    {m.difficulty}
                  </div>
                  <p className="text-xs text-slate-400">{m.description}</p>
                </div>
                <button
                  onClick={() => onOpenStudio(m.id)}
                  className="w-full py-1.5 bg-slate-800 hover:bg-cyan-500 hover:text-slate-950 text-cyan-300 font-mono text-xs font-semibold rounded-xs border border-slate-700 transition-colors"
                >
                  TEST ON THIS MAP
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
};

