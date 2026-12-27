import React, { useState } from "react";
import {
  AlertTriangle,
  Dumbbell,
  MessageSquare,
  Timer,
  Wallet,
  X,
} from "lucide-react";
import type {
  MessAddonSuggestion,
  NutritionLabelParsed,
  NutritionLabelProposal,
  ResolvedMealItem,
  RippleExtractionProposal,
} from "../types/api";
import { t } from "../i18n/uiStrings";

interface Props {
  proposal: RippleExtractionProposal;
  resolvedMeals?: ResolvedMealItem[];
  nutritionLabel?: NutritionLabelParsed | null;
  messAddons?: MessAddonSuggestion[];
  rawText: string;
  latencyMs: number;
  preferredLanguage?: string;
  uiLang?: string;
  onConfirm: (
    edited: RippleExtractionProposal,
    resolvedMeals?: ResolvedMealItem[],
    nutritionLabel?: NutritionLabelProposal | null
  ) => Promise<void>;
  onCancel: () => void;
}

export const ConfirmCard: React.FC<Props> = ({
  proposal,
  resolvedMeals,
  nutritionLabel,
  messAddons,
  rawText,
  latencyMs,
  preferredLanguage = "en-IN",
  uiLang = "en-IN",
  onConfirm,
  onCancel,
}) => {
  const [edited, setEdited] = useState<RippleExtractionProposal>(proposal);
  const [resolvedState, setResolvedState] = useState<ResolvedMealItem[]>(resolvedMeals ?? []);
  const [labelState, setLabelState] = useState<NutritionLabelProposal | null>(
    nutritionLabel?.proposal ?? null
  );
  const [servingsDraft, setServingsDraft] = useState<string>(
    nutritionLabel?.proposal ? String(nutritionLabel.proposal.servings_eaten) : "1"
  );
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const liveMacroCheck = (() => {
    if (!labelState) return null;
    const { kcal, protein_g, carbs_g, fat_g } = labelState;
    if (protein_g === null || carbs_g === null || fat_g === null || kcal === null || kcal <= 0) {
      return null;
    }
    const expected = Math.round((4 * protein_g + 4 * carbs_g + 9 * fat_g) * 10) / 10;
    const pctDiff = Math.round(((kcal - expected) / kcal) * 1000) / 10;
    const warning = Math.abs(pctDiff) > 20;
    return {
      expected_kcal: expected,
      printed_kcal: kcal,
      pct_diff: pctDiff,
      warning,
      warning_message: warning
        ? `Printed energy (${Math.round(kcal)} kcal) diverges ${Math.abs(pctDiff).toFixed(1)}% from 4P + 4C + 9F estimate (${Math.round(expected)} kcal). Please verify before logging.`
        : null,
    };
  })();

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

    if (labelState) {
      const servingsVal = servingsDraft.trim() === "" ? NaN : Number(servingsDraft);
      if (!Number.isFinite(servingsVal) || servingsVal < 0.1 || servingsVal > 20) {
        setFormError("Servings eaten must be between 0.1 and 20.");
        return;
      }
      const labelNumericFields = [
        ["serving_size_g", "Serving (g)"],
        ["kcal", "kcal"],
        ["protein_g", "Protein (g)"],
        ["carbs_g", "Carbs (g)"],
        ["fat_g", "Fat (g)"],
        ["fiber_g", "Fiber (g)"],
        ["sugar_g", "Sugar (g)"],
        ["sodium_mg", "Sodium (mg)"],
        ["price_inr", "Price (₹)"],
      ] as const;
      for (const [field, fieldLabel] of labelNumericFields) {
        const val = labelState[field];
        if (val !== null && (!Number.isFinite(val) || val < 0)) {
          setFormError(`${fieldLabel} must be a non-negative number.`);
          return;
        }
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
      const validatedLabel: NutritionLabelProposal | null = labelState
        ? { ...labelState, servings_eaten: Number(servingsDraft) }
        : null;
      await onConfirm(trimmedEdited, syncedResolved, validatedLabel);
    } catch (e) {
      setFormError(e instanceof Error ? e.message : "Could not save confirmation. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const hasPain = edited.readiness.pain.length > 0;
  const hasAmbiguousMeal = resolvedState.some(
    (r) => r.status === "ambiguous" || r.status === "unresolved"
  );
  const needsClarify = edited.needs_clarification.length > 0 || hasAmbiguousMeal;
  const [showDetails, setShowDetails] = useState<boolean>(needsClarify);

  const timeConstraint = edited.constraints.find((c) => c.type === "time_min");
  const budgetConstraint = edited.constraints.find((c) => c.type === "budget_inr");
  const otherConstraints = edited.constraints.filter(
    (c) => c.type !== "time_min" && c.type !== "budget_inr"
  );

  const previewRules: Array<{ code: string; label: string; tone: "danger" | "ember" | "sage" }> = [];
  if (hasPain) {
    previewRules.push({ code: "R8", label: "Safety override", tone: "danger" });
  }
  if (edited.readiness.sleep_hours !== null && edited.readiness.sleep_hours <= 5.5) {
    previewRules.push({ code: "R2", label: "Recovery day", tone: "ember" });
  }
  if (timeConstraint?.value != null && Number(timeConstraint.value) <= 30) {
    previewRules.push({ code: "R1", label: "Time compress", tone: "ember" });
  }
  if (budgetConstraint?.value != null && Number(budgetConstraint.value) <= 75) {
    previewRules.push({ code: "R1", label: "Budget cap", tone: "ember" });
  }
  if (otherConstraints.some((c) => c.type === "gym_ok" && c.value === false)) {
    previewRules.push({ code: "R3", label: "Home swap", tone: "sage" });
  }

  const humanSummary = (() => {
    if (labelState) {
      const name = labelState.product_name || "a packaged product";
      const parts: string[] = [];
      if (labelState.kcal !== null) parts.push(`${Math.round(labelState.kcal)} kcal`);
      if (labelState.protein_g !== null) parts.push(`${labelState.protein_g}g protein`);
      const basisLabel =
        labelState.basis === "per_100g"
          ? "per 100g"
          : labelState.basis === "per_serving"
          ? "per serving"
          : "";
      const detail = parts.length > 0 ? ` (${parts.join(", ")}${basisLabel ? ` ${basisLabel}` : ""})` : "";
      return `I read ${name}${detail}. Log ${labelState.servings_eaten} serving${
        labelState.servings_eaten === 1 ? "" : "s"
      }?`;
    }
    const parts: string[] = [];
    if (edited.readiness.sleep_hours !== null) {
      parts.push(`${edited.readiness.sleep_hours}h sleep`);
    }
    if (edited.readiness.soreness.length > 0) {
      parts.push(`sore ${edited.readiness.soreness.map((s) => s.region).join(", ")}`);
    }
    if (edited.readiness.pain.length > 0) {
      parts.push(`${edited.readiness.pain.map((p) => p.region).join(", ")} pain`);
    }
    if (timeConstraint?.value != null) {
      parts.push(`${String(timeConstraint.value)} min to train`);
    }
    if (budgetConstraint?.value != null) {
      parts.push(`₹${budgetConstraint.value} for dinner`);
    }
    const gymC = otherConstraints.find((c) => c.type === "gym_ok");
    if (gymC?.value === false) {
      parts.push("home workout only");
    }
    if (edited.meal_items.length > 0) {
      const names = edited.meal_items
        .map((m) => `${m.qty != null ? `${m.qty} ` : ""}${m.name_as_said}`)
        .slice(0, 3)
        .join(", ");
      parts.push(names + (edited.meal_items.length > 3 ? ` +${edited.meal_items.length - 3} more` : ""));
    }
    if (parts.length === 0) {
      return "I parsed your update. Review and confirm when ready.";
    }
    const joined =
      parts.length === 1
        ? parts[0]
        : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
    return `I heard ${joined}. Sound right?`;
  })();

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

      {/* Calm plain-English 1-sentence summary */}
      <div className="mb-3 rounded-xl bg-surface-inner px-4 py-3.5 text-sm leading-relaxed text-ink sm:text-base">
        {humanSummary}
      </div>

      {/* Compact Who Checked This provenance strip */}
      <div className="mb-3 rounded-lg border border-hairline bg-canvas/60 px-3 py-2 font-mono text-[10px] leading-relaxed text-ink-muted">
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <span className="font-semibold text-sage">Plain Python</span>
          <span>Did every nutrition sum, budget rank, and safety check. No AI touches the math.</span>
        </div>
        <div className="mt-1 flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <span className="font-semibold text-ember">Sarvam AI</span>
          <span className="tabular-nums">
            {latencyMs > 0 && Number.isFinite(latencyMs)
              ? `Sarvam 105B · ${Math.round(latencyMs)} ms`
              : "Offline / manual mode"}
          </span>
        </div>
      </div>

      {/* Deterministic rule preview chips */}
      {previewRules.length > 0 && !labelState && (
        <div className="mb-3 flex flex-wrap items-center gap-1.5" aria-label="Rules that will run">
          <span className="mr-1 text-xs font-medium text-ink-muted">Preview rules:</span>
          {previewRules.map((r) => (
            <span
              key={`${r.code}-${r.label}`}
              className={`rounded-md px-2 py-0.5 text-xs font-semibold ${
                r.tone === "danger"
                  ? "bg-danger/15 text-danger"
                  : r.tone === "ember"
                  ? "bg-ember/15 text-ember"
                  : "bg-sage-soft text-sage"
              }`}
            >
              {r.code} · {r.label}
            </span>
          ))}
        </div>
      )}

      {/* Always-visible safety warning for macro divergence (>20%) */}
      {liveMacroCheck?.warning && liveMacroCheck.warning_message && (
        <div
          role="alert"
          className="mb-3 flex items-start gap-2 rounded-xl border border-ember/40 bg-[#1D160B] px-3.5 py-2.5 text-xs font-medium text-champagne"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-ember" />
          <span>{liveMacroCheck.warning_message}</span>
        </div>
      )}

      {/* Hostel mess cheapest protein add-ons (deterministic, from user local prices) */}
      {messAddons && messAddons.length > 0 && !labelState && (
        <div className="mb-3 rounded-xl border border-hairline bg-surface px-3.5 py-3">
          <p className="text-[11px] font-medium text-ink-muted">
            Keep your mess meal — cheapest protein add-ons (from your local prices):
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {messAddons.slice(0, 3).map((addon) => (
              <span
                key={addon.food_id}
                className="inline-flex items-center rounded-lg bg-surface-inner px-2.5 py-1 text-xs text-ink tabular-nums"
                title={addon.note}
              >
                <span className="font-medium">{addon.name}</span>
                <span className="ml-1.5 text-ink-muted">
                  · ≈₹{Math.round(addon.approx_price_inr)} · ~{addon.protein_g}g protein
                </span>
              </span>
            ))}
          </div>
          <p className="mt-1.5 text-[10px] text-ink-muted">
            Approx local prices — editable anytime in Nutrition.
          </p>
        </div>
      )}

      {/* Always-visible Edit details toggle */}
      <div className="mb-3 flex items-center justify-between gap-2">
        <button
          type="button"
          aria-expanded={showDetails}
          onClick={() => setShowDetails((v) => !v)}
          className="text-xs font-medium text-ink-muted underline-offset-2 transition hover:text-ink hover:underline"
        >
          {showDetails ? "Hide details" : "Edit details"}
        </button>
        {!showDetails && (
          <span className="truncate text-[11px] text-ink-muted">
            &ldquo;{rawText.slice(0, 60)}{rawText.length > 60 ? "…" : ""}&rdquo;
          </span>
        )}
      </div>

      {showDetails && (
      <>
      {/* Quoted Tanglish input box */}
      <div className="mb-4 rounded-xl border border-hairline bg-surface px-4 py-3.5 text-sm leading-relaxed text-ink sm:text-base">
        <span className="mr-1.5 font-serif text-xl text-ember">&ldquo;</span>
        {rawText}
        <span className="ml-1.5 font-serif text-xl text-ember">&rdquo;</span>
      </div>

      {/* Editable Nutrition Label table when kind === "nutrition_label" */}
      {labelState && (
        <div className="mb-4 rounded-xl border border-hairline bg-surface-inner p-4 text-xs">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-ink">Scanned label · user-confirmed</span>
            <span className="rounded-full bg-canvas px-2 py-0.5 text-[10px] text-ink-muted">
              Blank stays NULL (never 0)
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-4">
            <label className="sm:col-span-2">
              <span className="text-[10px] text-ink-muted">Product name</span>
              <input
                type="text"
                value={labelState.product_name ?? ""}
                onChange={(e) => setLabelState({ ...labelState, product_name: e.target.value || null })}
                placeholder="Packaged product"
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 text-xs text-ink"
              />
            </label>
            <label>
              <span className="text-[10px] text-ink-muted">Basis</span>
              <select
                value={labelState.basis}
                onChange={(e) =>
                  setLabelState({
                    ...labelState,
                    basis: e.target.value as "per_100g" | "per_serving" | "unknown",
                  })
                }
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2 py-1.5 text-xs text-ink"
              >
                <option value="per_100g">per 100g</option>
                <option value="per_serving">per serving</option>
                <option value="unknown">unknown</option>
              </select>
            </label>
            <label>
              <span className="text-[10px] text-ink-muted">Servings eaten</span>
              <input
                type="number"
                min={0.1}
                max={20}
                step={0.25}
                value={servingsDraft}
                onChange={(e) => {
                  const raw = e.target.value;
                  setServingsDraft(raw);
                  const parsed = raw.trim() === "" ? NaN : Number(raw);
                  if (Number.isFinite(parsed)) {
                    setLabelState({
                      ...labelState,
                      servings_eaten: parsed,
                    });
                  }
                }}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2 py-1.5 text-xs text-ink tabular-nums"
              />
            </label>
          </div>
          <div className="mt-2.5 grid grid-cols-2 gap-2 sm:grid-cols-3">
            {(
              [
                ["serving_size_g", "Serving (g)"],
                ["kcal", "kcal"],
                ["protein_g", "Protein (g)"],
                ["carbs_g", "Carbs (g)"],
                ["fat_g", "Fat (g)"],
                ["fiber_g", "Fiber (g)"],
                ["sugar_g", "Sugar (g)"],
                ["sodium_mg", "Sodium (mg)"],
                ["price_inr", "Price (₹)"],
              ] as const
            ).map(([field, label]) => (
              <label key={field}>
                <span className="text-xs text-ink-muted">{label}</span>
                <input
                  type="number"
                  min={0}
                  step="0.1"
                  value={labelState[field] ?? ""}
                  onChange={(e) =>
                    setLabelState({
                      ...labelState,
                      [field]: e.target.value === "" ? null : Number(e.target.value),
                    })
                  }
                  placeholder="—"
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2 py-1.5 text-xs text-ink tabular-nums"
                />
              </label>
            ))}
          </div>
          {liveMacroCheck?.warning && liveMacroCheck.warning_message && (
            <div
              role="alert"
              className="mt-3 flex items-start gap-2 rounded-lg border border-ember/40 bg-[#1D160B] px-3 py-2 text-[11px] font-medium text-champagne"
            >
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ember" />
              <span>{liveMacroCheck.warning_message}</span>
            </div>
          )}
        </div>
      )}

      {/* 3-column horizontal parsed strip */}
      <div className="mb-4 grid grid-cols-1 divide-y divide-[rgba(242,240,236,0.08)] rounded-xl bg-surface-inner sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        <div className="flex items-center gap-3 px-4 py-3">
          <Timer className="h-5 w-5 shrink-0 text-ember" />
          <div className="text-xs">
            <div className="flex items-center gap-1.5">
              <p className="text-ink-muted">Time limit</p>
              {timeConstraint?.value != null && (
                <span className="rounded bg-sage-soft px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sage">
                  Explicit
                </span>
              )}
            </div>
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
            <div className="flex items-center gap-1.5">
              <p className="text-ink-muted">Dinner budget</p>
              {budgetConstraint?.value != null && (
                <span className="rounded bg-sage-soft px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sage">
                  Explicit
                </span>
              )}
            </div>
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
            <div className="flex items-center gap-1.5">
              <p className="text-ink-muted">Recent workout</p>
              {edited.workout_reference.muscle && (
                <span className="rounded bg-ember/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-ember">
                  Interpreted
                </span>
              )}
            </div>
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
                min={0.1}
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
                        ? "border-sage/40 bg-sage-soft text-sage"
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
                    className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                      resolvedState[idx].status === "resolved"
                        ? "bg-sage-soft text-sage"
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
              <span className="rounded bg-ember/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-ember">
                Interpreted
              </span>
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

      </>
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

      {/* Pain safety check bar (ALWAYS visible when pain flag detected) */}
      {hasPain && (
      <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-xs font-medium text-danger">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0 text-danger" />
          <span>
            Pain flag detected:{" "}
            {edited.readiness.pain.map((p) => p.region).join(", ")} (will exclude aggravating exercises).
          </span>
        </div>
        <span className="rounded bg-danger/20 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-danger">
          Explicit
        </span>
      </div>
      )}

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
          <span>{busy ? "Saving..." : labelState ? t(uiLang, "cta.confirmLog") : t(uiLang, "cta.confirmReplan")}</span>
        </button>
        <button
          type="button"
          onClick={onCancel}
          disabled={busy}
          className="min-h-[44px] rounded-full border border-hairline bg-surface-inner px-8 py-2.5 text-sm font-medium text-ink-muted hover:text-ink disabled:opacity-40"
        >
          {t(uiLang, "cta.cancel")}
        </button>
      </div>
    </div>
  );
};
