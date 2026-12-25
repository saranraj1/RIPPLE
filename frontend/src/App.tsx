import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  Calendar,
  CheckCircle2,
  Database,
  Dumbbell,
  Flame,
  FlaskConical,
  Home,
  Info,
  Layers,
  MinusCircle,
  Play,
  Settings,
  ShieldCheck,
  Timer,
  Trash2,
  User,
  Utensils,
  Wallet,
  Wifi,
  WifiOff,
  Zap,
} from "lucide-react";
import { ConfirmCard } from "./components/ConfirmCard";
import { ConsentModal } from "./components/ConsentModal";
import { MicBar } from "./components/MicBar";
import { NutritionView } from "./components/NutritionView";
import { ProgressView } from "./components/ProgressView";
import { RippleWaves } from "./components/RippleWaves";
import { TrainView } from "./components/TrainView";
import {
  acceptConsent,
  confirmInterpretation,
  deleteAllData,
  fetchConstraintPromotions,
  fetchHealth,
  fetchPlanToday,
  interpretText,
  replanToday,
  respondConstraintPromotion,
  revokeConsent,
  startDemoSession,
  synthesizeTts,
} from "./services/api";
import type {
  ConstraintPromotion,
  InterpretResponse,
  PlanBundle,
  ResolvedMealItem,
  RippleExtractionProposal,
  StoredEvent,
} from "./types/api";

type TabKey = "living" | "nutrition" | "train" | "progress" | "settings";

const NAV_ITEMS: { key: TabKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: "living", label: "Living Plan", icon: Home },
  { key: "nutrition", label: "Nutrition", icon: Utensils },
  { key: "train", label: "Train", icon: Dumbbell },
  { key: "progress", label: "Progress", icon: BarChart3 },
  { key: "settings", label: "Settings", icon: Settings },
];

const WaveLogo: React.FC = () => (
  <svg width="26" height="18" viewBox="0 0 26 18" fill="none" aria-hidden="true">
    <path
      d="M2 12C5.5 12 6.5 4 10.5 4C14.5 4 15.5 14 19.5 14C22 14 23 9.5 24.5 8"
      stroke="#C6F94A"
      strokeWidth="3"
      strokeLinecap="round"
    />
  </svg>
);

export default function App() {
  const [tab, setTab] = useState<TabKey>("living");
  const [sarvamMode, setSarvamMode] = useState<"live" | "degraded_manual">("live");
  const [userLabel, setUserLabel] = useState<string | null>(null);
  const [consentAt, setConsentAt] = useState<string | null>(null);
  const [consentOpen, setConsentOpen] = useState(false);
  const pendingParseAfterConsentRef = useRef(false);
  const [snapshotHash, setSnapshotHash] = useState<string>("");
  const [events, setEvents] = useState<StoredEvent[]>([]);
  const [transcript, setTranscript] = useState("");
  const [parsing, setParsing] = useState(false);
  const [pending, setPending] = useState<InterpretResponse | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [planBundle, setPlanBundle] = useState<PlanBundle | null>(null);
  const [preferredExercises, setPreferredExercises] = useState<string[]>([]);
  const [promotions, setPromotions] = useState<ConstraintPromotion[]>([]);
  const [replanning, setReplanning] = useState(false);
  const [showRawEvents, setShowRawEvents] = useState(false);
  const [ttsBusy, setTtsBusy] = useState(false);
  const [ttsLabel, setTtsLabel] = useState("Listen · தமிழ்");
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const loadSession = async () => {
    setErrorMsg(null);
    const [h, s] = await Promise.all([fetchHealth(), startDemoSession()]);
    setSarvamMode(h.sarvam_mode);
    setUserLabel(s.label);
    setConsentAt(s.profile.consent_sarvam_at);
    setSnapshotHash(s.snapshot_hash);
    setEvents(s.events);
    setPreferredExercises(s.profile.standing_constraints?.preferred_exercises || []);
    const [pb, pr] = await Promise.all([fetchPlanToday(), fetchConstraintPromotions()]);
    setPlanBundle(pb);
    setPromotions(pr.items);
  };

  useEffect(() => {
    loadSession().catch((e) => setErrorMsg(e instanceof Error ? e.message : "Failed to connect to API."));
  }, []);

  const ensureConsent = () => {
    if (!consentAt) {
      setConsentOpen(true);
      return false;
    }
    return true;
  };

  const handleAcceptConsent = async () => {
    const res = await acceptConsent();
    setConsentAt(res.consent_sarvam_at);
    setConsentOpen(false);
    setStatusMsg("Consent recorded. Voice and Tanglish parsing enabled.");
    if (pendingParseAfterConsentRef.current && transcript.trim()) {
      pendingParseAfterConsentRef.current = false;
      await handleParse();
    } else {
      pendingParseAfterConsentRef.current = false;
    }
  };

  const handleRevokeConsent = async () => {
    setErrorMsg(null);
    await revokeConsent();
    setConsentAt(null);
    setStatusMsg("Consent revoked. External Sarvam AI calls are blocked (manual mode active).");
  };

  const handleParse = async () => {
    setParsing(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await interpretText(transcript.trim());
      if (res.status === "failed" || !res.proposal) {
        setErrorMsg("Could not extract valid JSON after retry. Please edit and try again.");
        return;
      }
      setPending(res);
    } catch (e) {
      const err = e as Error & { status?: number };
      if (err.status === 403) {
        pendingParseAfterConsentRef.current = true;
        setConsentOpen(true);
      } else {
        setErrorMsg(err.message);
      }
    } finally {
      setParsing(false);
    }
  };

  const [nutritionRefresh, setNutritionRefresh] = useState(0);

  const handleConfirm = async (edited: RippleExtractionProposal, syncedResolved?: ResolvedMealItem[]) => {
    if (!pending) return;
    setErrorMsg(null);
    const res = await confirmInterpretation(
      pending.interpretation_id,
      edited,
      syncedResolved ?? pending.resolved_meals
    );
    setSnapshotHash(res.snapshot_hash);
    setEvents(res.events);
    if (res.plan_bundle) {
      setPlanBundle(res.plan_bundle);
    }
    setPending(null);
    setTranscript("");
    setNutritionRefresh((n) => n + 1);
    fetchConstraintPromotions().then((pr) => setPromotions(pr.items)).catch(() => {});
    setStatusMsg(`Saved ${res.events_created.length} event(s). Plan & diff recalculated.`);
  };

  const handleToggleGym = async () => {
    if (!planBundle) return;
    setReplanning(true);
    try {
      const nextGymOk = !planBundle.plan.constraints.gym_ok;
      const pb = await replanToday({ gym_ok: nextGymOk });
      setPlanBundle(pb);
      setSnapshotHash(pb.snapshot_hash);
      fetchConstraintPromotions().then((pr) => setPromotions(pr.items)).catch(() => {});
      setStatusMsg(nextGymOk ? "Gym set to open — gym movements restored." : "Gym closed (R3) — swapped to home-suitable exercises.");
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not replan.");
    } finally {
      setReplanning(false);
    }
  };

  const handleListenTamil = async () => {
    if (!ensureConsent()) return;
    if (!planBundle) return;
    const summaryText =
      planBundle.plan.tamil_summary ||
      `இன்னைக்கு readiness ${planBundle.plan.readiness.level}. Workout ${Math.round(planBundle.plan.workout.estimated_min)} minutes. Dinner budget ${Math.round(planBundle.plan.dinner.budget_inr)} rupees.`;
    setTtsBusy(true);
    setTtsLabel("Synthesizing…");
    setErrorMsg(null);
    try {
      const res = await synthesizeTts(summaryText);
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
      const audio = new Audio(`data:audio/${res.codec};base64,${res.audio_base64}`);
      audioRef.current = audio;
      audio.onended = () => setTtsLabel(res.cached ? "Listen · தமிழ் (cached)" : "Listen · தமிழ்");
      setTtsLabel(res.cached ? "Playing (cached)…" : "Playing…");
      await audio.play();
      setStatusMsg(
        `Bulbul v3 TTS ready (${res.latency_ms} ms${res.cached ? ", SQLite cache hit" : ""}).`
      );
    } catch (e) {
      setTtsLabel("Listen · தமிழ்");
      setErrorMsg(e instanceof Error ? e.message : "TTS playback unavailable — text explanation remains visible.");
    } finally {
      setTtsBusy(false);
    }
  };

  const handlePromotionAction = async (
    promo: ConstraintPromotion,
    action: "accept" | "dismiss"
  ) => {
    setErrorMsg(null);
    try {
      const res = await respondConstraintPromotion({
        type: promo.type,
        value: promo.value,
        action,
      });
      setPromotions(res.promotions);
      if (res.plan_bundle) {
        setPlanBundle(res.plan_bundle);
        setSnapshotHash(res.plan_bundle.snapshot_hash);
      }
      setStatusMsg(
        action === "accept"
          ? `Promoted ${promo.label} to your standing default.`
          : `Dismissed suggestion for ${promo.label}.`
      );
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not update default constraint.");
    }
  };

  const handleDeleteAll = async () => {
    setErrorMsg(null);
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    await deleteAllData();
    setEvents([]);
    setPending(null);
    setPromotions([]);
    setPreferredExercises([]);
    setTranscript("");
    setConsentAt(null);
    setSnapshotHash("");
    await loadSession();
    setStatusMsg("All user data deleted and fresh demo session initialized.");
  };

  const todayLabel = new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date());

  return (
    <div className="relative min-h-screen bg-canvas text-ink">
      <RippleWaves />

      <div className="relative z-10 flex min-h-screen flex-col lg:flex-row">
        {/* Desktop Sidebar Rail */}
        <aside className="hidden w-56 shrink-0 flex-col border-r border-white/10 bg-rail/90 px-4 py-6 lg:flex">
          <div className="mb-8 flex items-center gap-2.5 px-2">
            <WaveLogo />
            <span className="text-lg font-bold tracking-tight text-ink">RIPPLE</span>
          </div>

          <nav className="space-y-1.5" aria-label="Primary navigation">
            {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
              const active = tab === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={`flex min-h-[44px] w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    active
                      ? "bg-volt font-semibold text-[#0A0F0D]"
                      : "text-ink-muted hover:bg-white/5 hover:text-ink"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{label}</span>
                </button>
              );
            })}
          </nav>

          <div className="mt-auto rounded-xl border border-white/10 bg-surface-inner p-3 text-xs">
            <p className="text-ink-muted">Sarvam Gateway</p>
            <p className="mt-1 flex items-center gap-1.5 font-medium text-ink">
              {sarvamMode === "live" ? (
                <Wifi className="h-3.5 w-3.5 text-volt" />
              ) : (
                <WifiOff className="h-3.5 w-3.5 text-amber" />
              )}
              {sarvamMode === "live" ? "Live API Mode" : "Manual Fallback"}
            </p>
            <p className="mt-1.5 truncate font-mono text-[10px] text-ink-muted tabular-nums">
              {snapshotHash ? `hash ${snapshotHash.slice(0, 10)}…` : "initializing…"}
            </p>
          </div>
        </aside>

        {/* Main Workspace */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Top Bar */}
          <header className="flex flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 lg:hidden">
                <WaveLogo />
                <span className="text-base font-bold text-ink">RIPPLE</span>
              </div>
              <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-surface px-3.5 py-1.5 text-xs text-ink">
                <Calendar className="h-3.5 w-3.5 text-ink-muted" />
                <span>{todayLabel}</span>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-volt/50 bg-volt/10 px-3 py-1 text-xs font-medium text-volt">
                <FlaskConical className="h-3.5 w-3.5" />
                Live session
              </span>
              <button
                type="button"
                aria-label="Notifications"
                className="flex h-9 w-9 items-center justify-center rounded-full border border-white/10 bg-surface text-ink-muted hover:text-ink"
              >
                <Bell className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setTab("settings")}
                aria-label="Profile & Settings"
                className="flex h-9 w-9 items-center justify-center rounded-full border border-white/15 bg-surface-inner text-ink-muted hover:text-ink"
              >
                <User className="h-4 w-4" />
              </button>
            </div>
          </header>

          {/* Mobile Navigation */}
          <nav className="flex gap-1.5 overflow-x-auto px-4 pb-2 lg:hidden" aria-label="Mobile navigation">
            {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
              const active = tab === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={`inline-flex min-h-[38px] shrink-0 items-center gap-1.5 rounded-full px-3.5 text-xs font-medium transition ${
                    active
                      ? "bg-volt font-semibold text-[#0A0F0D]"
                      : "border border-white/10 bg-surface text-ink-muted"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              );
            })}
          </nav>

          {/* Content */}
          <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-5 px-4 pb-8 pt-2 sm:px-6">
            {statusMsg && (
              <div className="rounded-xl border border-volt/35 bg-[#101E16] px-4 py-2.5 text-xs font-medium text-volt">
                {statusMsg}
              </div>
            )}
            {errorMsg && (
              <div className="rounded-xl border border-danger/35 bg-danger/10 px-4 py-2.5 text-xs font-medium text-danger">
                {errorMsg}
              </div>
            )}

            {/* Focused Confirm Input overlay when a proposal is pending */}
            {pending?.proposal && (
              <ConfirmCard
                key={pending.interpretation_id}
                proposal={pending.proposal}
                resolvedMeals={pending.resolved_meals}
                rawText={pending.raw_text}
                latencyMs={pending.latency_ms}
                onConfirm={handleConfirm}
                onCancel={() => setPending(null)}
              />
            )}

            {tab === "living" && !pending?.proposal && (
              <>
                {/* Hero Heading */}
                <div>
                  <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
                    Living <span className="text-volt">Plan</span>
                  </h1>
                  <div className="mt-2 h-1 w-20 rounded-full bg-volt" aria-hidden="true" />
                </div>

                {/* Unified Status & Constraints Strip (Live from Ripple Planner) */}
                {(() => {
                  const p = planBundle?.plan;
                  const level = p?.readiness.level || "green";
                  const levelColor =
                    level === "red"
                      ? "text-danger border-danger/40 bg-danger/10"
                      : level === "amber"
                      ? "text-amber border-amber/40 bg-amber/10"
                      : "text-volt border-volt/40 bg-volt/10";
                  return (
                    <div className="ripple-card grid grid-cols-1 divide-y divide-white/10 rounded-2xl sm:grid-cols-4 sm:divide-x sm:divide-y-0">
                      <div className="flex items-center gap-3 px-4 py-3.5">
                        <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border ${levelColor}`}>
                          <Activity className="h-4 w-4" />
                        </span>
                        <div className="min-w-0">
                          <p className={`text-xs font-semibold capitalize ${level === "red" ? "text-danger" : level === "amber" ? "text-amber" : "text-volt"}`}>
                            {level} Readiness
                          </p>
                          <p className="truncate text-xs text-ink-muted">
                            {p?.readiness.reasons.join(", ") || "Loading…"}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2.5 px-4 py-3.5">
                        <Timer className="h-4 w-4 shrink-0 text-volt" />
                        <span className="text-sm font-semibold text-ink tabular-nums">
                          {p ? `${p.constraints.time_min} min` : "—"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2.5 px-4 py-3.5">
                        <Wallet className="h-4 w-4 shrink-0 text-volt" />
                        <span className="text-sm font-semibold text-ink tabular-nums">
                          {p ? `₹${p.constraints.budget_inr} dinner` : "—"}
                        </span>
                      </div>
                      <button
                        type="button"
                        disabled={replanning || !p}
                        onClick={handleToggleGym}
                        className="flex items-center gap-2.5 px-4 py-3.5 text-left transition hover:bg-white/5 disabled:opacity-50"
                      >
                        <Dumbbell className={`h-4 w-4 shrink-0 ${p?.constraints.gym_ok ? "text-volt" : "text-amber"}`} />
                        <span className="text-sm font-semibold text-ink">
                          {p ? (p.constraints.gym_ok ? "Gym open (tap)" : "Gym closed · R3") : "—"}
                        </span>
                      </button>
                    </div>
                  );
                })()}

                {/* Standing Constraint Promotion banner (evolving context memory) */}
                {promotions.length > 0 && (
                  <div className="ripple-card-volt flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-3 text-xs">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <Zap className="h-4 w-4 shrink-0 text-volt" />
                      <span className="text-ink">{promotions[0].message}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handlePromotionAction(promotions[0], "dismiss")}
                        className="min-h-[34px] rounded-xl border border-white/15 bg-surface-inner px-3 font-medium text-ink-muted hover:text-ink"
                      >
                        Dismiss
                      </button>
                      <button
                        type="button"
                        onClick={() => handlePromotionAction(promotions[0], "accept")}
                        className="min-h-[34px] rounded-xl bg-volt px-3.5 font-semibold text-[#0A0F0D] hover:bg-volt-hover"
                      >
                        Make default
                      </button>
                    </div>
                  </div>
                )}

                {/* 3-Column Bento Grid (100% Live Deterministic Ripple Output) */}
                {planBundle && (
                  <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                    {/* Workout Card */}
                    <section className="ripple-card flex flex-col justify-between rounded-2xl p-5">
                      <div>
                        <div className="mb-3 flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Dumbbell className="h-4 w-4 text-volt" />
                            <h2 className="text-base font-semibold text-ink">Workout</h2>
                          </div>
                          <span className="rounded-full bg-volt/15 px-2 py-0.5 text-[10px] font-medium text-volt">
                            Live Planner
                          </span>
                        </div>

                        <div className="mb-4 flex items-baseline gap-2.5">
                          <span className="text-4xl font-bold text-volt tabular-nums">
                            {Math.round(planBundle.plan.workout.estimated_min)}
                          </span>
                          <span className="text-xl font-semibold text-ink">min</span>
                          {planBundle.diff.has_previous &&
                            planBundle.diff.workout_duration_min.from !== planBundle.diff.workout_duration_min.to && (
                              <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-xs text-ink-muted line-through tabular-nums">
                                {Math.round(planBundle.diff.workout_duration_min.from)} min
                              </span>
                            )}
                        </div>

                        {planBundle.plan.workout.superset_applied && (
                          <div className="mb-2.5 flex items-center justify-between rounded-xl border border-white/10 bg-surface-inner px-3 py-2 text-xs">
                            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                              <Zap className="h-3.5 w-3.5 text-volt" />
                              Superset Mode (R1)
                            </span>
                            <span className="inline-flex items-center gap-1 text-ink-muted tabular-nums">
                              ≤30 min fit
                              <Info className="h-3.5 w-3.5" />
                            </span>
                          </div>
                        )}

                        <div className="space-y-2">
                          {planBundle.plan.workout.items.slice(0, 4).map((ex) => (
                            <div
                              key={ex.id}
                              className="flex items-center justify-between rounded-xl border border-white/10 bg-surface-inner px-3.5 py-2.5"
                            >
                              <div className="min-w-0 pr-2">
                                <p className="flex items-center gap-1.5 truncate text-sm font-medium text-ink">
                                  <span className="truncate">{ex.name}</span>
                                  {ex.is_override && (
                                    <span className="shrink-0 rounded bg-amber/20 px-1.5 py-0.5 text-[9px] font-bold text-amber">
                                      R11
                                    </span>
                                  )}
                                </p>
                                <p className="truncate text-xs capitalize text-ink-muted">
                                  {ex.primary_muscles.join(" · ")}
                                </p>
                              </div>
                              <span className="shrink-0 rounded-lg border border-white/10 bg-canvas px-2.5 py-1 text-xs font-medium text-ink tabular-nums">
                                {ex.sets} × {ex.reps}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>

                      {(planBundle.plan.workout.excluded_by_pain.length > 0 ||
                        planBundle.plan.workout.removed_for_recovery.length > 0) && (
                        <div className="mt-4 flex items-center justify-between gap-2 rounded-xl border border-danger/35 bg-danger/10 px-3.5 py-2.5 text-xs">
                          <div className="flex min-w-0 flex-1 items-center gap-2 font-medium text-danger">
                            <MinusCircle className="h-4 w-4 shrink-0" />
                            <span className="truncate">
                              Removed:{" "}
                              {planBundle.plan.workout.excluded_by_pain[0] ||
                                planBundle.plan.workout.removed_for_recovery[0]}
                            </span>
                          </div>
                          <span className="shrink-0 rounded bg-danger/20 px-1.5 py-0.5 text-[10px] font-bold text-danger">
                            {planBundle.plan.workout.excluded_by_pain.length > 0 ? "R8" : "R2"}
                          </span>
                        </div>
                      )}
                    </section>

                    {/* Dinner Card */}
                    <section className="ripple-card flex flex-col justify-between rounded-2xl p-5">
                      <div>
                        <div className="mb-3 flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Utensils className="h-4 w-4 text-volt" />
                            <h2 className="text-base font-semibold text-ink">Dinner</h2>
                          </div>
                          <span className="rounded-full bg-volt/15 px-2 py-0.5 text-[10px] font-medium text-volt">
                            Live Planner
                          </span>
                        </div>

                        <div className="mb-4 flex items-baseline gap-2.5">
                          <span className="text-4xl font-bold text-volt tabular-nums">
                            ₹{Math.round(planBundle.plan.dinner.approx_price_inr)}
                          </span>
                          {planBundle.diff.has_previous &&
                            planBundle.diff.dinner_price_inr.from !== planBundle.diff.dinner_price_inr.to && (
                              <span className="text-lg text-ink-muted line-through tabular-nums">
                                ₹{Math.round(planBundle.diff.dinner_price_inr.from)}
                              </span>
                            )}
                        </div>

                        <div className="mb-3 flex items-center gap-2 rounded-xl border border-white/10 bg-surface-inner px-3 py-2 text-xs text-ink-muted">
                          <Wallet className="h-3.5 w-3.5 text-volt" />
                          <span className="tabular-nums">
                            Approx. budget ≤ ₹{Math.round(planBundle.plan.dinner.budget_inr)}
                          </span>
                        </div>

                        <ul className="space-y-2">
                          {planBundle.plan.dinner.items.map((item) => (
                            <li
                              key={item.food_id}
                              className="flex items-center justify-between rounded-xl border border-white/10 bg-surface-inner px-3.5 py-2.5 text-sm text-ink"
                            >
                              <span>
                                {item.name}{" "}
                                <span className="text-xs text-ink-muted">({item.unit})</span>
                              </span>
                              <span className="inline-flex items-center gap-2 text-xs text-ink-muted tabular-nums">
                                ≈₹{Math.round(item.approx_price_inr)}
                                <CheckCircle2 className="h-4 w-4 shrink-0 text-volt" />
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-surface-inner px-3.5 py-2.5 text-xs text-ink-muted tabular-nums">
                        <span className="inline-flex items-center gap-1 text-ink">
                          <Flame className="h-3.5 w-3.5 text-amber" />
                          {planBundle.plan.dinner.macros.kcal} kcal
                        </span>
                        <span>P {planBundle.plan.dinner.macros.protein_g} g</span>
                        <span>C {planBundle.plan.dinner.macros.carbs_g} g</span>
                        <span>F {planBundle.plan.dinner.macros.fat_g} g</span>
                      </div>
                    </section>

                    {/* Plan Diff & Why Card */}
                    <section className="ripple-card-volt flex flex-col justify-between rounded-2xl p-5">
                      <div>
                        <div className="mb-3 flex items-center gap-2">
                          <Layers className="h-4 w-4 text-volt" />
                          <h2 className="text-base font-semibold text-ink">Plan Diff &amp; Why</h2>
                        </div>

                        <div className="mb-3 space-y-2">
                          <div className="flex items-center justify-between gap-2 rounded-xl border border-white/10 bg-surface-inner px-3.5 py-2.5 text-xs">
                            <span className="inline-flex shrink-0 items-center gap-2 font-medium text-ink">
                              <Dumbbell className="h-3.5 w-3.5 text-volt" />
                              Workout
                            </span>
                            {Math.round(planBundle.diff.workout_duration_min.from) !==
                            Math.round(planBundle.diff.workout_duration_min.to) ? (
                              <span className="whitespace-nowrap tabular-nums">
                                <span className="text-ink-muted">
                                  {Math.round(planBundle.diff.workout_duration_min.from)} min
                                </span>{" "}
                                <span className="mx-1 text-volt">→</span>{" "}
                                <strong className="text-ink">
                                  {Math.round(planBundle.diff.workout_duration_min.to)} min
                                </strong>
                              </span>
                            ) : (
                              <span className="whitespace-nowrap text-ink-muted tabular-nums">
                                {Math.round(planBundle.diff.workout_duration_min.to)} min
                              </span>
                            )}
                          </div>
                          <div className="flex items-center justify-between gap-2 rounded-xl border border-white/10 bg-surface-inner px-3.5 py-2.5 text-xs">
                            <span className="inline-flex shrink-0 items-center gap-2 font-medium text-ink">
                              <Utensils className="h-3.5 w-3.5 text-volt" />
                              Dinner
                            </span>
                            {Math.round(planBundle.diff.dinner_price_inr.from) !==
                            Math.round(planBundle.diff.dinner_price_inr.to) ? (
                              <span className="whitespace-nowrap tabular-nums">
                                <span className="text-ink-muted">
                                  ₹{Math.round(planBundle.diff.dinner_price_inr.from)}
                                </span>{" "}
                                <span className="mx-1 text-volt">→</span>{" "}
                                <strong className="text-ink">
                                  ₹{Math.round(planBundle.diff.dinner_price_inr.to)}
                                </strong>
                              </span>
                            ) : (
                              <span className="whitespace-nowrap text-ink-muted tabular-nums">
                                ₹{Math.round(planBundle.diff.dinner_price_inr.to)}
                              </span>
                            )}
                          </div>
                        </div>

                        <div className="mb-3 flex items-center gap-2 rounded-xl border border-volt/25 bg-[#101E16] px-3 py-2 text-[11px] text-ink-muted">
                          <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-volt" />
                          <span className="font-semibold text-volt">Preserved</span>
                          <span className="truncate">{planBundle.plan.preserved.join(" · ")}</span>
                        </div>

                        <div className="relative max-h-44 space-y-3 overflow-y-auto pl-5 text-xs">
                          <span className="absolute bottom-2 left-1.5 top-2 w-px bg-volt/35" aria-hidden="true" />
                          {planBundle.trace.map((tr, i) => (
                            <div key={`${tr.rule_id}-${i}`} className="relative">
                              <span className="absolute -left-5 top-1 h-2.5 w-2.5 rounded-full bg-volt" />
                              <p className="mb-0.5 flex items-center gap-1.5">
                                <span className="rounded bg-volt/15 px-1.5 py-0.5 text-[10px] font-bold text-volt">
                                  {tr.rule_id}
                                </span>
                                <span className="font-semibold capitalize text-ink">
                                  {tr.domain.replace("_", " ")}
                                </span>
                              </p>
                              <p className="text-ink-muted">{tr.effect}</p>
                            </div>
                          ))}
                        </div>
                      </div>

                      <button
                        type="button"
                        disabled={ttsBusy}
                        onClick={handleListenTamil}
                        className="mt-4 flex min-h-[44px] w-full items-center justify-center gap-2.5 rounded-full bg-volt px-4 py-2.5 text-sm font-semibold text-[#0A0F0D] transition hover:bg-volt-hover disabled:opacity-50"
                      >
                        <Play className="h-4 w-4 fill-current" />
                        <span>{ttsLabel}</span>
                      </button>
                    </section>
                  </div>
                )}

                {/* Collapsible Event Log (default closed for clean Living Plan view) */}
                <section className="ripple-card rounded-2xl px-4 py-3">
                  <button
                    type="button"
                    onClick={() => setShowRawEvents((v) => !v)}
                    className="flex w-full flex-wrap items-center justify-between gap-2 text-left text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <Database className="h-4 w-4 text-volt" />
                      <span className="font-semibold text-ink">
                        {showRawEvents ? "Hide raw event log" : "Show raw event log"}{" "}
                        <span className="text-ink-muted tabular-nums">({events.length})</span>
                      </span>
                      <span className="rounded-full bg-volt/15 px-2 py-0.5 text-[10px] font-medium text-volt">
                        Real SQLite
                      </span>
                    </div>
                    <span className="font-mono text-[10px] text-ink-muted tabular-nums">
                      {snapshotHash ? `snapshot ${snapshotHash.slice(0, 12)}…` : "—"}
                    </span>
                  </button>
                  {showRawEvents && (
                    <div className="mt-3">
                      {events.length === 0 ? (
                        <p className="text-xs text-ink-muted">
                          No live events committed yet — speak or tap a Tanglish chip below to test Saaras v4 + 105B extraction.
                        </p>
                      ) : (
                        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {events.slice(0, 6).map((ev) => (
                            <li
                              key={ev.id}
                              className="rounded-xl border border-white/10 bg-surface-inner px-3 py-2 text-[11px]"
                            >
                              <div className="mb-1 flex items-center justify-between">
                                <span className="font-semibold text-volt">{ev.event_type}</span>
                                <span className="text-ink-muted">{ev.provenance}</span>
                              </div>
                              <p className="truncate font-mono text-ink-muted">{JSON.stringify(ev.payload)}</p>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </section>
              </>
            )}

            {tab === "nutrition" && !pending?.proposal && <NutritionView refreshToken={nutritionRefresh} />}

            {tab === "train" && !pending?.proposal && (
              <TrainView
                planBundle={planBundle}
                preferredExercises={preferredExercises}
                onPreferredSaved={(ids, nextPlan) => {
                  setPreferredExercises(ids);
                  setPlanBundle(nextPlan);
                  setSnapshotHash(nextPlan.snapshot_hash);
                }}
                onNotify={(msg) => setStatusMsg(msg)}
              />
            )}

            {tab === "progress" && !pending?.proposal && <ProgressView />}

            {tab === "settings" && !pending?.proposal && (
              <div className="ripple-card space-y-4 rounded-2xl p-6">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-ink">Settings &amp; Privacy</h2>
                    <p className="text-xs text-ink-muted">Active session: {userLabel || "Loading…"}</p>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                      sarvamMode === "live"
                        ? "border-volt/40 bg-volt/10 text-volt"
                        : "border-amber/40 bg-amber/10 text-amber"
                    }`}
                  >
                    {sarvamMode === "live" ? (
                      <Wifi className="h-3.5 w-3.5" />
                    ) : (
                      <WifiOff className="h-3.5 w-3.5" />
                    )}
                    {sarvamMode === "live" ? "Sarvam API: Live" : "Sarvam API: Manual Fallback"}
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-surface-inner p-4 text-xs">
                  <div>
                    <p className="font-medium text-ink">Sarvam AI Consent</p>
                    <p className="text-ink-muted">
                      {consentAt ? `Granted at ${consentAt}` : "Not granted yet (manual mode only)"}
                    </p>
                  </div>
                  {consentAt ? (
                    <button
                      type="button"
                      onClick={handleRevokeConsent}
                      className="min-h-[40px] rounded-xl border border-amber/40 bg-amber/10 px-4 py-2 text-xs font-semibold text-amber hover:bg-amber/20"
                    >
                      Revoke Consent
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConsentOpen(true)}
                      className="min-h-[40px] rounded-xl bg-volt px-4 py-2 text-xs font-semibold text-[#0A0F0D]"
                    >
                      Review Consent
                    </button>
                  )}
                </div>
                <button
                  type="button"
                  onClick={handleDeleteAll}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-danger/40 bg-danger/10 px-4 py-2.5 text-sm font-medium text-danger hover:bg-danger/20"
                >
                  <Trash2 className="h-4 w-4" />
                  Delete All My Data
                </button>
              </div>
            )}

            {/* Persistent Bottom Voice / Text Input Dock */}
            <div className="mt-auto pt-2">
              <MicBar
                transcript={transcript}
                onTranscriptChange={setTranscript}
                onParse={handleParse}
                parsing={parsing}
                showChips={tab === "living" && !pending?.proposal}
                ensureConsent={ensureConsent}
              />
            </div>
          </main>
        </div>
      </div>

      <ConsentModal
        open={consentOpen}
        onAccept={handleAcceptConsent}
        onManualOnly={() => {
          setConsentOpen(false);
          setStatusMsg("Manual-only mode active. External Sarvam AI calls are blocked.");
        }}
      />
    </div>
  );
}
