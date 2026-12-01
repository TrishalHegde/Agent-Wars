import React, { useState, useEffect, useRef } from "react";
import {
  Sparkles,
  HelpCircle,
  RotateCw,
  Flame,
  Shield,
  Zap,
  Eye,
  CheckCircle2,
  X,
  Compass,
  Award,
} from "lucide-react";
import { api } from "../services/api";
import { AstraAllotmentResult, QuizQuestion } from "../types/game";

interface AstraAllotmentModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAllotted?: (result: AstraAllotmentResult) => void;
}

const ASTRA_PALETTE: Record<
  string,
  { name: string; sanskrit: string; element: string; color: string; desc: string }
> = {
  agneyastra: {
    name: "Agneyastra",
    sanskrit: "आग्नेयास्त्र",
    element: "Primordial Fire",
    color: "#FF4500",
    desc: "Persistent 3x3 firestorm that burns and denies quadrants.",
  },
  varunastra: {
    name: "Varunastra",
    sanskrit: "वरुणास्त्र",
    element: "Oceanic Tides",
    color: "#00D2FF",
    desc: "Torrential deluge that douses flame zones and slows enemies.",
  },
  mohanastra: {
    name: "Mohanastra",
    sanskrit: "मोहनास्त्र",
    element: "Chrono-Illusion",
    color: "#D946EF",
    desc: "Spawns 2 holographic decoy bots that attract enemy target lock.",
  },
  vayavyastra: {
    name: "Vayavyastra",
    sanskrit: "वायव्यास्त्र",
    element: "Gale Kinetics",
    color: "#10B981",
    desc: "Violent gale blast that hurls foes back 3 tiles into obstacles.",
  },
  nagapasha: {
    name: "Nagapasha",
    sanskrit: "नागपाश",
    element: "Plasma Constriction",
    color: "#8B5CF6",
    desc: "Electromagnetic serpent coils that immobilize target for 3 ticks.",
  },
  brahmadanda: {
    name: "Brahmadanda",
    sanskrit: "ब्रह्मदण्ड",
    element: "Aegis Divinity",
    color: "#EAB308",
    desc: "Impenetrable resonant shield absorbing up to 60 projectile damage.",
  },
  manavastra: {
    name: "Manavastra",
    sanskrit: "मानवास्त्र",
    element: "Quantum Slipstream",
    color: "#EC4899",
    desc: "Quantum tunnel that instantly teleports a bot 4 tiles away.",
  },
  bhaumastra: {
    name: "Bhaumastra",
    sanskrit: "भौमास्त्र",
    element: "Tectonic Bulwark",
    color: "#B45309",
    desc: "Excavates dense stone walls blocking line-of-sight and movement.",
  },
  praswapastra: {
    name: "Praswapastra",
    sanskrit: "प्रस्वापास्त्र",
    element: "Somnolent Wave",
    color: "#6366F1",
    desc: "Neuro-digital sleep frequency putting enemies into deep slumber.",
  },
  aindrastra: {
    name: "Aindrastra",
    sanskrit: "ऐन्द्रास्त्र",
    element: "Chain Lightning",
    color: "#38BDF8",
    desc: "Chain-lightning strike (12 DMG) that arcs to one nearby enemy within 2 tiles.",
  },
};

const ASTRA_KEYS = Object.keys(ASTRA_PALETTE);

export const AstraAllotmentModal: React.FC<AstraAllotmentModalProps> = ({
  isOpen,
  onClose,
  onAllotted,
}) => {
  const [tab, setTab] = useState<"quiz" | "wheel">("quiz");
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [currentQIndex, setCurrentQIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [allotmentResult, setAllotmentResult] = useState<AstraAllotmentResult | null>(null);

  // Wheel state
  const [wheelRotation, setWheelRotation] = useState(0);
  const [isSpinning, setIsSpinning] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    if (isOpen) {
      api.getQuizQuestions().then((res) => {
        setQuestions(res.questions);
      }).catch(() => {});
      setAllotmentResult(null);
      setCurrentQIndex(0);
      setAnswers({});
    }
  }, [isOpen]);

  // Draw Canvas Wheel
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const radius = width / 2 - 12;
    const centerX = width / 2;
    const centerY = height / 2;
    const total = ASTRA_KEYS.length;
    const arc = (2 * Math.PI) / total;

    ctx.clearRect(0, 0, width, height);
    ctx.save();
    ctx.translate(centerX, centerY);
    ctx.rotate((wheelRotation * Math.PI) / 180);

    ASTRA_KEYS.forEach((key, i) => {
      const angle = i * arc;
      const data = ASTRA_PALETTE[key];

      ctx.beginPath();
      ctx.fillStyle = data.color + (i % 2 === 0 ? "DD" : "BB");
      ctx.moveTo(0, 0);
      ctx.arc(0, 0, radius, angle, angle + arc);
      ctx.lineTo(0, 0);
      ctx.fill();

      // Border line
      ctx.strokeStyle = "#0F141B";
      ctx.lineWidth = 2.5;
      ctx.stroke();

      // Text label inside slice
      ctx.save();
      ctx.rotate(angle + arc / 2);
      ctx.textAlign = "right";
      ctx.fillStyle = "#FFFFFF";
      ctx.font = "bold 11px monospace";
      ctx.shadowColor = "rgba(0,0,0,0.8)";
      ctx.shadowBlur = 4;
      ctx.fillText(data.name.toUpperCase(), radius - 18, 4);
      ctx.restore();
    });

    // Center Hub (Golden Chakra)
    ctx.beginPath();
    ctx.arc(0, 0, 24, 0, 2 * Math.PI);
    ctx.fillStyle = "#0F172A";
    ctx.fill();
    ctx.strokeStyle = "#F59E0B";
    ctx.lineWidth = 3;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(0, 0, 8, 0, 2 * Math.PI);
    ctx.fillStyle = "#F59E0B";
    ctx.fill();

    ctx.restore();
  }, [wheelRotation, tab]);

  if (!isOpen) return null;

  const handleSelectOption = (qid: string, optId: string) => {
    const updated = { ...answers, [qid]: optId };
    setAnswers(updated);
    if (currentQIndex < questions.length - 1) {
      setCurrentQIndex((prev) => prev + 1);
    } else {
      // Finished all questions!
      submitQuiz(updated);
    }
  };

  const submitQuiz = async (ans: Record<string, string>) => {
    setSubmitting(true);
    try {
      const res = await api.allotAstra({
        method: "quiz",
        quiz_answers: ans,
      });
      setAllotmentResult(res);
      onAllotted?.(res);
    } catch {
      // Fallback local result if network issue
      const fallback = ASTRA_PALETTE["agneyastra"];
      setAllotmentResult({
        astra: "agneyastra",
        name: fallback.name,
        sanskrit_name: fallback.sanskrit,
        element: fallback.element,
        affinity_title: "Incinerator of Frontlines",
        description: fallback.desc,
        tactical_role: "Area Denial & Damage Over Time",
        method: "quiz",
        allotted_at: new Date().toISOString(),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSpinWheel = () => {
    if (isSpinning) return;
    setIsSpinning(true);
    setAllotmentResult(null);

    // Pick a random target index
    const targetIndex = Math.floor(Math.random() * ASTRA_KEYS.length);
    const targetAstraKey = ASTRA_KEYS[targetIndex];

    const sliceDeg = 360 / ASTRA_KEYS.length;
    // Pointer is at the top (270 degrees in canvas coords, or rotate wheel so slice hits top)
    const extraRounds = 5 + Math.floor(Math.random() * 3);
    const finalAngle = extraRounds * 360 + (360 - targetIndex * sliceDeg - sliceDeg / 2);

    const startTime = performance.now();
    const duration = 4000;
    const startRotation = wheelRotation % 360;

    const animate = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      // Cubic ease out
      const ease = 1 - Math.pow(1 - progress, 3);
      const current = startRotation + (finalAngle - startRotation) * ease;
      setWheelRotation(current);

      if (progress < 1) {
        requestAnimationFrame(animate);
      } else {
        setIsSpinning(false);
        // Allot through API
        api.allotAstra({
          method: "random",
          selected_astra: targetAstraKey,
        }).then((res) => {
          setAllotmentResult(res);
          onAllotted?.(res);
        }).catch(() => {
          const fallback = ASTRA_PALETTE[targetAstraKey];
          setAllotmentResult({
            astra: targetAstraKey,
            name: fallback.name,
            sanskrit_name: fallback.sanskrit,
            element: fallback.element,
            affinity_title: "Destined Wielder",
            description: fallback.desc,
            tactical_role: "Tactical Specialist",
            method: "random",
            allotted_at: new Date().toISOString(),
          });
        });
      }
    };

    requestAnimationFrame(animate);
  };

  const currentQ = questions[currentQIndex];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4">
      <div className="bg-[#0A0E14] border border-cyan-500/40 rounded-xl max-w-2xl w-full shadow-[0_0_50px_rgba(6,182,212,0.2)] overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-[#0F141C] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/20 border border-cyan-400 flex items-center justify-center text-cyan-400">
              <Sparkles className="w-4 h-4 animate-pulse" />
            </div>
            <div>
              <h2 className="text-base font-mono font-bold text-slate-100 flex items-center gap-2">
                ASTRA ALLOTMENT CHAMBER
                <span className="text-[11px] font-normal px-2 py-0.5 bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 rounded">
                  ANCIENT VEDIC RITE
                </span>
              </h2>
              <p className="text-xs text-slate-400 font-mono">
                Attune your neural matrix with one of the 10 Supreme Celestial Astras
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-100 p-1.5 rounded-lg hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab Selector */}
        {!allotmentResult && (
          <div className="flex border-b border-slate-800 bg-[#0B0F14]">
            <button
              onClick={() => setTab("quiz")}
              className={`flex-1 py-3 text-xs font-mono font-bold flex items-center justify-center gap-2 border-b-2 transition ${
                tab === "quiz"
                  ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              <HelpCircle className="w-4 h-4" />
              TRIAL OF THE ASTRAS (QUIZ)
            </button>
            <button
              onClick={() => setTab("wheel")}
              className={`flex-1 py-3 text-xs font-mono font-bold flex items-center justify-center gap-2 border-b-2 transition ${
                tab === "wheel"
                  ? "border-amber-400 text-amber-300 bg-amber-500/5"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              <RotateCw className="w-4 h-4" />
              DIVINE WHEEL OF FATE (SPIN)
            </button>
          </div>
        )}

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto flex-1">
          {allotmentResult ? (
            /* Reveal Screen */
            <div className="text-center space-y-6 py-4 animate-in fade-in duration-500">
              <div className="inline-block p-4 rounded-full bg-cyan-500/10 border-2 border-cyan-400 shadow-[0_0_30px_rgba(6,182,212,0.4)]">
                <Award className="w-12 h-12 text-cyan-400 animate-bounce" />
              </div>

              <div className="space-y-1">
                <div className="text-xs font-mono tracking-widest text-slate-400 uppercase">
                  // DESTINED ASTRA REVEALED //
                </div>
                <h3 className="text-3xl font-extrabold font-mono text-cyan-300 tracking-wider">
                  {allotmentResult.name}
                </h3>
                <div className="text-lg font-serif text-amber-300">
                  {allotmentResult.sanskrit_name}
                </div>
                <div className="inline-block px-3 py-1 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-slate-300 mt-2">
                  AFFINITY: <span className="text-amber-400 font-bold">{allotmentResult.affinity_title}</span>
                </div>
              </div>

              <div className="bg-[#0F141C] border border-slate-800 p-4 rounded-lg text-left max-w-lg mx-auto space-y-2">
                <div className="flex items-center justify-between text-xs font-mono text-slate-400 border-b border-slate-800 pb-2">
                  <span>ELEMENT: <span className="text-cyan-400">{allotmentResult.element}</span></span>
                  <span>ROLE: <span className="text-emerald-400">{allotmentResult.tactical_role}</span></span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed font-sans pt-1">
                  {allotmentResult.description}
                </p>
              </div>

              <div className="flex items-center justify-center gap-3 pt-2">
                <button
                  onClick={() => {
                    setAllotmentResult(null);
                    setCurrentQIndex(0);
                    setAnswers({});
                  }}
                  className="px-4 py-2 border border-slate-700 hover:border-slate-500 text-xs font-mono text-slate-300 rounded"
                >
                  RE-TEST AFFINITY
                </button>
                <button
                  onClick={onClose}
                  className="px-6 py-2 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-slate-950 font-mono font-bold text-xs rounded shadow-lg shadow-cyan-500/20"
                >
                  EQUIP TO PROFILE &amp; ARENA
                </button>
              </div>
            </div>
          ) : tab === "quiz" ? (
            /* Quiz Mode */
            <div className="space-y-6">
              {questions.length > 0 && currentQ ? (
                <>
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs font-mono text-slate-400">
                      <span>QUESTION {currentQIndex + 1} OF {questions.length}</span>
                      <span>AFFINITY MATRIX</span>
                    </div>
                    {/* Progress Bar */}
                    <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                      <div
                        className="bg-cyan-400 h-full transition-all duration-300"
                        style={{ width: `${((currentQIndex + 1) / questions.length) * 100}%` }}
                      />
                    </div>
                  </div>

                  <div className="bg-[#0F141C] border border-slate-800 p-5 rounded-lg space-y-3">
                    <h3 className="text-base font-semibold text-slate-100 font-mono leading-snug">
                      "{currentQ.prompt}"
                    </h3>
                  </div>

                  <div className="space-y-2.5">
                    {currentQ.options.map((opt) => (
                      <button
                        key={opt.id}
                        onClick={() => handleSelectOption(currentQ.id, opt.id)}
                        disabled={submitting}
                        className="w-full text-left p-4 rounded-lg bg-slate-900/80 hover:bg-cyan-950/40 border border-slate-800 hover:border-cyan-500/60 transition group flex items-start gap-3"
                      >
                        <span className="w-6 h-6 rounded bg-slate-800 border border-slate-700 group-hover:border-cyan-400 group-hover:text-cyan-300 flex items-center justify-center text-xs font-mono font-bold text-slate-400 shrink-0">
                          {opt.id.toUpperCase()}
                        </span>
                        <span className="text-xs font-sans text-slate-300 group-hover:text-slate-100 leading-relaxed pt-0.5">
                          {opt.text}
                        </span>
                      </button>
                    ))}
                  </div>
                </>
              ) : (
                <div className="py-12 text-center text-slate-500 font-mono text-xs">
                  Loading Vedic Trial Inscriptions...
                </div>
              )}
            </div>
          ) : (
            /* Wheel Mode */
            <div className="space-y-6 text-center">
              <div className="relative inline-block mx-auto">
                {/* Pointer at top */}
                <div className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-2 z-20 w-0 h-0 border-l-[12px] border-l-transparent border-r-[12px] border-r-transparent border-t-[20px] border-t-amber-400 filter drop-shadow-[0_2px_8px_rgba(245,158,11,0.8)]" />
                
                <canvas
                  ref={canvasRef}
                  width={340}
                  height={340}
                  className="rounded-full shadow-[0_0_40px_rgba(0,0,0,0.8)] border-4 border-slate-800 bg-[#0B0F14]"
                />
              </div>

              <div>
                <button
                  onClick={handleSpinWheel}
                  disabled={isSpinning}
                  className={`px-8 py-3 rounded-lg font-mono font-bold text-xs uppercase tracking-wider transition shadow-lg ${
                    isSpinning
                      ? "bg-slate-800 text-slate-500 border border-slate-700 cursor-not-allowed"
                      : "bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 shadow-amber-500/20"
                  }`}
                >
                  {isSpinning ? "DIVINING DESTINY..." : "SPIN THE CHAKRA OF ASTRAS"}
                </button>
              </div>

              <p className="text-[11px] font-mono text-slate-500">
                10 Legendary Astras are inscribed upon the wheel. Fate determines your celestial bond.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
