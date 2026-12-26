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
  Plus,
  Search,
  SlidersHorizontal,
  ThumbsDown,
  ThumbsUp,
  Timer,
} from "lucide-react";
import { ExerciseGuideDrawer, type GuideExerciseInput } from "./ExerciseGuideDrawer";
import { ExerciseVisual } from "./ExerciseVisual";
import { MuscleMap } from "./MuscleMap";
import { WorkoutCoachPanel } from "./WorkoutCoachPanel";
import {
  clearSafetyFlag,
  fetchExercises,
  flagSafetyPain,
  logWorkoutSet,
  savePreferredExercises,
  submitFeedback,
} from "../services/api";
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
  preferredLanguageLabel = "தமிழ்",
  onRequireConsent,
  onPreferredSaved,
  onPlanUpdated,
  onCoachText,
  onNotify,
}) => {
  const [doneSets, setDoneSets] = useState<Record<string, boolean>>({});
  const [pendingSets, setPendingSets] = useState<Record<string, boolean>>({});
  const [restSec, setRestSec] = useState<number>(0);
  const [localSwaps, setLocalSwaps] = useState<Record<string, number>>({});
  const swaps = controlledSwaps ?? localSwaps;
  const [guideExercise, setGuideExercise] = useState<GuideExerciseInput | null>(null);

  // Exercise library preference picker state
  const [pickerOpen, setPickerOpen] = useState(false);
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

  const handleCloseGuide = useCallback(() => setGuideExercise(null), []);

  useEffect(() => {
    onNotifyRef.current = onNotify;
  }, [onNotify]);

  useEffect(() => {
    activePlanIdRef.current = planBundle?.plan_id;
    setDoneSets({});
    setPendingSets({});
    setLocalSwaps({});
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

  useEffect(() => {
    if (restSec <= 0) return;
    const t = window.setInterval(() => setRestSec((s) => Math.max(0, s - 1)), 1000);
    return () => window.clearInterval(t);
  }, [restSec]);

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

  const getActiveExercise = (ex: WorkoutItem): { active: WorkoutItem | ExerciseSubstitute; isSwapped: boolean } => {
    const subs = ex.substitutes ?? [];
    const idx = swaps[ex.id] ?? 0;
    if (idx === 0 || subs.length === 0) return { active: ex, isSwapped: false };
    const picked = subs[(idx - 1) % subs.length];
    return { active: picked, isSwapped: true };
  };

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
      // Non-blocking feedback logging
    }
    onNotify(`Swapped ${ex.name} → ${nextEx.name}.`);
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
          ? `Exercise filter cleared — all ${catalog.length || "library"} exercises enabled.`
          : `Saved ${res.preferred_exercises.length} preferred exercise(s). Plan recalculated (R11 explains any override).`
      );
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Could not save preferences.");
    } finally {
      setSavingPref(false);
    }
  };

  const handleAddOverrideToPreferred = async (id: string, name: string) => {
    const nextIds = Array.from(new Set([...preferredExercises, id]));
    setSavingPref(true);
    try {
      const res = await savePreferredExercises(nextIds);
      onPreferredSaved(res.preferred_exercises, res.plan_bundle);
      onNotify(`Added ${name} to your preferred exercises.`);
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Could not update preferences.");
    } finally {
      setSavingPref(false);
    }
  };

  const handleToggleSet = async (exId: string, setNum: number, repsStr: string) => {
    const key = `${exId}:${setNum}`;
    const submittedPlanId = planBundle.plan_id;
    if (pendingSets[key] || doneSets[key]) return;
    setPendingSets((prev) => ({ ...prev, [key]: true }));
    setDoneSets((prev) => ({ ...prev, [key]: true }));
    const reps = parseInt(repsStr.split("-")[0], 10) || 10;
    try {
      await logWorkoutSet(submittedPlanId, {
        exercise_id: exId,
        set_num: setNum,
        reps,
        completed: true,
      });
      if (activePlanIdRef.current !== submittedPlanId) return;
      setRestSec(60);
      onNotify(`Logged set ${setNum} — rest timer started (60s).`);
    } catch (e) {
      if (activePlanIdRef.current !== submittedPlanId) return;
      setDoneSets((prev) => {
        const copy = { ...prev };
        delete copy[key];
        return copy;
      });
      onNotify(e instanceof Error ? e.message : "Could not log set.");
    } finally {
      if (activePlanIdRef.current === submittedPlanId) {
        setPendingSets((prev) => {
          const copy = { ...prev };
          delete copy[key];
          return copy;
        });
      }
    }
  };

  const handleFeedback = async (action: "accept" | "reject") => {
    try {
      await submitFeedback({
        plan_id: planBundle.plan_id,
        target_type: "workout",
        target_id: planBundle.plan_id,
        action,
      });
      onNotify(action === "accept" ? "Feedback saved: Workout works for you." : "Feedback saved: Noted for tuning.");
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Could not save feedback.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            {workout.focus}
          </h1>
          <p className="mt-1 text-sm text-ink-muted tabular-nums">
            Estimated {Math.round(workout.estimated_min)} min
            {workout.superset_applied ? ", superset compression active" : ""}
            {preferredExercises.length > 0 ? `, ${preferredExercises.length} preferred active` : ""}
          </p>
        </div>
        {(workout.pain_regions?.length ?? 0) > 0 && (
          <button
            type="button"
            onClick={async () => {
              try {
                const next = await clearSafetyFlag();
                onPlanUpdated?.(next);
                onNotify("Pain flag cleared — workout recalculated.");
              } catch (e) {
                onNotify(e instanceof Error ? e.message : "Could not clear pain flag.");
              }
            }}
            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-danger/45 bg-danger/10 px-3.5 text-xs font-semibold text-danger hover:bg-danger/20"
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            Pain resolved — clear ({workout.pain_regions?.join(", ")})
          </button>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setPickerOpen((o) => !o)}
            className="inline-flex min-h-[38px] items-center gap-2 rounded-full border border-hairline bg-surface px-4 py-1.5 text-xs font-semibold text-champagne transition hover:border-ember/55"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-ember" />
            <span>
              {preferredExercises.length > 0
                ? `Preferred (${preferredExercises.length})`
                : "Customize Library"}
            </span>
            {pickerOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
          <div className="flex items-center gap-2 rounded-full border border-ember/45 bg-[#1B160D] px-4 py-2 text-xs tabular-nums">
            <Timer className={`h-4 w-4 ${restSec > 0 ? "text-ember" : "text-champagne"}`} />
            <span className={restSec > 0 ? "font-semibold text-ember" : "text-champagne"}>
              {restSec > 0 ? `Rest: ${restSec}s` : "Rest timer ready"}
            </span>
          </div>
        </div>
      </div>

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

      {/* Visual Muscle-State Map (real backend data + quick pain toggle) */}
      <section className="ripple-card rounded-md p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-ink">Muscle State Map</h2>
            <p className="text-xs text-ink-muted">
              Live from your workout plan, 72h history, soreness, and safety flags.
            </p>
          </div>
          {(muscleState?.pain_regions?.length ?? 0) > 0 && (
            <span className="rounded bg-danger/15 px-2 py-0.5 text-[11px] font-semibold text-danger">
              Pain flag: {muscleState?.pain_regions.join(", ")}
            </span>
          )}
        </div>
        <MuscleMap
          data={muscleState}
          onFlagPain={async (region) => {
            try {
              const next = await flagSafetyPain(region);
              onPlanUpdated?.(next);
              onNotify(`Flagged ${region} pain — R8 safety override active.`);
            } catch (e) {
              onNotify(e instanceof Error ? e.message : "Could not flag pain.");
            }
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

      {/* Collapsible Exercise Preference Picker (46-exercise library) */}
      {pickerOpen && (
        <div className="ripple-card space-y-3 rounded-2xl p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-ink">Preferred Exercise Library</h2>
              <p className="text-xs text-ink-muted">
                Unselected exercises stay out unless needed for safety (R8), equipment (R3), or pattern gaps — and RIPPLE always notifies you (R11).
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
              <Search className="h-4 w-4 shrink-0 text-ink-muted" />
              <input
                type="text"
                aria-label="Search exercises"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={`Search ${catalog.length > 0 ? `${catalog.length} ` : ""}exercises (e.g. push, row, bridge, landmine)...`}
                className="min-w-0 flex-1 bg-transparent text-xs text-ink placeholder:text-ink-muted focus:outline-none"
              />
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {(["all", "bodyweight", "home", "gym"] as EquipFilter[]).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setEquipFilter(f)}
                  className={`min-h-[34px] rounded-full px-3 text-xs font-medium capitalize transition ${
                    equipFilter === f
                      ? "bg-ember text-[#140E05]"
                      : "border border-hairline bg-surface-inner text-ink-muted hover:text-ink"
                  }`}
                >
                  {f}
                </button>
              ))}
              <div className="ml-1 inline-flex rounded-full border border-white/10 bg-surface-inner p-0.5">
                <button
                  type="button"
                  aria-label="Grid view"
                  onClick={() => setViewMode("grid")}
                  className={`rounded-full p-1.5 transition ${
                    viewMode === "grid" ? "bg-ember text-[#140E05]" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  <LayoutGrid className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  aria-label="List view"
                  onClick={() => setViewMode("list")}
                  className={`rounded-full p-1.5 transition ${
                    viewMode === "list" ? "bg-ember text-[#140E05]" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  <List className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between text-[11px] text-ink-muted tabular-nums">
            <span>
              {loadingCatalog
                ? "Loading exercise library…"
                : `Showing ${filteredCatalog.length} of ${catalog.length} exercises`}
            </span>
            <span>Tap any card to select · 2-step guides bundled offline</span>
          </div>

          {viewMode === "grid" ? (
            <div className="grid max-h-[520px] grid-cols-1 gap-3 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
              {filteredCatalog.map((ex) => {
                const checked = draftPref.includes(ex.id);
                return (
                  <div
                    key={ex.id}
                    className={`flex flex-col justify-between gap-2.5 rounded-2xl border p-3 text-left text-xs transition ${
                      checked
                        ? "border-sage/50 bg-sage-soft text-ink"
                        : "border-hairline bg-surface-inner text-ink-muted hover:border-ember/40"
                    }`}
                  >
                    <button
                      type="button"
                      aria-label={`Open form guide for ${ex.name}`}
                      onClick={() =>
                        setGuideExercise({
                          id: ex.id,
                          name: ex.name,
                          movement_pattern: ex.movement_pattern,
                          equipment: ex.equipment,
                          cues: ex.cues,
                        })
                      }
                      className="w-full overflow-hidden rounded-xl focus:outline-none focus:ring-2 focus:ring-ember/60"
                    >
                      <ExerciseVisual
                        exerciseId={ex.id}
                        name={ex.name}
                        pattern={ex.movement_pattern}
                        size="md"
                      />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleTogglePref(ex.id)}
                      className="flex w-full items-start justify-between gap-2 text-left"
                    >
                      <div className="min-w-0">
                        <p className={`truncate text-sm font-semibold ${checked ? "text-sage" : "text-ink"}`}>
                          {ex.name}
                        </p>
                        <p className="mt-0.5 truncate capitalize text-[11px] text-ink-muted">
                          {ex.movement_pattern.replace("_", " ")} · {ex.equipment.join(", ")}
                        </p>
                      </div>
                      <span
                        className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${
                          checked ? "border-sage bg-sage text-[#09120D]" : "border-[rgba(234,216,183,0.25)]"
                        }`}
                      >
                        {checked && <Check className="h-3.5 w-3.5 stroke-[3]" />}
                      </span>
                    </button>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="max-h-[520px] space-y-2 overflow-y-auto pr-1">
              {filteredCatalog.map((ex) => {
                const checked = draftPref.includes(ex.id);
                return (
                  <div
                    key={ex.id}
                    className={`flex w-full items-center justify-between gap-3 rounded-xl border px-3 py-2 text-left text-xs transition ${
                      checked
                        ? "border-sage/50 bg-sage-soft text-ink"
                        : "border-hairline bg-surface-inner text-ink-muted hover:border-ember/40"
                    }`}
                  >
                    <div className="flex min-w-0 flex-1 items-center gap-3">
                      <button
                        type="button"
                        aria-label={`Open form guide for ${ex.name}`}
                        onClick={() =>
                          setGuideExercise({
                            id: ex.id,
                            name: ex.name,
                            movement_pattern: ex.movement_pattern,
                            equipment: ex.equipment,
                            cues: ex.cues,
                          })
                        }
                        className="shrink-0 overflow-hidden rounded-lg focus:outline-none focus:ring-2 focus:ring-ember/60"
                      >
                        <ExerciseVisual
                          exerciseId={ex.id}
                          name={ex.name}
                          pattern={ex.movement_pattern}
                          size="sm"
                        />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleTogglePref(ex.id)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <p className={`truncate text-sm font-semibold ${checked ? "text-sage" : "text-ink"}`}>
                          {ex.name}
                        </p>
                        <p className="mt-0.5 truncate capitalize text-[11px] text-ink-muted">
                          {ex.movement_pattern.replace("_", " ")} · {ex.equipment.join(", ")}
                          {ex.home_suitable ? " · Home OK" : ""}
                        </p>
                      </button>
                    </div>
                    <button
                      type="button"
                      aria-label={`How to perform ${ex.name}`}
                      onClick={() =>
                        setGuideExercise({
                          id: ex.id,
                          name: ex.name,
                          movement_pattern: ex.movement_pattern,
                          equipment: ex.equipment,
                          cues: ex.cues,
                        })
                      }
                      className="inline-flex min-h-[30px] shrink-0 items-center gap-1 rounded-lg border border-hairline bg-canvas px-2 py-1 text-[11px] font-medium text-champagne hover:border-ember/50 hover:text-ember"
                    >
                      <HelpCircle className="h-3 w-3" />
                      Guide
                    </button>
                    <button
                      type="button"
                      aria-label={checked ? `Remove ${ex.name} from preferred` : `Add ${ex.name} to preferred`}
                      onClick={() => handleTogglePref(ex.id)}
                      className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${
                        checked ? "border-sage bg-sage text-[#09120D]" : "border-[rgba(234,216,183,0.25)]"
                      }`}
                    >
                      {checked && <Check className="h-3.5 w-3.5 stroke-[3]" />}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      <div className="space-y-3">
        {workout.items.map((ex) => {
          const { active, isSwapped } = getActiveExercise(ex);
          const hasSubs = (ex.substitutes?.length ?? 0) > 0;
          return (
            <div
              key={ex.id}
              className={`rounded-2xl p-4 sm:p-5 ${
                !isSwapped && ex.is_override ? "ripple-card-ember" : "ripple-card"
              }`}
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex min-w-0 items-start gap-3 sm:flex-1">
                  <button
                    type="button"
                    aria-label={`How to perform ${active.name}`}
                    onClick={() =>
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
                      })
                    }
                    className="group relative shrink-0 overflow-hidden rounded-xl focus:outline-none focus:ring-2 focus:ring-ember/60"
                  >
                    <ExerciseVisual
                      exerciseId={active.id}
                      name={active.name}
                      pattern={active.movement_pattern ?? ex.movement_pattern ?? "recovery"}
                      size="sm"
                      autoPlay={false}
                      className="h-16 w-16 sm:h-20 sm:w-20"
                    />
                  </button>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-ink">{active.name}</h2>
                      {isSwapped && (
                        <span className="rounded bg-ember/15 px-2 py-0.5 text-[11px] font-medium text-ember">
                          Swapped from {ex.name}
                        </span>
                      )}
                      {!isSwapped && ex.is_override && (
                        <span className="inline-flex items-center gap-1 rounded bg-ember/15 px-2 py-0.5 text-[11px] font-semibold text-ember">
                          <AlertTriangle className="h-3 w-3" />
                          {xrayMode ? "R11 · Suggested override" : "Suggested alternative"}
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs capitalize text-ink-muted">
                      {active.primary_muscles.join(", ")} — target RIR {ex.rir}
                    </p>
                    <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{active.cues}</p>
                    {!isSwapped && ex.is_override && ex.override_reason && (
                      <div className="mt-2.5 flex flex-col gap-2 rounded-lg bg-surface-inner px-3 py-2 text-xs text-ember sm:flex-row sm:items-center sm:justify-between">
                        <span>{ex.override_reason}</span>
                        <button
                          type="button"
                          disabled={savingPref}
                          onClick={() => handleAddOverrideToPreferred(ex.id, ex.name)}
                          className="inline-flex min-h-[32px] items-center gap-1 rounded-lg bg-ember px-3 py-1 text-[11px] font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-40"
                        >
                          <Plus className="h-3 w-3" />
                          Add to preferred
                        </button>
                      </div>
                    )}
                  </div>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2 sm:flex-col sm:items-end">
                  <span className="text-sm font-bold text-ink tabular-nums">
                    {ex.sets} × {ex.reps}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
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
                        })
                      }
                      className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg bg-surface-inner px-2.5 py-1 text-xs font-medium text-ink transition hover:bg-canvas"
                    >
                      <HelpCircle className="h-3.5 w-3.5 text-ink-muted" />
                      How to
                    </button>
                    {hasSubs && (
                      <button
                        type="button"
                        onClick={() => handleSwap(ex)}
                        className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg bg-surface-inner px-2.5 py-1 text-xs font-medium text-ink transition hover:bg-canvas"
                      >
                        <ArrowLeftRight className="h-3.5 w-3.5 text-ink-muted" />
                        Swap
                      </button>
                    )}
                  </div>
                </div>
              </div>

              <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 border-t border-hairline pt-3">
                <div className="flex flex-wrap gap-2">
                  {Array.from({ length: ex.sets }).map((_, i) => {
                    const sNum = i + 1;
                    const key = `${active.id}:${sNum}`;
                    const done = !!doneSets[key];
                    const isPending = !!pendingSets[key];
                    return (
                      <button
                        key={key}
                        type="button"
                        disabled={done || isPending}
                        title={done ? "Set logged in workout history" : `Log set ${sNum}`}
                        onClick={() => handleToggleSet(active.id, sNum, ex.reps)}
                        className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition disabled:cursor-default ${
                          done
                            ? "bg-sage text-[#0F170D]"
                            : isPending
                            ? "bg-surface-inner text-ember"
                            : "bg-surface-inner text-ink hover:bg-sage/20 hover:text-sage"
                        }`}
                      >
                        {done && <Check className="h-3.5 w-3.5 stroke-[3]" />}
                        {isPending ? "Saving…" : `Set ${sNum}`}
                      </button>
                    );
                  })}
                </div>
                <span className="text-[11px] text-ink-muted tabular-nums">
                  {Object.keys(doneSets).filter((k) => k.startsWith(`${active.id}:`)).length} / {ex.sets} logged
                </span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="ripple-card flex flex-wrap items-center justify-between gap-3 rounded-xl p-4 text-xs">
        <span className="text-ink-muted">
          {xrayMode
            ? workout.heuristic_note
            : "Exercises adjust automatically based on your time limit, pain flags, and available equipment."}
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => handleFeedback("accept")}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-full border border-sage/35 bg-sage-soft px-3.5 text-sage"
          >
            <ThumbsUp className="h-3.5 w-3.5" /> Feels right
          </button>
          <button
            type="button"
            onClick={() => handleFeedback("reject")}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-white/15 bg-surface-inner px-3 text-ink-muted"
          >
            <ThumbsDown className="h-3.5 w-3.5" /> Too much
          </button>
        </div>
      </div>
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
