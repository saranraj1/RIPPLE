import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Dumbbell,
  MessageSquare,
  Timer,
  Wallet,
  X,
} from "lucide-react";
import type { ResolvedMealItem, RippleExtractionProposal } from "../types/api";

interface Props {
  proposal: RippleExtractionProposal;
  resolvedMeals?: ResolvedMealItem[];
  rawText: string;
  latencyMs: number;
  onConfirm: (edited: RippleExtractionProposal, resolvedMeals?: ResolvedMealItem[]) => Promise<void>;
  onCancel: () => void;
}

export const ConfirmCard: React.FC<Props> = ({
  proposal,
  resolvedMeals,
  rawText,
  latencyMs,
  onConfirm,
  onCancel,
}) => {
  const [edited, setEdited] = useState<RippleExtractionProposal>(proposal);
  const [resolvedState, setResolvedState] = useState<ResolvedMealItem[]>(resolvedMeals ?? []);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const handlePickCandidate = (idx: number, foodId: string) => {
    const item = resolvedState[idx];
    if (!item) return;
    const picked = item.candidates.find((c) => c.food_id === foodId);
    if (!picked) return;
    const next = [...resolvedState];
    next[idx] = {
      ...item,
      status: "resolved",
      food_id: picked.food_id,
      food_name: picked.name,
      confidence: picked.score,
    };
    setResolvedState(next);
  };

  const handleConfirm = async () => {
    setFormError(null);
    for (let i = 0; i < edited.meal_items.length; i++) {
      const m = edited.meal_items[i];
      if (!m.name_as_said.trim()) {
        setFormError(`Meal item #${i + 1} name cannot be empty.`);
        return;
      }
      if (m.qty !== null && (!Number.isFinite(m.qty) || m.qty <= 0 || m.qty > 50)) {
        setFormError(`Quantity for "${m.name_as_said}" must be greater than 0 and at most 50.`);
        return;
      }
    }

    setBusy(true);
    try {
      let syncedResolved: ResolvedMealItem[] | undefined;
      if (resolvedState.length > 0 && resolvedState.length === edited.meal_items.length) {
        syncedResolved = resolvedState.map((rm, idx) => ({
          ...rm,
          name_as_said: edited.meal_items[idx].name_as_said.trim(),
          qty: edited.meal_items[idx].qty,
          unit: edited.meal_items[idx].unit,
          slot: edited.meal_items[idx].slot,
        }));
      }
      const trimmedEdited: RippleExtractionProposal = {
        ...edited,
        meal_items: edited.meal_items.map((m) => ({
          ...m,
          name_as_said: m.name_as_said.trim(),
        })),
      };
      await onConfirm(trimmedEdited, syncedResolved);
    } catch (e) {
      setFormError(e instanceof Error ? e.message : "Could not save confirmation. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const hasPain = edited.readiness.pain.length > 0;
  const timeConstraint = edited.constraints.find((c) => c.type === "time_min");
  const budgetConstraint = edited.constraints.find((c) => c.type === "budget_inr");
  const otherConstraints = edited.constraints.filter(
    (c) => c.type !== "time_min" && c.type !== "budget_inr"
  );

  return (
    <div className="ripple-card-ember rounded-2xl p-5 sm:p-6">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <MessageSquare className="h-5 w-5 text-ember" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-display text-2xl font-bold leading-none text-ink">
                Confirm Input
              </h3>
              {latencyMs > 0 && Number.isFinite(latencyMs) && (
                <span className="rounded-full border border-hairline bg-surface-inner px-2.5 py-0.5 text-[10px] font-medium text-ink-muted tabular-nums">
                  Sarvam 105B · {Math.round(latencyMs)} ms
                </span>
              )}
            </div>
            <p className="mt-1 text-xs text-ink-muted tabular-nums">
              Review before saving. Nothing updates until you confirm.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onCancel}
          disabled={busy}
          aria-label="Cancel proposal"
          className="rounded-full border border-hairline p-1.5 text-ink-muted hover:text-ink disabled:opacity-40"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Quoted Tanglish input box */}
      <div className="mb-4 rounded-xl border border-hairline bg-[#09120E] px-4 py-3.5 text-sm leading-relaxed text-ink sm:text-base">
        <span className="mr-1.5 font-serif text-xl text-ember">&ldquo;</span>
        {rawText}
        <span className="ml-1.5 font-serif text-xl text-ember">&rdquo;</span>
      </div>

      {/* 3-column horizontal parsed strip */}
      <div className="mb-4 grid grid-cols-1 divide-y divide-[rgba(242,240,236,0.08)] rounded-xl bg-surface-inner sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        <div className="flex items-center gap-3 px-4 py-3">
          <Timer className="h-5 w-5 shrink-0 text-ember" />
          <div className="text-xs">
            <p className="text-ink-muted">Time limit</p>
            <p className="font-display text-xl font-bold leading-tight text-ink tabular-nums">
              {timeConstraint?.value != null ? `${String(timeConstraint.value)} min` : "—"}{" "}
              <span className="font-sans text-xs font-normal text-ink-muted">
                ({timeConstraint?.applies_to || "workout"})
              </span>
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 px-4 py-3">
          <Wallet className="h-5 w-5 shrink-0 text-ember" />
          <div className="text-xs">
            <p className="text-ink-muted">Dinner budget</p>
            <p className="font-display text-xl font-bold leading-tight text-ink tabular-nums">
              {budgetConstraint?.value != null ? `₹${budgetConstraint.value}` : "—"}{" "}
              <span className="font-sans text-xs font-normal text-ink-muted">
                ({budgetConstraint?.applies_to || "dinner"})
              </span>
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 px-4 py-3">
          <Dumbbell className="h-5 w-5 shrink-0 text-ember" />
          <div className="text-xs">
            <p className="text-ink-muted">Recent workout</p>
            <p className="font-display text-xl font-bold leading-tight text-ink">
              {edited.workout_reference.muscle || "—"}{" "}
              <span className="font-sans text-xs font-normal text-ink-muted">
                ({edited.workout_reference.when || "none"})
              </span>
            </p>
          </div>
        </div>
      </div>

      {/* Extra editable meal items & other constraints */}
      {(edited.meal_items.length > 0 || otherConstraints.length > 0 || edited.readiness.sleep_hours !== null || edited.readiness.soreness.length > 0) && (
        <div className="mb-4 space-y-2.5">
          {edited.meal_items.map((item, idx) => (
            <div
              key={idx}
              className="flex flex-wrap items-center gap-2 rounded-xl border border-white/10 bg-surface-inner px-3 py-2 text-xs"
            >
              <input
                type="text"
                aria-label={`Meal item ${idx + 1} name`}
                value={item.name_as_said}
                onChange={(e) => {
                  const newName = e.target.value;
                  const next = [...edited.meal_items];
                  next[idx] = { ...item, name_as_said: newName };
                  setEdited({ ...edited, meal_items: next });
                  // Clear stale resolved food_id if the user rewrites the food name; restore if reverted
                  if (resolvedState[idx]) {
                    const orig = resolvedMeals?.[idx];
                    const nextRes = [...resolvedState];
                    if (orig && newName.trim() === orig.name_as_said.trim()) {
                      nextRes[idx] = { ...orig };
                    } else {
                      nextRes[idx] = {
                        ...resolvedState[idx],
                        name_as_said: newName,
                        status: "unresolved",
                        food_id: null,
                        food_name: null,
                        confidence: 0,
                        candidates: [],
                      };
                    }
                    setResolvedState(nextRes);
                  }
                }}
                className="min-w-0 flex-1 rounded-lg border border-hairline bg-canvas px-2.5 py-1 text-sm text-ink focus:border-ember/50 focus:outline-none"
              />
              <input
                type="number"
                min={0}
                max={50}
                step="0.25"
                aria-label={`Quantity for ${item.name_as_said || `meal item ${idx + 1}`}`}
                placeholder="qty"
                value={item.qty ?? ""}
                onChange={(e) => {
                  const next = [...edited.meal_items];
                  next[idx] = { ...item, qty: e.target.value === "" ? null : Number(e.target.value) };
                  setEdited({ ...edited, meal_items: next });
                }}
                className="w-20 rounded-lg border border-hairline bg-canvas px-2.5 py-1 text-sm text-ink tabular-nums focus:border-ember/50 focus:outline-none"
              />
              <select
                aria-label={`Meal slot for ${item.name_as_said || `meal item ${idx + 1}`}`}
                value={item.slot ?? ""}
                onChange={(e) => {
                  const val = e.target.value;
                  const next = [...edited.meal_items];
                  next[idx] = {
                    ...item,
                    slot: val ? (val as "breakfast" | "lunch" | "dinner" | "snack") : null,
                  };
                  setEdited({ ...edited, meal_items: next });
                }}
                className="rounded-full border border-sage/30 bg-sage-soft px-2.5 py-0.5 text-sage focus:border-ember/50 focus:outline-none"
              >
                <option value="">unspecified</option>
                <option value="breakfast">breakfast</option>
                <option value="lunch">lunch</option>
                <option value="dinner">dinner</option>
                <option value="snack">snack</option>
              </select>
              {resolvedState[idx] && (
                resolvedState[idx].candidates.length > 0 &&
                (resolvedState[idx].status === "ambiguous" ||
                  resolvedMeals?.[idx]?.status === "ambiguous") ? (
                  <select
                    aria-label={`Choose match for ${item.name_as_said}`}
                    value={resolvedState[idx].food_id ?? ""}
                    onChange={(e) => handlePickCandidate(idx, e.target.value)}
                    className={`max-w-full rounded-lg border px-2 py-1 text-xs font-medium focus:border-ember focus:outline-none ${
                      resolvedState[idx].status === "resolved"
                        ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                        : "border-ember/50 bg-canvas text-ember"
                    }`}
                  >
                    <option value="" disabled>
                      Pick match ({resolvedState[idx].candidates.length})…
                    </option>
                    {resolvedState[idx].candidates.map((cand) => (
                      <option key={cand.food_id} value={cand.food_id}>
                        {cand.name} ({Math.round(cand.score)}%)
                      </option>
                    ))}
                  </select>
                ) : (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                      resolvedState[idx].status === "resolved"
                        ? "bg-emerald-500/15 text-emerald-300"
                        : resolvedState[idx].status === "ambiguous"
                        ? "bg-amber/15 text-amber"
                        : "bg-danger/15 text-danger"
                    }`}
                  >
                    {resolvedState[idx].status === "resolved"
                      ? `Matched: ${resolvedState[idx].food_name}`
                      : `Clarify: ${resolvedState[idx].status}`}
                  </span>
                )
              )}
            </div>
          ))}

          {(otherConstraints.length > 0 || edited.readiness.sleep_hours !== null || edited.readiness.soreness.length > 0) && (
            <div className="flex flex-wrap gap-2 text-xs">
              {otherConstraints.map((c, i) => (
                <span key={i} className="inline-flex items-center gap-1.5 rounded-full border border-sage/30 bg-sage-soft px-3 py-1 text-sage">
                  <span>{c.type}: {String(c.value)} ({c.scope})</span>
                  <span className="rounded bg-sage/20 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider">Explicit</span>
                </span>
              ))}
              {edited.readiness.sleep_hours !== null && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber/30 bg-amber/10 px-3 py-1 text-amber tabular-nums">
                  <span>Sleep: {edited.readiness.sleep_hours}h</span>
                  <span className="rounded bg-amber/20 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider">Explicit</span>
                </span>
              )}
              {edited.readiness.soreness.map((s, i) => (
                <span key={i} className="inline-flex items-center gap-1.5 rounded-full border border-amber/30 bg-amber/10 px-3 py-1 text-amber">
                  <span>Soreness: {s.region} ({s.level}/10)</span>
                  <span className="rounded bg-amber/20 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider">Interpreted</span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {edited.needs_clarification.length > 0 && (
        <div className="mb-3 flex items-start gap-2 rounded-xl border border-amber/35 bg-amber/10 px-3.5 py-2.5 text-xs text-amber">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div className="space-y-0.5">
            {edited.needs_clarification.map((q, i) => (
              <p key={i}>{q}</p>
            ))}
          </div>
        </div>
      )}

      {/* Pain safety check bar */}
      <div
        className={`mb-5 flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-medium ${
          hasPain
            ? "border-danger/40 bg-danger/10 text-danger"
            : "border-sage/30 bg-sage-soft text-ink"
        }`}
      >
        {hasPain ? (
          <>
            <AlertTriangle className="h-4 w-4 shrink-0 text-danger" />
            <span>
              Pain flag detected:{" "}
              {edited.readiness.pain.map((p) => p.region).join(", ")} (will exclude aggravating exercises).
            </span>
          </>
        ) : (
          <>
            <CheckCircle2 className="h-4 w-4 shrink-0 text-sage" />
            <span>No pain flag detected.</span>
          </>
        )}
      </div>

      {formError && (
        <div className="mb-4 rounded-xl border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-xs font-medium text-danger">
          {formError}
        </div>
      )}

      <div className="flex flex-col gap-2.5 sm:flex-row sm:justify-center">
        <button
          type="button"
          onClick={handleConfirm}
          disabled={busy}
          className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-ember px-8 py-2.5 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-40"
        >
          <span>{busy ? "Saving..." : "Confirm & Replan"}</span>
        </button>
        <button
          type="button"
          onClick={onCancel}
          disabled={busy}
          className="min-h-[44px] rounded-full border border-hairline bg-surface-inner px-8 py-2.5 text-sm font-medium text-ink-muted hover:text-ink disabled:opacity-40"
        >
          Cancel
        </button>
      </div>
    </div>
  );
};
