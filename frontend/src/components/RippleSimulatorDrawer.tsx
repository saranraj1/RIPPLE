import React, { useEffect, useState } from "react";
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

export const RippleSimulatorDrawer: React.FC<Props> = ({ open, currentPlan, onApply, onClose }) => {
  const inferredInitialDiet = (() => {
    const firstPreserved = (currentPlan.preserved?.[0] || "").toLowerCase().replace("-", "_");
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

  useEffect(() => {
    if (!open) return;
    setTimeMin(currentPlan.constraints.time_min);
    setBudgetInr(Math.round(currentPlan.constraints.budget_inr));
    setGymOk(currentPlan.constraints.gym_ok);
    setSleepHours(null);
    setDietType(inferredInitialDiet);
    setError(null);
  }, [open, currentPlan, inferredInitialDiet]);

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
        if (!cancelled) setError(e instanceof Error ? e.message : "Simulation failed.");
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
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/80 p-0 sm:items-center sm:p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="simulator-title"
        onClick={(e) => e.stopPropagation()}
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-t-md bg-surface p-5 sm:rounded-md sm:p-6"
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 id="simulator-title" className="flex items-center gap-2 font-display text-xl font-bold text-ink">
              <SlidersHorizontal className="h-4 w-4 text-ink-muted" />
              What-If Impact Simulator
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              Dry run only — nothing is saved or added to your history until you click Apply.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close simulator"
            className="flex h-8 w-8 items-center justify-center rounded-md bg-surface-inner text-ink-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Sliders & toggles */}
        <div className="grid grid-cols-1 gap-3 rounded-md bg-surface-inner p-4 sm:grid-cols-2">
          <div>
            <div className="mb-1 flex justify-between text-xs">
              <span className="text-ink-muted">Workout time</span>
              <span className="font-semibold text-ink tabular-nums">{timeMin} min</span>
            </div>
            <input
              type="range"
              min={15}
              max={90}
              step={5}
              value={timeMin}
              onChange={(e) => setTimeMin(Number(e.target.value))}
              className="w-full accent-[#E89A3C]"
            />
          </div>

          <div>
            <div className="mb-1 flex justify-between text-xs">
              <span className="text-ink-muted">Dinner budget</span>
              <span className="font-semibold text-ink tabular-nums">₹{budgetInr}</span>
            </div>
            <input
              type="range"
              min={40}
              max={150}
              step={10}
              value={budgetInr}
              onChange={(e) => setBudgetInr(Number(e.target.value))}
              className="w-full accent-[#E89A3C]"
            />
          </div>

          <div>
            <div className="mb-1 flex justify-between text-xs">
              <span className="text-ink-muted">Sleep duration (preview)</span>
              <span className="font-semibold text-ink tabular-nums">
                {sleepHours !== null ? `${sleepHours.toFixed(1)} h` : "Unchanged"}
              </span>
            </div>
            <input
              type="range"
              min={3.5}
              max={9.0}
              step={0.5}
              value={sleepHours ?? 7.0}
              onChange={(e) => setSleepHours(Number(e.target.value))}
              className="w-full accent-[#E89A3C]"
            />
          </div>

          <div className="flex flex-col justify-between gap-2">
            <span className="text-xs text-ink-muted">Gym access</span>
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                onClick={() => setGymOk(true)}
                className={`rounded-md py-1.5 text-xs font-semibold transition ${
                  gymOk ? "bg-ember text-[#140E05]" : "bg-canvas text-ink-muted hover:text-ink"
                }`}
              >
                Gym open
              </button>
              <button
                type="button"
                onClick={() => setGymOk(false)}
                className={`rounded-md py-1.5 text-xs font-semibold transition ${
                  !gymOk ? "bg-ember text-[#140E05]" : "bg-canvas text-ink-muted hover:text-ink"
                }`}
              >
                Home only
              </button>
            </div>
          </div>

          <div className="sm:col-span-2">
            <span className="mb-1.5 block text-xs text-ink-muted">Diet preference (preview)</span>
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
              {DIETS.map((d) => (
                <button
                  key={d.value}
                  type="button"
                  onClick={() => setDietType(d.value)}
                  className={`rounded-md py-1.5 text-xs font-semibold transition ${
                    dietType === d.value ? "bg-ember text-[#140E05]" : "bg-canvas text-ink-muted hover:text-ink"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {error && (
          <div className="mt-3 rounded-md bg-danger/15 px-3 py-2 text-xs text-danger">{error}</div>
        )}

        {/* Before -> After readout */}
        <div className="mt-4 space-y-2.5 rounded-md bg-canvas p-4">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-ink">Impact preview</span>
            <span className="text-ink-muted">{busy ? "Calculating…" : "Zero DB writes"}</span>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <div className="rounded-md bg-surface p-3">
              <p className="text-[11px] text-ink-muted">Readiness</p>
              <p
                className={`mt-1 text-sm font-bold capitalize ${
                  next?.readiness.level === "red"
                    ? "text-danger"
                    : next?.readiness.level === "amber"
                    ? "text-ember"
                    : "text-sage"
                }`}
              >
                {next?.readiness.level ?? base.readiness.level}
              </p>
              <p className="mt-0.5 truncate text-[11px] text-ink-muted">
                {next?.readiness.reasons.join(", ") || base.readiness.reasons.join(", ")}
              </p>
            </div>

            <div className="rounded-md bg-surface p-3">
              <p className="text-[11px] text-ink-muted">Workout</p>
              <p className="mt-1 text-sm font-bold text-ink tabular-nums">
                {wkFrom !== wkTo ? (
                  <>
                    <span className="font-normal text-ink-muted">{wkFrom}m</span>{" "}
                    <span className="text-ember">→</span> {wkTo}m
                  </>
                ) : (
                  `${wkTo} min`
                )}
              </p>
              <p className="mt-0.5 truncate text-[11px] text-ink-muted">
                {next?.workout.items.length ?? 0} exercise(s)
              </p>
            </div>

            <div className="rounded-md bg-surface p-3">
              <p className="text-[11px] text-ink-muted">Dinner</p>
              <p className="mt-1 text-sm font-bold text-ink tabular-nums">
                {dnFrom !== dnTo ? (
                  <>
                    <span className="font-normal text-ink-muted">₹{dnFrom}</span>{" "}
                    <span className="text-ember">→</span> ₹{dnTo}
                  </>
                ) : (
                  `₹${dnTo}`
                )}
              </p>
              <p className="mt-0.5 truncate text-[11px] text-ink-muted">
                {next?.dinner.items.map((i) => i.name).join(", ") || "No match in budget"}
              </p>
            </div>
          </div>

          {sim?.trace && sim.trace.length > 0 && (
            <div className="space-y-1.5 pt-2">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-sage">
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>Preserved: {sim.plan.preserved.join(" · ")}</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {sim.trace.map((tr, i) => (
                  <span
                    key={`${tr.rule_id}-${i}`}
                    title={tr.effect}
                    className="rounded bg-surface-inner px-2 py-0.5 text-[10px] font-medium text-ink-muted"
                  >
                    {tr.rule_id} · {tr.domain.replace("_", " ")}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <p className="text-[11px] text-ink-muted">
            Apply saves time, budget &amp; gym caps. Sleep &amp; diet remain preview-only.
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[38px] rounded-md bg-surface-inner px-4 text-xs font-medium text-ink hover:bg-canvas"
            >
              Discard
            </button>
            <button
              type="button"
              disabled={applying}
              onClick={() => void handleApply()}
              className="min-h-[38px] rounded-md bg-ember px-4 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-50"
            >
              {applying ? "Applying…" : "Apply to today"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
