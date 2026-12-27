import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeftRight,
  Check,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  LayoutGrid,
  List,
  Mic,
  Play,
  Plus,
  Search,
  SlidersHorizontal,
  Timer,
  X,
} from "lucide-react";
import { ExerciseGuideDrawer, type GuideExerciseInput } from "./ExerciseGuideDrawer";
import { ExerciseVisual } from "./ExerciseVisual";
import { MuscleMap } from "./MuscleMap";
import { WorkoutCoachPanel } from "./WorkoutCoachPanel";
import {
  clearSafetyFlag,
  fetchExercises,
  fetchLastLoggedExercises,
  flagSafetyPain,
  logWorkoutSet,
  savePreferredExercises,
  submitFeedback,
  type LastLoggedExercise,
} from "../services/api";
import { t } from "../i18n/uiStrings";
import type {
  ExerciseCatalogItem,
  ExerciseSubstitute,
  MuscleStateResponse,
  PlanBundle,
  WorkoutItem,
} from "../types/api";

interface Props {
  planBundle: PlanBundle | null;
  muscleState?: MuscleStateResponse | null;
  swaps?: Record<string, number>;
  onSwapChange?: (exerciseId: string, nextIdx: number) => void;
  preferredExercises: string[];
  xrayMode?: boolean;
  sarvamMode?: "live" | "degraded_manual";
  hasConsent?: boolean;
  preferredLanguage?: string;
  uiLang?: string;
  preferredLanguageLabel?: string;
  onRequireConsent?: () => void;
  onPreferredSaved: (ids: string[], nextPlan: PlanBundle) => void;
  onPlanUpdated?: (nextPlan: PlanBundle) => void;
  onCoachText?: (text: string) => void;
  onNotify: (msg: string) => void;
}

type EquipFilter = "all" | "bodyweight" | "home" | "gym";

export const TrainView: React.FC<Props> = ({
  planBundle,
  muscleState = null,
  swaps: controlledSwaps,
  onSwapChange,
  preferredExercises,
  xrayMode = false,
  sarvamMode = "live",
  hasConsent = false,
  preferredLanguage = "ta-IN",
  uiLang = "en-IN",
  preferredLanguageLabel = "தமிழ்",
  onRequireConsent,
  onPreferredSaved,
  onPlanUpdated,
  onCoachText,
  onNotify,
}) => {
  const [doneExercises, setDoneExercises] = useState<Record<string, boolean>>({});
  const [pendingExercises, setPendingExercises] = useState<Record<string, boolean>>({});
  const [weightOpen, setWeightOpen] = useState<Record<string, boolean>>({});
  const [weightDraft, setWeightDraft] = useState<Record<string, string>>({});
  const [repsDraft, setRepsDraft] = useState<Record<string, string>>({});
  const [lastLogged, setLastLogged] = useState<Record<string, LastLoggedExercise>>({});
  const [lastLoggedError, setLastLoggedError] = useState<string | null>(null);
  const [restSec, setRestSec] = useState<number>(0);
  const [localSwaps, setLocalSwaps] = useState<Record<string, number>>({});
  const swaps = controlledSwaps ?? localSwaps;
  const [guideExercise, setGuideExercise] = useState<GuideExerciseInput | null>(null);

  // Calm Focus Mode (1 exercise at a time)
  const [focusOpen, setFocusOpen] = useState(false);
  const [focusIdx, setFocusIdx] = useState(0);
  const [hurtsPickerOpen, setHurtsPickerOpen] = useState(false);
  const [hurtsBusy, setHurtsBusy] = useState(false);
  const [editingDone, setEditingDone] = useState<Record<string, boolean>>({});

  // Progressive disclosure toggles (all collapsed by default)
  const [showMap, setShowMap] = useState(false);
  const [showCoach, setShowCoach] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);

  // Exercise library preference picker state
  const [catalog, setCatalog] = useState<ExerciseCatalogItem[]>([]);
  const [loadingCatalog, setLoadingCatalog] = useState(false);
  const [draftPref, setDraftPref] = useState<string[]>(preferredExercises);
  const [search, setSearch] = useState("");
  const [equipFilter, setEquipFilter] = useState<EquipFilter>("all");
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [savingPref, setSavingPref] = useState(false);
  const onNotifyRef = useRef(onNotify);
  const catalogFetchAttemptedRef = useRef(false);
  const activePlanIdRef = useRef(planBundle?.plan_id);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!focusOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setFocusOpen(false);
        setHurtsPickerOpen(false);
        setRestSec(0);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [focusOpen]);

  const handleCloseGuide = useCallback(() => setGuideExercise(null), []);

  useEffect(() => {
    onNotifyRef.current = onNotify;
  }, [onNotify]);

  useEffect(() => {
    activePlanIdRef.current = planBundle?.plan_id;
    setDoneExercises({});
    setPendingExercises({});
    setEditingDone({});
    setHurtsPickerOpen(false);
    setLocalSwaps({});
    setFocusIdx(0);
  }, [planBundle?.plan_id]);

  const loadLastLogged = useCallback(() => {
    setLastLoggedError(null);
    return fetchLastLoggedExercises()
      .then((res) => {
        if (mountedRef.current) {
          setLastLogged(res.items || {});
          setLastLoggedError(null);
        }
      })
      .catch(() => {
        if (mountedRef.current) {
          setLastLogged({});
          setLastLoggedError("Could not load previous workout history.");
        }
      });
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLastLoggedError(null);
    fetchLastLoggedExercises()
      .then((res) => {
        if (!cancelled) {
          setLastLogged(res.items || {});
          setLastLoggedError(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLastLogged({});
          setLastLoggedError("Could not load previous workout history.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [planBundle?.plan_id]);

  useEffect(() => {
    setDraftPref(preferredExercises);
  }, [preferredExercises]);

  useEffect(() => {
    if (!pickerOpen) {
      catalogFetchAttemptedRef.current = false;
      return;
    }
    if (catalog.length > 0 || catalogFetchAttemptedRef.current) return;
    let cancelled = false;
    catalogFetchAttemptedRef.current = true;
    setLoadingCatalog(true);
    fetchExercises()
      .then((res) => {
        if (!cancelled) setCatalog(res.items);
      })
      .catch((e) => {
        if (!cancelled) {
          onNotifyRef.current(e instanceof Error ? e.message : "Could not load exercise library.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingCatalog(false);
      });
    return () => {
      cancelled = true;
    };
  }, [pickerOpen, catalog.length]);

  // Rest timer (single interval while active, auto-clears on unmount or reset)
  const timerActive = restSec > 0;
  useEffect(() => {
    if (!timerActive) return;
    const t = window.setInterval(() => setRestSec((s) => Math.max(0, s - 1)), 1000);
    return () => window.clearInterval(t);
  }, [timerActive]);

  useEffect(() => {
    return () => {
      setRestSec(0);
    };
  }, []);

  const filteredCatalog = useMemo(() => {
    const q = search.trim().toLowerCase();
    return catalog.filter((ex) => {
      if (equipFilter === "bodyweight" && !ex.equipment.includes("bodyweight")) return false;
      if (equipFilter === "home" && !ex.home_suitable) return false;
      if (equipFilter === "gym" && !ex.equipment.includes("gym_full")) return false;
      if (!q) return true;
      return (
        ex.name.toLowerCase().includes(q) ||
        ex.movement_pattern.toLowerCase().includes(q) ||
        ex.equipment.some((eq) => eq.toLowerCase().includes(q))
      );
    });
  }, [catalog, search, equipFilter]);

  if (!planBundle) {
    return (
      <div className="ripple-card rounded-2xl p-6 text-sm text-ink-muted">
        Loading today&apos;s workout plan…
      </div>
    );
  }

  const { workout } = planBundle.plan;
  const totalExercises = workout.items.length;

  const getActiveExercise = (ex: WorkoutItem): { active: WorkoutItem | ExerciseSubstitute; isSwapped: boolean } => {
    const subs = ex.substitutes ?? [];
    const idx = swaps[ex.id] ?? 0;
    if (idx === 0 || subs.length === 0) return { active: ex, isSwapped: false };
    const picked = subs[(idx - 1) % subs.length];
    return { active: picked, isSwapped: true };
  };

  const doneCount = workout.items.filter((ex) => {
    const { active } = getActiveExercise(ex);
    return Boolean(doneExercises[active.id]);
  }).length;
  const allDone = totalExercises > 0 && doneCount >= totalExercises;

  const handleSwap = async (ex: WorkoutItem) => {
    const subs = ex.substitutes ?? [];
    if (subs.length === 0) return;
    const nextIdx = ((swaps[ex.id] ?? 0) + 1) % (subs.length + 1);
    if (onSwapChange) {
      onSwapChange(ex.id, nextIdx);
    } else {
      setLocalSwaps((prev) => ({ ...prev, [ex.id]: nextIdx }));
    }
    const nextEx = nextIdx === 0 ? ex : subs[nextIdx - 1];
    try {
      await submitFeedback({
        plan_id: planBundle.plan_id,
        target_type: "exercise_swap",
        target_id: nextEx.id,
        action: "accept",
      });
    } catch {
      // Non-blocking feedback
    }
    onNotify(`Swapped ${ex.name} → ${nextEx.name}.`);
  };

  const handleLogDone = async (
    activeId: string,
    activeName: string,
    opts?: { allowUpdate?: boolean }
  ): Promise<boolean> => {
    const submittedPlanId = planBundle.plan_id;
    if (pendingExercises[activeId]) return false;
    if (doneExercises[activeId] && !opts?.allowUpdate) return true;
    const rawW = (weightDraft[activeId] || "").trim();
    const rawR = (repsDraft[activeId] || "").trim();
    const weightKg = rawW === "" ? null : Number(rawW);
    const repsVal = rawR === "" ? null : Math.round(Number(rawR));

    if (weightKg !== null && (!Number.isFinite(weightKg) || weightKg < 0 || weightKg > 500)) {
      onNotify("Weight must be between 0 and 500 kg.");
      return false;
    }
    if (repsVal !== null && (!Number.isFinite(repsVal) || repsVal < 1 || repsVal > 100)) {
      onNotify("Reps must be between 1 and 100.");
      return false;
    }

    setPendingExercises((prev) => ({ ...prev, [activeId]: true }));
    setDoneExercises((prev) => ({ ...prev, [activeId]: true }));
    try {
      await logWorkoutSet(submittedPlanId, {
        exercise_id: activeId,
        set_num: 1,
        reps: repsVal,
        weight_kg: weightKg,
        completed: true,
      });
      if (!mountedRef.current || activePlanIdRef.current !== submittedPlanId) return true;
      fetchLastLoggedExercises()
        .then((res) => {
          if (mountedRef.current && activePlanIdRef.current === submittedPlanId) {
            setLastLogged(res.items || {});
          }
        })
        .catch(() => {});
      onNotify(`Logged ${activeName}.`);
      return true;
    } catch (e) {
      if (activePlanIdRef.current !== submittedPlanId) return false;
      setDoneExercises((prev) => {
        const copy = { ...prev };
        delete copy[activeId];
        return copy;
      });
      onNotify(e instanceof Error ? e.message : "Could not log exercise.");
      return false;
    } finally {
      if (activePlanIdRef.current === submittedPlanId) {
        setPendingExercises((prev) => {
          const copy = { ...prev };
          delete copy[activeId];
          return copy;
        });
      }
    }
  };

  const handleHurts = async (regionRaw: string) => {
    const region = (regionRaw || "shoulder").toLowerCase().trim();
    try {
      const next = await flagSafetyPain(region);
      onPlanUpdated?.(next);
      onNotify(`Got it — protecting your ${region} and swapping safely.`);
      setFocusIdx(0);
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Could not flag pain.");
    }
  };

  const handleTogglePref = (id: string) => {
    setDraftPref((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleSavePrefs = async (nextIds: string[]) => {
    setSavingPref(true);
    try {
      const res = await savePreferredExercises(nextIds);
      onPreferredSaved(res.preferred_exercises, res.plan_bundle);
      setPickerOpen(false);
      onNotify(
        res.preferred_exercises.length === 0
          ? "Exercise filter cleared."
          : `Saved ${res.preferred_exercises.length} preferred exercise(s).`
      );
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Could not save preferences.");
    } finally {
      setSavingPref(false);
    }
  };

  const openGuide = (ex: WorkoutItem, active: WorkoutItem | ExerciseSubstitute, isSwapped: boolean) => {
    setGuideExercise({
      id: active.id,
      name: active.name,
      movement_pattern: active.movement_pattern ?? ex.movement_pattern,
      equipment: active.equipment ?? ex.equipment,
      primary_muscles: active.primary_muscles,
      secondary_muscles: active.secondary_muscles,
      cues: active.cues,
      sets: ex.sets,
      reps: ex.reps,
      rir: ex.rir,
      is_override: !isSwapped && ex.is_override,
      override_reason: !isSwapped ? ex.override_reason : null,
    });
  };

  const focusEx = workout.items[Math.min(focusIdx, Math.max(0, totalExercises - 1))];
  const focusResolved = focusEx ? getActiveExercise(focusEx) : null;
  const focusLast = focusResolved ? lastLogged[focusResolved.active.id] : undefined;

  return (
    <div className="space-y-4 pb-28">
      {/* 1. Calm Workout Header + Counter + Primary Start Button */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            {workout.focus}
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-ink-muted tabular-nums">
            <span>
              {Math.round(workout.estimated_min)} min ·{" "}
              <span className="font-medium text-ink">
                {doneCount} of {totalExercises} done
              </span>
            </span>
            {workout.rotation && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                  workout.rotation.missed_day
                    ? "bg-[#241C12] text-ember"
                    : "bg-surface-inner text-ink-muted"
                }`}
              >
                {workout.rotation.note}
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(workout.pain_regions?.length ?? 0) > 0 && (
            <button
              type="button"
              onClick={async () => {
                try {
                  const next = await clearSafetyFlag();
                  onPlanUpdated?.(next);
                  onNotify("Pain flag cleared — workout updated.");
                } catch (e) {
                  onNotify(e instanceof Error ? e.message : "Could not clear pain flag.");
                }
              }}
              className="inline-flex min-h-[38px] items-center gap-1.5 rounded-full border border-danger/45 bg-danger/10 px-3.5 text-xs font-semibold text-danger hover:bg-danger/20"
            >
              <AlertTriangle className="h-3.5 w-3.5" />
              Clear pain ({workout.pain_regions?.join(", ")})
            </button>
          )}
          {totalExercises > 0 && (
            <button
              type="button"
              onClick={() => {
                setFocusIdx(0);
                setFocusOpen(true);
              }}
              className="inline-flex min-h-[40px] items-center gap-2 rounded-lg bg-ember px-5 text-xs font-semibold text-[#140E05] transition hover:bg-ember-hover"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              {t(uiLang, "cta.startWorkout")}
            </button>
          )}
        </div>
      </div>

      {/* Warm closing line when all exercises are complete */}
      {allDone && (
        <div className="flex items-center gap-2 rounded-xl bg-sage-soft px-4 py-3 text-sm font-medium text-sage">
          <Check className="h-4 w-4 shrink-0 stroke-[3]" />
          <span>You showed up today — that&apos;s what counts.</span>
        </div>
      )}

      {lastLoggedError && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-ember/35 bg-surface px-4 py-2.5 text-xs text-ink-muted">
          <span>{lastLoggedError}</span>
          <button
            type="button"
            onClick={() => void loadLastLogged()}
            className="shrink-0 rounded-md bg-surface-inner px-2.5 py-1 text-xs font-semibold text-ember hover:bg-canvas"
          >
            Retry
          </button>
        </div>
      )}

      {/* 2. Thin 2px workout progress hairline */}
      {totalExercises > 0 && (
        <div
          aria-hidden="true"
          className="h-[2px] w-full overflow-hidden rounded-full bg-surface-inner"
        >
          <div
            className={`h-full transition-all duration-300 motion-reduce:transition-none ${
              allDone ? "bg-sage" : "bg-ember"
            }`}
            style={{ width: `${Math.round((doneCount / totalExercises) * 100)}%` }}
          />
        </div>
      )}

      {/* Clean Exercise List (1 exercise · 1 tap · optional tucked weight/reps) */}
      <div className="space-y-2.5">
        {workout.items.map((ex) => {
          const { active, isSwapped } = getActiveExercise(ex);
          const hasSubs = (ex.substitutes ?? []).length > 0;
          const isDone = Boolean(doneExercises[active.id]);
          const isPending = Boolean(pendingExercises[active.id]);
          const last = lastLogged[active.id];
          const wOpen = Boolean(weightOpen[active.id]);

          return (
            <div key={ex.id} className="ripple-card rounded-xl p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openGuide(ex, active, isSwapped)}
                      className="text-left text-base font-semibold text-ink hover:text-ember"
                    >
                      {active.name}
                    </button>
                    {isSwapped && (
                      <span className="rounded bg-surface-inner px-1.5 py-0.5 text-[11px] font-medium text-ink-muted">
                        Swapped
                      </span>
                    )}
                    {!isSwapped && ex.is_override && xrayMode && (
                      <span className="rounded bg-ember/15 px-1.5 py-0.5 text-[11px] font-semibold text-ember">
                        R11
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-ink-muted tabular-nums">
                    {ex.sets} × {ex.reps}
                  </p>
                  {last && (
                    <p className="mt-1 text-xs text-ink-muted">
                      {last.cue}
                      {last.is_synthetic ? (
                        <span className="ml-1.5 rounded bg-surface-inner px-1.5 py-0.5 text-[10px] uppercase tracking-wider">
                          Demo
                        </span>
                      ) : null}
                    </p>
                  )}
                </div>

                <button
                  type="button"
                  aria-label={isDone ? `Edit or undo ${active.name}` : `Mark ${active.name} done`}
                  aria-expanded={isDone ? Boolean(editingDone[active.id]) : undefined}
                  disabled={isPending}
                  onClick={() => {
                    if (isDone) {
                      setEditingDone((prev) => ({ ...prev, [active.id]: !prev[active.id] }));
                    } else {
                      void handleLogDone(active.id, active.name);
                    }
                  }}
                  className={`inline-flex min-h-[38px] shrink-0 items-center gap-1.5 rounded-lg px-3.5 text-xs font-semibold transition disabled:opacity-60 ${
                    isDone
                      ? "bg-sage text-[#0F170D] hover:bg-sage/90"
                      : "bg-surface-inner text-ink hover:bg-sage/20 hover:text-sage"
                  }`}
                >
                  <Check className="h-3.5 w-3.5 stroke-[2.5]" />
                  {isPending ? "Saving…" : t(uiLang, "cta.done")}
                </button>
              </div>

              <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs text-ink-muted">
                {!isDone && (
                  <button
                    type="button"
                    onClick={() =>
                      setWeightOpen((prev) => ({ ...prev, [active.id]: !prev[active.id] }))
                    }
                    className="hover:text-ink"
                  >
                    {wOpen ? "− hide weight" : "+ log weight"}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => openGuide(ex, active, isSwapped)}
                  className="inline-flex items-center gap-1 hover:text-ink"
                >
                  <HelpCircle className="h-3 w-3" />
                  How to
                </button>
                {hasSubs && (
                  <button
                    type="button"
                    onClick={() => void handleSwap(ex)}
                    className="inline-flex items-center gap-1 hover:text-ink"
                  >
                    <ArrowLeftRight className="h-3 w-3" />
                    {t(uiLang, "cta.swap")}
                  </button>
                )}
              </div>

              {isDone && editingDone[active.id] && (
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-inner p-2.5 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="number"
                      min={0}
                      max={500}
                      step="0.5"
                      aria-label={`Edit weight in kg for ${active.name}`}
                      placeholder="kg"
                      value={weightDraft[active.id] ?? ""}
                      onChange={(e) =>
                        setWeightDraft((prev) => ({ ...prev, [active.id]: e.target.value }))
                      }
                      className="h-8 w-20 rounded-md bg-canvas px-2 text-xs text-ink tabular-nums placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-ember"
                    />
                    <input
                      type="number"
                      min={1}
                      max={100}
                      aria-label={`Edit reps for ${active.name}`}
                      placeholder="reps"
                      value={repsDraft[active.id] ?? ""}
                      onChange={(e) =>
                        setRepsDraft((prev) => ({ ...prev, [active.id]: e.target.value }))
                      }
                      className="h-8 w-16 rounded-md bg-canvas px-2 text-xs text-ink tabular-nums placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-ember"
                    />
                    <button
                      type="button"
                      disabled={isPending}
                      onClick={async () => {
                        const ok = await handleLogDone(active.id, active.name, { allowUpdate: true });
                        if (ok) {
                          setEditingDone((prev) => ({ ...prev, [active.id]: false }));
                          onNotify(`Updated ${active.name}.`);
                        }
                      }}
                      className="h-8 rounded-md bg-sage px-2.5 text-xs font-semibold text-[#0F170D] hover:bg-sage/90"
                    >
                      Save
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setDoneExercises((prev) => {
                        const next = { ...prev };
                        delete next[active.id];
                        return next;
                      });
                      setEditingDone((prev) => ({ ...prev, [active.id]: false }));
                      onNotify(`Unmarked ${active.name}.`);
                    }}
                    className="h-8 rounded-md px-2.5 text-xs font-medium text-ink-muted hover:bg-canvas hover:text-ink"
                  >
                    Undo
                  </button>
                </div>
              )}

              {wOpen && !isDone && (
                <div className="mt-2.5 flex flex-wrap items-center gap-2 rounded-lg bg-surface-inner p-2.5 text-xs">
                  <input
                    type="number"
                    min={0}
                    max={500}
                    step="0.5"
                    aria-label={`Weight in kg for ${active.name}`}
                    placeholder="Weight (kg)"
                    value={weightDraft[active.id] ?? ""}
                    onChange={(e) =>
                      setWeightDraft((prev) => ({ ...prev, [active.id]: e.target.value }))
                    }
                    className="h-8 w-28 rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-ember"
                  />
                  <input
                    type="number"
                    min={1}
                    max={100}
                    aria-label={`Reps for ${active.name}`}
                    placeholder="Reps"
                    value={repsDraft[active.id] ?? ""}
                    onChange={(e) =>
                      setRepsDraft((prev) => ({ ...prev, [active.id]: e.target.value }))
                    }
                    className="h-8 w-20 rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-ember"
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* 3. Progressive Disclosure Toggles (all collapsed by default) */}
      <div className="flex flex-wrap gap-2 pt-1">
        <button
          type="button"
          aria-expanded={showMap}
          onClick={() => setShowMap((v) => !v)}
          className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 text-xs font-medium transition ${
            showMap ? "bg-surface-inner text-ink" : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
          }`}
        >
          <span>Muscle map</span>
          {showMap ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>

        <button
          type="button"
          aria-expanded={pickerOpen}
          onClick={() => setPickerOpen((v) => !v)}
          className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 text-xs font-medium transition ${
            pickerOpen ? "bg-surface-inner text-ink" : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
          }`}
        >
          <SlidersHorizontal className="h-3.5 w-3.5" />
          <span>
            {preferredExercises.length > 0
              ? `Customize library (${preferredExercises.length})`
              : "Customize library"}
          </span>
        </button>

        <button
          type="button"
          aria-expanded={showCoach}
          onClick={() => setShowCoach((v) => !v)}
          className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 text-xs font-medium transition ${
            showCoach ? "bg-surface-inner text-ink" : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
          }`}
        >
          <Mic className="h-3.5 w-3.5" />
          <span>Voice coach</span>
        </button>
      </div>

      {showCoach && (
        <WorkoutCoachPanel
          preferredLanguage={preferredLanguage}
          preferredLanguageLabel={preferredLanguageLabel}
          hasConsent={hasConsent}
          sarvamMode={sarvamMode}
          xrayMode={xrayMode}
          onRequireConsent={onRequireConsent}
          onCoachText={onCoachText}
          onNotify={onNotify}
        />
      )}

      {showMap && (
        <section className="ripple-card rounded-xl p-4 sm:p-5">
          <h2 className="mb-3 text-sm font-semibold text-ink">Muscle State Map</h2>
          <MuscleMap
            data={muscleState}
            onFlagPain={async (region) => {
              await handleHurts(region);
            }}
            onClearPain={async () => {
              try {
                const next = await clearSafetyFlag();
                onPlanUpdated?.(next);
                onNotify("Pain flag cleared — workout recalculated.");
              } catch (e) {
                onNotify(e instanceof Error ? e.message : "Could not clear pain flag.");
              }
            }}
          />
        </section>
      )}

      {pickerOpen && (
        <div className="ripple-card space-y-3 rounded-2xl p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-ink">Preferred Exercise Library</h2>
              <p className="text-xs text-ink-muted">
                Choose favorites; safety rules still protect you if something hurts.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={savingPref}
                onClick={() => handleSavePrefs([])}
                className="min-h-[36px] rounded-xl border border-white/15 bg-surface-inner px-3 text-xs font-medium text-ink-muted hover:text-ink disabled:opacity-40"
              >
                Clear filter
              </button>
              <button
                type="button"
                disabled={savingPref}
                onClick={() => handleSavePrefs(draftPref)}
                className="min-h-[36px] rounded-full bg-ember px-4 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-40"
              >
                {savingPref ? "Saving…" : `Save (${draftPref.length})`}
              </button>
            </div>
          </div>

          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="flex min-h-[40px] flex-1 items-center gap-2 rounded-xl border border-white/10 bg-surface-inner px-3">
              <Search className="h-4 w-4 text-ink-muted" />
              <input
                type="text"
                aria-label="Search exercise library"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search exercise or muscle…"
                className="min-w-0 flex-1 bg-transparent text-xs text-ink placeholder:text-ink-muted focus:outline-none"
              />
            </div>
            <div className="flex items-center gap-1.5">
              {(["all", "bodyweight", "home", "gym"] as const).map((f) => (
                <button
                  key={f}
                  type="button"
                  aria-pressed={equipFilter === f}
                  onClick={() => setEquipFilter(f)}
                  className={`rounded-md px-2.5 py-1.5 text-xs capitalize ${
                    equipFilter === f ? "bg-surface-inner text-ink" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {f}
                </button>
              ))}
              <button
                type="button"
                aria-label="Toggle library view mode"
                onClick={() => setViewMode((m) => (m === "grid" ? "list" : "grid"))}
                className="rounded-md bg-surface-inner p-1.5 text-ink-muted hover:text-ink"
              >
                {viewMode === "grid" ? <List className="h-4 w-4" /> : <LayoutGrid className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {loadingCatalog ? (
            <p className="text-xs text-ink-muted">Loading library…</p>
          ) : (
            <div
              className={
                viewMode === "grid"
                  ? "grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3"
                  : "space-y-1.5"
              }
            >
              {filteredCatalog.map((item) => {
                const selected = draftPref.includes(item.id);
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleTogglePref(item.id)}
                    className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-left text-xs transition ${
                      selected
                        ? "bg-sage-soft text-sage"
                        : "bg-surface-inner text-ink hover:bg-canvas"
                    }`}
                  >
                    <span className="truncate font-medium">{item.name}</span>
                    {selected ? <Check className="h-3.5 w-3.5 shrink-0" /> : <Plus className="h-3.5 w-3.5 shrink-0 text-ink-muted" />}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Calm Focus Mode Modal (1 exercise at a time + 60s/90s rest timer + Hurts button) */}
      {focusOpen && focusEx && focusResolved && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4"
          onClick={() => {
            setFocusOpen(false);
            setRestSec(0);
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Workout focus mode"
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md space-y-4 rounded-2xl bg-surface p-5 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-ink-muted tabular-nums">
                Move {focusIdx + 1} of {totalExercises}
              </span>
              <button
                type="button"
                aria-label="Close focus mode"
                onClick={() => {
                  setFocusOpen(false);
                  setHurtsPickerOpen(false);
                  setRestSec(0);
                }}
                className="flex h-8 w-8 items-center justify-center rounded-md bg-surface-inner text-ink-muted hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex justify-center">
              <ExerciseVisual
                exerciseId={focusResolved.active.id}
                name={focusResolved.active.name}
                pattern={focusResolved.active.movement_pattern ?? focusEx.movement_pattern ?? "recovery"}
                size="lg"
                autoPlay
                className="h-48 w-full rounded-xl"
              />
            </div>

            <div className="text-center">
              <h2 className="font-display text-2xl font-bold text-ink">{focusResolved.active.name}</h2>
              <p className="mt-1 text-sm text-ink-muted tabular-nums">
                {focusEx.sets} × {focusEx.reps}
              </p>
              {focusLast && <p className="mt-1 text-xs text-ink-muted">{focusLast.cue}</p>}
            </div>

            {/* Rest timer */}
            <div className="flex items-center justify-between rounded-xl bg-surface-inner px-3.5 py-2.5 text-xs">
              <div className="flex items-center gap-2 text-ink">
                <Timer className={`h-4 w-4 ${restSec > 0 ? "text-ember" : "text-ink-muted"}`} />
                <span className="tabular-nums font-medium">
                  {restSec > 0 ? `Rest: ${restSec}s` : "Rest timer"}
                </span>
              </div>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => setRestSec(60)}
                  className="rounded-md bg-surface px-2.5 py-1 font-medium text-ink hover:bg-canvas"
                >
                  60s
                </button>
                <button
                  type="button"
                  onClick={() => setRestSec(90)}
                  className="rounded-md bg-surface px-2.5 py-1 font-medium text-ink hover:bg-canvas"
                >
                  90s
                </button>
                {restSec > 0 && (
                  <button
                    type="button"
                    onClick={() => setRestSec(0)}
                    className="rounded-md bg-surface px-2.5 py-1 text-ink-muted hover:text-ink"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                disabled={Boolean(pendingExercises[focusResolved.active.id])}
                aria-label={`Mark ${focusResolved.active.name} done`}
                onClick={async () => {
                  const ok = await handleLogDone(focusResolved.active.id, focusResolved.active.name);
                  if (!ok) return;
                  if (focusIdx + 1 < totalExercises) {
                    setFocusIdx((i) => i + 1);
                    setHurtsPickerOpen(false);
                    setRestSec(60);
                  } else {
                    setFocusOpen(false);
                    setHurtsPickerOpen(false);
                    setRestSec(0);
                    onNotify("You showed up today — that's what counts.");
                  }
                }}
                className="inline-flex min-h-[42px] flex-1 items-center justify-center gap-1.5 rounded-lg bg-ember text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-60"
              >
                <Check className="h-4 w-4" />
                {focusIdx + 1 < totalExercises ? "Done → Next" : "Finish workout"}
              </button>
            </div>

            {hurtsPickerOpen ? (
              <div className="space-y-2 rounded-lg bg-surface-inner p-2.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium text-ink">Which joint hurts?</span>
                  <button
                    type="button"
                    onClick={() => setHurtsPickerOpen(false)}
                    aria-label="Cancel joint picker"
                    className="rounded p-0.5 text-ink-muted hover:text-ink"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {["Shoulder", "Elbow", "Wrist", "Back", "Knee"].map((joint) => (
                    <button
                      key={joint}
                      type="button"
                      disabled={hurtsBusy}
                      onClick={async () => {
                        setHurtsPickerOpen(false);
                        setHurtsBusy(true);
                        try {
                          await handleHurts(joint.toLowerCase());
                        } finally {
                          if (mountedRef.current) setHurtsBusy(false);
                        }
                      }}
                      className="min-h-[34px] rounded-lg bg-danger/10 px-3 text-xs font-semibold text-danger transition hover:bg-danger/20 disabled:opacity-50"
                    >
                      {joint}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="flex items-center justify-between gap-2 text-xs">
                <button
                  type="button"
                  disabled={(focusEx.substitutes ?? []).length === 0}
                  onClick={() => void handleSwap(focusEx)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg bg-surface-inner px-3 font-medium text-ink disabled:opacity-40"
                >
                  <ArrowLeftRight className="h-3.5 w-3.5" />
                  Swap
                </button>
                <button
                  type="button"
                  onClick={() => setHurtsPickerOpen(true)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-danger/40 bg-danger/10 px-3 font-semibold text-danger hover:bg-danger/20"
                >
                  <AlertTriangle className="h-3.5 w-3.5" />
                  {t(uiLang, "cta.hurts")}
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      <ExerciseGuideDrawer
        exercise={guideExercise}
        painRegions={planBundle.plan.workout.pain_regions ?? []}
        sarvamMode={sarvamMode}
        hasConsent={hasConsent}
        preferredLanguage={preferredLanguage}
        preferredLanguageLabel={preferredLanguageLabel}
        onRequireConsent={onRequireConsent}
        onClose={handleCloseGuide}
        onNotify={onNotify}
      />
    </div>
  );
};
