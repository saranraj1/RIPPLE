import React, { useEffect, useRef, useState } from "react";
import { ShieldCheck, SlidersHorizontal, X } from "lucide-react";
import { simulatePlan } from "../services/api";
import type { PlanData, SimulateResponse } from "../types/api";

interface Props {
  open: boolean;
  currentPlan: PlanData;
  onApply: (constraints: { time_min: number; budget_inr: number; gym_ok: boolean }) => Promise<void>;
  onClose: () => void;
}

const DIETS = [
  { value: "vegan", label: "Vegan" },
  { value: "vegetarian", label: "Vegetarian" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "non_veg", label: "Non-veg" },
] as const;

type DietOption = "vegan" | "vegetarian" | "eggetarian" | "non_veg";

export const RippleSimulatorDrawer: React.FC<Props> = ({ open, currentPlan, onApply, onClose }) => {
  const inferredInitialDiet: DietOption = (() => {
    const raw = (currentPlan.preserved?.[0] || "").toLowerCase().replace("-", "_");
    const firstPreserved = raw === "veg" ? "vegetarian" : raw;
    if (firstPreserved === "vegan" || firstPreserved === "vegetarian" || firstPreserved === "eggetarian" || firstPreserved === "non_veg") {
      return firstPreserved;
    }
    return "eggetarian";
  })();

  const [timeMin, setTimeMin] = useState(currentPlan.constraints.time_min);
  const [budgetInr, setBudgetInr] = useState(Math.round(currentPlan.constraints.budget_inr));
  const [gymOk, setGymOk] = useState(currentPlan.constraints.gym_ok);
  const [sleepHours, setSleepHours] = useState<number | null>(null);
  const [dietType, setDietType] = useState<"vegan" | "vegetarian" | "eggetarian" | "non_veg">(inferredInitialDiet);
  const [sim, setSim] = useState<SimulateResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currentPlanRef = useRef(currentPlan);
  const inferredDietRef = useRef(inferredInitialDiet);
  useEffect(() => {
    currentPlanRef.current = currentPlan;
    inferredDietRef.current = inferredInitialDiet;
  }, [currentPlan, inferredInitialDiet]);

  useEffect(() => {
    if (!open) return;
    const plan = currentPlanRef.current;
    setTimeMin(plan.constraints.time_min);
    setBudgetInr(Math.round(plan.constraints.budget_inr));
    setGymOk(plan.constraints.gym_ok);
    setSleepHours(null);
    setDietType(inferredDietRef.current);
    setError(null);
  }, [open, currentPlan.snapshot_hash]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const t = window.setTimeout(async () => {
      setBusy(true);
      setError(null);
      try {
        const res = await simulatePlan({
          time_min: timeMin,
          budget_inr: budgetInr,
          gym_ok: gymOk,
          ...(sleepHours !== null ? { sleep_hours: sleepHours } : {}),
          diet_type: dietType,
        });
        if (!cancelled) setSim(res);
      } catch (e) {
        if (!cancelled) {
          setSim(null);
          setError(e instanceof Error ? e.message : "Simulation failed.");
        }
      } finally {
        if (!cancelled) setBusy(false);
      }
    }, 220);
    return () => {
      cancelled = true;
      window.clearTimeout(t);
    };
  }, [open, timeMin, budgetInr, gymOk, sleepHours, dietType]);

  if (!open) return null;

  const base = sim?.current_plan ?? currentPlan;
  const next = sim?.plan;
  const wkFrom = Math.round(base.workout.estimated_min);
  const wkTo = next ? Math.round(next.workout.estimated_min) : wkFrom;
  const dnFrom = Math.round(base.dinner.approx_price_inr);
  const dnTo = next ? Math.round(next.dinner.approx_price_inr) : dnFrom;

  const handleApply = async () => {
    setApplying(true);
    setError(null);
    try {
      await onApply({ time_min: timeMin, budget_inr: budgetInr, gym_ok: gymOk });
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not apply scenario.");
    } finally {
      setApplying(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/80 p-0 sm:items-center sm:p-6"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="simulator-title"
        aria-describedby="simulator-subtitle"
        onClick={(e) => e.stopPropagation()}
        className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-t-md bg-surface p-6 sm:rounded-md sm:p-8"
      >
        <div className="mb-7 flex items-start justify-between gap-4">
          <div>
            <h2 id="simulator-title" className="flex items-center gap-2.5 font-display text-2xl font-bold tracking-tight text-ink">
              <SlidersHorizontal className="h-5 w-5 text-ink-muted" />
              What-If Impact Simulator
            </h2>
            <p id="simulator-subtitle" className="mt-1.5 text-sm text-ink-muted">
              Dry run only — nothing is saved until you click Apply to today.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close simulator"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-surface-inner text-ink-muted transition hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* One-click Judge / Demo proof presets (read-only dry runs) */}
        <div className="mb-5 flex flex-wrap items-center gap-2">
          <span className="mr-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            Quick scenarios:
          </span>
          <button
            type="button"
            onClick={() => {
              setTimeMin(30);
              setBudgetInr(60);
              setGymOk(true);
              setSleepHours(5.0);
            }}
            className="rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface-elevated"
          >
            5h sleep · 30m · ₹60
          </button>
          <button
            type="button"
            onClick={() => {
              setTimeMin(40);
              setBudgetInr(75);
              setGymOk(false);
              setSleepHours(null);
            }}
            className="rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface-elevated"
          >
            Hostel no-gym (R3)
          </button>
          <button
            type="button"
            onClick={() => {
              setTimeMin(45);
              setBudgetInr(90);
              setGymOk(true);
              setSleepHours(5.5);
              setDietType("vegetarian");
            }}
            className="rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface-elevated"
          >
            Veg recovery day
          </button>
        </div>

        {/* Sliders & toggles with generous breathing room */}
        <div className="space-y-6 rounded-md bg-surface-inner/80 p-5 sm:p-6">
          <div className="grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2">
            <div>
              <div className="mb-3 flex items-baseline justify-between">
                <span className="text-xs font-medium text-ink-muted">Workout time</span>
                <span className="text-sm font-bold text-ink tabular-nums">{timeMin} min</span>
              </div>
              <input
                type="range"
                aria-label="Workout time in minutes"
                min={15}
                max={90}
                step={5}
                value={timeMin}
                onChange={(e) => setTimeMin(Number(e.target.value))}
                className="ripple-slider"
              />
              <div className="mt-2 flex justify-between text-[10px] text-ink-muted tabular-nums">
                <span>15m</span>
                <span>45m</span>
                <span>90m</span>
              </div>
              <p className="mt-1 text-[10px] text-ink-muted">Quick range 15–90 min (planner accepts 10–120 min).</p>
            </div>

            <div>
              <div className="mb-3 flex items-baseline justify-between">
                <span className="text-xs font-medium text-ink-muted">Dinner budget</span>
                <span className="text-sm font-bold text-ink tabular-nums">₹{budgetInr}</span>
              </div>
              <input
                type="range"
                aria-label="Dinner budget in rupees"
                min={40}
                max={200}
                step={10}
                value={budgetInr}
                onChange={(e) => setBudgetInr(Number(e.target.value))}
                className="ripple-slider"
              />
              <div className="mt-2 flex justify-between text-[10px] text-ink-muted tabular-nums">
                <span>₹40</span>
                <span>₹120</span>
                <span>₹200</span>
              </div>
              <p className="mt-1 text-[10px] text-ink-muted">Quick range ₹40–₹200 (planner accepts ₹20–₹500).</p>
            </div>

            <div>
              <div className="mb-3 flex items-baseline justify-between">
                <span className="text-xs font-medium text-ink-muted">Sleep duration (preview)</span>
                <div className="flex items-center gap-2">
                  {sleepHours !== null ? (
                    <button
                      type="button"
                      onClick={() => setSleepHours(null)}
                      className="rounded px-1.5 py-0.5 text-[10px] font-medium text-ember hover:bg-ember/10"
                    >
                      Reset
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setSleepHours(7.0)}
                      className="rounded px-1.5 py-0.5 text-[10px] font-medium text-ink-muted hover:bg-surface-elevated hover:text-ink"
                    >
                      Pin 7.0h
                    </button>
                  )}
                  <span className="text-sm font-bold text-ink tabular-nums">
                    {sleepHours !== null ? `${sleepHours.toFixed(1)} h` : "Unchanged"}
                  </span>
                </div>
              </div>
              <input
                type="range"
                aria-label="Sleep duration preview in hours"
                min={3.5}
                max={9.0}
                step={0.5}
                value={sleepHours ?? 7.0}
                onChange={(e) => setSleepHours(Number(e.target.value))}
                className="ripple-slider"
              />
              <div className="mt-2 flex justify-between text-[10px] text-ink-muted tabular-nums">
                <span>3.5h</span>
                <span>6.5h</span>
                <span>9.0h</span>
              </div>
              <p className="mt-1 text-[10px] text-ink-muted">Leave Unchanged to use today&apos;s readiness, or pin 7.0h+.</p>
            </div>

            <div className="flex flex-col justify-start">
              <span className="mb-3 text-xs font-medium text-ink-muted">Gym access</span>
              <div className="grid grid-cols-2 gap-2 rounded-md bg-canvas p-1">
                <button
                  type="button"
                  aria-pressed={gymOk}
                  onClick={() => setGymOk(true)}
                  className={`min-h-[38px] rounded text-xs font-semibold transition ${
                    gymOk ? "bg-surface-inner text-ink ring-1 ring-white/15" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  Gym open
                </button>
                <button
                  type="button"
                  aria-pressed={!gymOk}
                  onClick={() => setGymOk(false)}
                  className={`min-h-[38px] rounded text-xs font-semibold transition ${
                    !gymOk ? "bg-surface-inner text-ink ring-1 ring-white/15" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  Home only
                </button>
              </div>
            </div>
          </div>

          <div className="border-t border-white/[0.06] pt-5">
            <span className="mb-3 block text-xs font-medium text-ink-muted">Diet preference (preview)</span>
            <div className="grid grid-cols-2 gap-2 rounded-md bg-canvas p-1 sm:grid-cols-4">
              {DIETS.map((d) => (
                <button
                  key={d.value}
                  type="button"
                  aria-pressed={dietType === d.value}
                  onClick={() => setDietType(d.value)}
                  className={`min-h-[38px] rounded text-xs font-semibold transition ${
                    dietType === d.value
                      ? "bg-surface-inner text-ink ring-1 ring-white/15"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-md bg-danger/15 px-4 py-2.5 text-xs text-danger">{error}</div>
        )}

        {/* Before -> After readout */}
        <div className="mt-6 space-y-4 rounded-md bg-canvas p-5 sm:p-6" aria-live="polite">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-ink">Impact preview</span>
            <span className="text-ink-muted">{busy ? "Calculating…" : "Zero DB writes"}</span>
          </div>

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
            <div className="rounded-md bg-surface p-4">
              <p className="text-[11px] text-ink-muted">Readiness</p>
              <p
                className={`mt-1.5 text-2xl font-extrabold capitalize tracking-tight ${
                  next?.readiness.level === "red"
                    ? "text-danger"
                    : next?.readiness.level === "amber"
                    ? "text-ember"
                    : "text-sage"
                }`}
              >
                {next?.readiness.level ?? base.readiness.level}
              </p>
              <p className="mt-1.5 text-xs leading-snug text-ink-muted">
                {next?.readiness.reasons.join(", ") || base.readiness.reasons.join(", ")}
              </p>
            </div>

            <div className="rounded-md bg-surface p-4">
              <p className="text-[11px] text-ink-muted">Workout</p>
              <p className="mt-1.5 text-2xl font-extrabold tracking-tight text-ink tabular-nums">
                {wkFrom !== wkTo ? (
                  <>
                    <span className="text-base font-normal text-ink-muted">{wkFrom}m</span>{" "}
                    <span className="text-ember">→</span> {wkTo}m
                  </>
                ) : (
                  `${wkTo} min`
                )}
              </p>
              <p className="mt-1.5 text-xs leading-snug text-ink-muted">
                {(next ?? base).workout.items.length} exercise(s)
              </p>
            </div>

            <div className="rounded-md bg-surface p-4">
              <p className="text-[11px] text-ink-muted">Dinner</p>
              <p className="mt-1.5 text-2xl font-extrabold tracking-tight text-ink tabular-nums">
                {dnFrom !== dnTo ? (
                  <>
                    <span className="text-base font-normal text-ink-muted">₹{dnFrom}</span>{" "}
                    <span className="text-ember">→</span> ₹{dnTo}
                  </>
                ) : (
                  `₹${dnTo}`
                )}
              </p>
              <p className="mt-1.5 text-xs leading-snug text-ink-muted">
                {(next ?? base).dinner.items.map((i) => i.name).join(", ") || "No match in budget"}
              </p>
            </div>
          </div>

          {sim && (
            <div className="space-y-3 border-t border-white/[0.06] pt-4">
              {/* Structured plan diff */}
              {(sim.diff.workout_added.length > 0 ||
                sim.diff.workout_removed.length > 0 ||
                sim.diff.workout_modified.length > 0 ||
                sim.diff.dinner_changed ||
                (sim.diff.unchanged_items && sim.diff.unchanged_items.length > 0)) && (
                <div className="space-y-1.5 rounded-md bg-surface p-3.5 text-xs">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    What changes
                  </p>
                  {sim.diff.workout_added.map((w) => (
                    <div key={`add-${w.id}`} className="flex flex-wrap items-center justify-between gap-2 text-sage">
                      <span>+ Added: {w.name}</span>
                      <span className="tabular-nums text-ink-muted">{w.sets} × {w.reps}</span>
                    </div>
                  ))}
                  {sim.diff.workout_removed.map((w) => (
                    <div key={`rem-${w.id}`} className="text-danger">
                      − Removed: {w.name}
                    </div>
                  ))}
                  {sim.diff.workout_modified.map((w, i) => (
                    <div key={`mod-${w.id}-${w.field}-${i}`} className="flex flex-wrap items-center justify-between gap-2 text-ember">
                      <span>~ {w.name} ({w.field})</span>
                      <span className="tabular-nums">{w.from} → {w.to}</span>
                    </div>
                  ))}
                  {sim.diff.dinner_changed && (
                    <div className="flex flex-wrap items-center justify-between gap-2 text-ember">
                      <span>~ Dinner updated</span>
                      <span className="tabular-nums">
                        ₹{Math.round(sim.diff.dinner_price_inr.from)} → ₹{Math.round(sim.diff.dinner_price_inr.to)}
                      </span>
                    </div>
                  )}
                  {sim.diff.unchanged_items && sim.diff.unchanged_items.length > 0 && (
                    <div className="pt-1 text-ink-muted">
                      <span className="font-medium text-ink">Unchanged: </span>
                      {sim.diff.unchanged_items.map((u) => `${u.name} (${u.domain})`).join(" · ")}
                    </div>
                  )}
                </div>
              )}

              {/* Preserved invariants always shown when sim is present */}
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-sage">
                <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
                <span>Preserved: {sim.plan.preserved.join(" · ")}</span>
              </div>

              {/* Inline rule reasons (no hover-only tooltips) */}
              {sim.trace && sim.trace.length > 0 && (
                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    Why these changes ({sim.trace.length} rules)
                  </p>
                  <div className="space-y-1.5">
                    {sim.trace.map((tr, i) => (
                      <div
                        key={`${tr.rule_id}-${i}`}
                        className="rounded-md bg-surface-elevated px-3 py-2 text-xs"
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="rounded bg-ember/20 px-1.5 py-0.5 text-[10px] font-semibold text-ember">
                            {tr.rule_id}
                          </span>
                          <span className="font-semibold capitalize text-ink">
                            {tr.domain.replace(/_/g, " ")}
                          </span>
                          {tr.trigger && (
                            <span className="text-[11px] text-ink-muted">· {tr.trigger}</span>
                          )}
                        </div>
                        <p className="mt-1 leading-snug text-ink-muted">{tr.effect}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.06] pt-5">
          <p className="text-xs text-ink-muted">
            Apply saves time, budget &amp; gym caps. Sleep &amp; diet stay preview-only.
          </p>
          <div className="flex gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[40px] rounded-md bg-surface-inner px-5 text-xs font-medium text-ink transition hover:bg-canvas"
            >
              Discard
            </button>
            <button
              type="button"
              disabled={applying}
              onClick={() => void handleApply()}
              className="min-h-[40px] rounded-md bg-ember px-5 text-xs font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-50"
            >
              {applying ? "Applying…" : "Apply to today"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
