import React from "react";
import { Database, RotateCcw, Trash2 } from "lucide-react";
import type { ConstraintPromotion, MemoryResponse } from "../types/api";

interface Props {
  memory: MemoryResponse | null;
  busy?: boolean;
  onPromote: (promo: ConstraintPromotion, action: "accept" | "dismiss") => Promise<void>;
  onClear: (kind: "standing_default" | "dismissed_promotion" | "preferred_exercise", key: string) => Promise<void>;
  onSeedDemo: () => Promise<void>;
}

export const MemoryPanel: React.FC<Props> = ({
  memory,
  busy,
  onPromote,
  onClear,
  onSeedDemo,
}) => {
  return (
    <section className="ripple-card space-y-4 rounded-md p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">Adaptive Memory &amp; Preferences</h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            Deterministic rules only (3+ repeats in 14 days). Inspect, accept, or undo anything here.
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void onSeedDemo()}
          className="inline-flex min-h-[36px] items-center gap-1.5 rounded-md bg-surface-inner px-3.5 text-xs font-semibold text-ink transition hover:bg-ember hover:text-[#140E05] disabled:opacity-50"
        >
          <Database className="h-3.5 w-3.5" />
          Load 5-day sample log
        </button>
      </div>

      {!memory ? (
        <p className="text-xs text-ink-muted">Loading memory state…</p>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {/* Stated by user */}
          <div className="space-y-2.5 rounded-md bg-surface-inner p-3.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">Stated by you</span>
              <span className="rounded bg-canvas px-2 py-0.5 text-[10px] font-medium text-ink-muted">
                Explicit
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5 text-[11px]">
              <span className="rounded bg-canvas px-2 py-1 capitalize text-ink">
                {memory.stated.diet_type.replace("_", "-")}
              </span>
              <span className="rounded bg-canvas px-2 py-1 capitalize text-ink-muted">
                Goal: {memory.stated.goal.replace("_", " ")}
              </span>
              {memory.stated.allergens.map((a) => (
                <span key={a} className="rounded bg-canvas px-2 py-1 text-ink-muted">
                  No {a}
                </span>
              ))}
            </div>

            {memory.stated.defaults.length > 0 ? (
              <ul className="space-y-1.5">
                {memory.stated.defaults.map((d) => (
                  <li
                    key={d.key}
                    className="flex items-center justify-between gap-2 rounded bg-canvas px-2.5 py-2 text-xs text-ink"
                  >
                    <span>{d.label}</span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void onClear("standing_default", d.key)}
                      className="inline-flex items-center gap-1 text-[11px] text-ink-muted hover:text-danger disabled:opacity-40"
                    >
                      <Trash2 className="h-3 w-3" />
                      Reset
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[11px] text-ink-muted">
                No promoted standing defaults yet.
              </p>
            )}

            {memory.stated.preferred_exercises.length > 0 && (
              <div className="pt-1">
                <p className="mb-1.5 text-[11px] text-ink-muted">
                  Preferred exercises ({memory.stated.preferred_exercises.length})
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {memory.stated.preferred_exercises.map((id) => (
                    <button
                      key={id}
                      type="button"
                      disabled={busy}
                      onClick={() => void onClear("preferred_exercise", id)}
                      className="inline-flex items-center gap-1 rounded bg-canvas px-2 py-1 text-[11px] text-ink hover:text-danger"
                    >
                      {id.replace(/_/g, " ")} ×
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Observed patterns */}
          <div className="space-y-2.5 rounded-md bg-surface-inner p-3.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">Observed patterns (14d)</span>
              <span className="rounded bg-ember/15 px-2 py-0.5 text-[10px] font-semibold text-ember">
                Inferred
              </span>
            </div>

            {memory.inferred.promotions.length > 0 ? (
              <ul className="space-y-2">
                {memory.inferred.promotions.map((p) => (
                  <li key={p.key} className="space-y-2 rounded bg-canvas p-2.5 text-xs">
                    <p className="text-ink">{p.message}</p>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onPromote(p, "accept")}
                        className="rounded-md bg-ember px-3 py-1 text-[11px] font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-40"
                      >
                        Make default
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onPromote(p, "dismiss")}
                        className="rounded-md bg-surface-inner px-3 py-1 text-[11px] text-ink-muted hover:text-ink disabled:opacity-40"
                      >
                        Dismiss
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[11px] text-ink-muted">
                No repeated override patterns yet. Tap &ldquo;Load 5-day sample log&rdquo; above or use a constraint 3+ times in 14 days.
              </p>
            )}

            {memory.inferred.dismissed_promotions.length > 0 && (
              <div className="space-y-1 pt-1">
                <p className="text-[11px] text-ink-muted">Dismissed suggestions</p>
                {memory.inferred.dismissed_promotions.map((key) => (
                  <div
                    key={key}
                    className="flex items-center justify-between rounded bg-canvas px-2.5 py-1.5 text-[11px] text-ink-muted"
                  >
                    <span>{key}</span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void onClear("dismissed_promotion", key)}
                      className="inline-flex items-center gap-1 text-ink hover:text-ember"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Restore
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div className="flex flex-wrap gap-3 pt-1 text-[11px] text-ink-muted tabular-nums">
              <span>Workouts: +{memory.feedback_counts.workout_accept} / -{memory.feedback_counts.workout_reject}</span>
              <span>Meals: +{memory.feedback_counts.meal_accept} / -{memory.feedback_counts.meal_reject}</span>
              <span>Swaps: {memory.feedback_counts.exercise_swap}</span>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
