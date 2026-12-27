import React, { useCallback, useEffect, useRef, useState } from "react";
import { Bone, Calendar, Camera, Check, ChevronDown, Droplet, FileUp, Flame, Info, Pencil, Plus, Search, Sun, X } from "lucide-react";
import {
  copyPreviousMeals,
  fetchEnergyMetrics,
  fetchGapRescue,
  fetchNutritionAssessment,
  fetchNutritionDay,
  logMealApi,
  parseDocumentMenu,
  searchFoodsApi,
  toggleDayComplete,
  updateBodyMetrics,
  updateFoodPriceApi,
} from "../services/api";
import { CameraCaptureModal } from "./CameraCaptureModal";
import { t } from "../i18n/uiStrings";
import { EnergyMetricsCard } from "./EnergyMetricsCard";
import { NutritionAgentCard } from "./NutritionAgentCard";
import { NutrientGapRescue } from "./NutrientGapRescue";
import type {
  EnergyMetricsResponse,
  FoodSearchItem,
  GapRescueResponse,
  InterpretResponse,
  NutritionAssessmentResponse,
  NutritionDayResponse,
  NutritionLabelParsed,
  PlanBundle,
} from "../types/api";

const NUTRIENT_LABELS: Record<string, string> = {
  protein_g: "Protein",
  calcium_mg: "Calcium",
  iron_mg: "Iron",
  carbs_g: "Carbohydrates",
  fat_g: "Fat",
  fibre_g: "Fibre",
  zinc_mg: "Zinc",
  magnesium_mg: "Magnesium",
  potassium_mg: "Potassium",
  vit_c_mg: "Vitamin C",
  vit_a_mcg: "Vitamin A",
  folate_mcg: "Folate",
};

const RadialRing: React.FC<{ pct: number; color: string }> = ({ pct, color }) => {
  const r = 21;
  const circ = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, pct));
  const offset = circ * (1 - clamped / 100);
  return (
    <div className="relative flex h-12 w-12 shrink-0 items-center justify-center">
      <svg className="h-12 w-12 -rotate-90" viewBox="0 0 52 52" aria-hidden="true">
        <circle cx="26" cy="26" r={r} fill="none" stroke="rgba(250,247,242,0.12)" strokeWidth="4.5" />
        <circle
          cx="26"
          cy="26"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="4.5"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
        />
      </svg>
      <span className="absolute text-[11px] font-semibold text-ink tabular-nums">{Math.round(clamped)}%</span>
    </div>
  );
};

interface Props {
  refreshToken: number;
  preferredLanguage?: string;
  uiLang?: string;
  hasConsent?: boolean;
  sarvamMode?: "live" | "degraded_manual";
  onRequireConsent?: () => void;
  onDocumentParsed?: (interp: InterpretResponse) => void;
  onPlanUpdated?: (pb: PlanBundle) => void;
  onMealLogged?: () => void;
  onOpenHostelKitchen?: () => void;
}

export const NutritionView: React.FC<Props> = ({
  refreshToken,
  preferredLanguage = "en-IN",
  uiLang = "en-IN",
  hasConsent = false,
  sarvamMode = "live",
  onRequireConsent,
  onDocumentParsed,
  onPlanUpdated,
  onMealLogged,
  onOpenHostelKitchen,
}) => {
  const docInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const loadIdRef = useRef(0);
  const activityReqIdRef = useRef(0);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);
  const [docBusy, setDocBusy] = useState(false);
  const [docNote, setDocNote] = useState<string | null>(null);
  const [docLabel, setDocLabel] = useState<NutritionLabelParsed | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [showAllDetails, setShowAllDetails] = useState(false);

  const handleDocumentFile = useCallback(
    async (file: File) => {
      if (!hasConsent) {
        onRequireConsent?.();
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        setDocNote("File exceeds 10 MB limit. Upload a smaller PDF or image.");
        return;
      }
      setDocBusy(true);
      setError(null);
      setDocLabel(null);
      setDocNote("Scanning menu or label…");
      try {
        const res = await parseDocumentMenu(file, preferredLanguage);
        if (!mountedRef.current) return;
        if (res.nutrition_label) {
          setDocLabel(res.nutrition_label);
        }
        if (res.status === "pending" && (res.proposal || res.nutrition_label?.proposal)) {
          setDocNote(null);
          onDocumentParsed?.(res);
        } else if (res.status === "parsed_only") {
          const snippet = (res.raw_text || "").trim().slice(0, 180);
          setDocNote(
            snippet
              ? `Extracted text ("${snippet}${res.raw_text.trim().length > 180 ? "…" : ""}"), but automatic matching failed. Please log items below.`
              : "Document read complete, but no structured meal or nutrition label numbers were found."
          );
        } else {
          setDocNote(res.error || "No readable text found. Try brighter lighting or a clearer image.");
        }
      } catch (err) {
        if (!mountedRef.current) return;
        setDocNote(
          err instanceof Error ? err.message : "Could not parse document. Try a clear image or PDF."
        );
      } finally {
        if (mountedRef.current) setDocBusy(false);
      }
    },
    [hasConsent, onDocumentParsed, onRequireConsent, preferredLanguage]
  );
  const [day, setDay] = useState<NutritionDayResponse | null>(null);
  const [assess, setAssess] = useState<NutritionAssessmentResponse | null>(null);
  const [gapRescue, setGapRescue] = useState<GapRescueResponse | null>(null);
  const [energy, setEnergy] = useState<EnergyMetricsResponse | null>(null);
  const [activity, setActivity] = useState("moderate");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<FoodSearchItem[]>([]);
  const [foodTotal, setFoodTotal] = useState<number | null>(null);
  const [editingPriceId, setEditingPriceId] = useState<string | null>(null);
  const [priceDraft, setPriceDraft] = useState("");
  const [priceNote, setPriceNote] = useState<string | null>(null);
  const [slot, setSlot] = useState("lunch");
  const [qtyDraft, setQtyDraft] = useState("1");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [secondaryError, setSecondaryError] = useState<string | null>(null);

  const load = useCallback(async (activityOverride?: string) => {
    const loadId = ++loadIdRef.current;
    const act = activityOverride ?? activity;
    try {
      setError(null);
      setSecondaryError(null);
      const failedParts: string[] = [];
      const [d, a, g, e] = await Promise.all([
        fetchNutritionDay(),
        fetchNutritionAssessment(7),
        fetchGapRescue().catch(() => {
          failedParts.push("gap rescue");
          return null;
        }),
        fetchEnergyMetrics(act).catch(() => {
          failedParts.push("energy metrics");
          return null;
        }),
      ]);
      if (loadId !== loadIdRef.current || !mountedRef.current) return;
      setDay(d);
      setAssess(a);
      setGapRescue(g);
      setEnergy(e);
      if (failedParts.length > 0) {
        setSecondaryError(`Could not load ${failedParts.join(" and ")}.`);
      }
    } catch (e) {
      if (loadId === loadIdRef.current && mountedRef.current) {
        setError(e instanceof Error ? e.message : "Failed to load nutrition data.");
      }
    }
  }, [activity]);

  useEffect(() => {
    let cancelled = false;
    load();
    searchFoodsApi("")
      .then((res) => {
        if (!cancelled && typeof res.total === "number") setFoodTotal(res.total);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [refreshToken, load]);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setResults([]);
      setError(null);
      return;
    }
    const controller = new AbortController();
    const t = window.setTimeout(async () => {
      setError(null);
      try {
        const res = await searchFoodsApi(trimmed, controller.signal);
        if (!controller.signal.aborted) {
          setResults(res.items);
          setError(null);
        }
      } catch (e) {
        if (controller.signal.aborted) return;
        setError(e instanceof Error ? e.message : "Food search failed. Please try again.");
      }
    }, 180);
    return () => {
      window.clearTimeout(t);
      controller.abort();
    };
  }, [query]);

  const handleAdd = async (food: FoodSearchItem) => {
    const qtyVal = Number(qtyDraft);
    if (!Number.isFinite(qtyVal) || qtyVal <= 0 || qtyVal > 50) {
      setError("Enter a valid quantity between 0.25 and 50.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await logMealApi(food.id, qtyVal, slot);
      setQuery("");
      setResults([]);
      setQtyDraft("1");
      await load();
      onMealLogged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not log meal.");
    } finally {
      setBusy(false);
    }
  };

  const handleSavePrice = async (food: FoodSearchItem) => {
    const val = Number(priceDraft);
    if (!Number.isFinite(val) || val <= 0 || val > 5000) {
      setError("Enter a valid price between ₹1 and ₹5,000.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await updateFoodPriceApi(food.id, val);
      setResults((prev) =>
        prev.map((item) =>
          item.id === food.id ? { ...item, approx_price_inr: res.approx_price_inr } : item
        )
      );
      setEditingPriceId(null);
      setPriceDraft("");
      setPriceNote(`Updated ${res.name} price to ₹${res.approx_price_inr}. Dinner plan recalculated.`);
      if (res.plan_bundle && onPlanUpdated) {
        onPlanUpdated(res.plan_bundle);
      }
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not update price.");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleComplete = async () => {
    if (!day) return;
    const nextComplete = !day.is_complete;
    setBusy(true);
    setError(null);
    // Optimistic update so "0 of 7 days complete" updates immediately on click
    setDay((prev) => (prev ? { ...prev, is_complete: nextComplete } : prev));
    setAssess((prev) => {
      if (!prev) return prev;
      const updatedDays = prev.day_completeness.map((d) =>
        d.date === day.date ? { ...d, is_complete: nextComplete } : d
      );
      return {
        ...prev,
        complete_days: updatedDays.filter((d) => d.is_complete).length,
        day_completeness: updatedDays,
      };
    });
    try {
      await toggleDayComplete(day.date, nextComplete);
      await load();
    } catch (e) {
      await load();
      setError(e instanceof Error ? e.message : "Could not update day completion status.");
    } finally {
      setBusy(false);
    }
  };

  const featured = [
    { code: "protein_g", icon: Droplet },
    { code: "calcium_mg", icon: Bone },
    { code: "iron_mg", icon: Droplet },
  ];

  return (
    <div className="space-y-5 pb-28">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            Nutrition &amp; Coverage
          </h1>
          <div className="mt-2.5 inline-flex flex-wrap items-center gap-2 rounded-lg bg-surface px-3 py-1.5 text-xs text-ink-muted">
            <Calendar className="h-3.5 w-3.5 text-ink" />
            <span className="font-semibold text-ink tabular-nums">
              {assess ? `${assess.complete_days} of ${assess.days} days complete` : "Loading…"}
            </span>
            <span>Incomplete days are never counted as zero.</span>
          </div>
        </div>

        {day && (
          <button
            type="button"
            disabled={busy}
            onClick={handleToggleComplete}
            className={`min-h-[42px] rounded-full px-5 py-2 text-xs font-semibold transition ${
              day.is_complete
                ? "border border-sage/45 bg-sage-soft text-sage"
                : "ember-glow bg-ember text-[#140E05] hover:bg-ember-hover"
            }`}
          >
            {day.is_complete ? "Today marked complete" : "Mark today complete"}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-danger/35 bg-danger/10 px-4 py-2.5 text-xs text-danger">
          {error}
        </div>
      )}

      {secondaryError && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-ember/35 bg-surface px-4 py-2.5 text-xs text-ink-muted">
          <span>{secondaryError}</span>
          <button
            type="button"
            onClick={() => void load()}
            className="shrink-0 rounded-md bg-surface-inner px-2.5 py-1 text-xs font-semibold text-ember hover:bg-canvas"
          >
            Retry
          </button>
        </div>
      )}

      {/* Block 1: Calm Today Summary Strip */}
      <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
        <div className="ripple-card min-w-0 rounded-xl p-3.5 sm:p-4">
          <p className="truncate text-[11px] font-medium text-ink-muted">Protein today</p>
          <p className="mt-1 truncate text-lg font-bold text-ink tabular-nums sm:text-xl">
            {day?.nutrients.protein_g?.lower_bound !== null &&
            day?.nutrients.protein_g?.lower_bound !== undefined
              ? `≥ ${day.nutrients.protein_g.lower_bound} g`
              : "Unknown"}
          </p>
        </div>
        <div className="ripple-card min-w-0 rounded-xl p-3.5 sm:p-4">
          <p className="truncate text-[11px] font-medium text-ink-muted">Spent today</p>
          <p className="mt-1 truncate text-lg font-bold text-ink tabular-nums sm:text-xl">
            ₹{Math.round(day?.approx_cost_inr ?? 0)}
          </p>
        </div>
        <div className="ripple-card min-w-0 rounded-xl p-3.5 sm:p-4">
          <p className="truncate text-[11px] font-medium text-ink-muted">Items logged</p>
          <p className="mt-1 truncate text-lg font-bold text-ink tabular-nums sm:text-xl">
            {day?.logged_item_count ?? 0}
          </p>
        </div>
      </div>

      {/* Reassuring empty state for fresh day (NULL != 0) */}
      {day && day.logged_item_count === 0 && (
        <div className="ripple-card flex flex-col gap-3 rounded-xl px-4 py-3.5 text-xs sm:flex-row sm:items-center sm:justify-between">
          <p className="text-ink-muted">
            Nothing logged yet today — your totals stay blank until you add a meal, never guessed as zero.
          </p>
          <div className="flex shrink-0 flex-wrap gap-2">
            <button
              type="button"
              onClick={() => searchInputRef.current?.focus()}
              className="min-h-[34px] rounded-lg bg-surface-inner px-3 font-semibold text-ink hover:bg-canvas"
            >
              Search food
            </button>
            <button
              type="button"
              onClick={() => {
                if (!hasConsent) {
                  onRequireConsent?.();
                  return;
                }
                const isTouch =
                  typeof window !== "undefined" &&
                  (window.matchMedia?.("(pointer: coarse)").matches || "ontouchstart" in window);
                if (!isTouch && typeof navigator !== "undefined" && Boolean(navigator.mediaDevices?.getUserMedia)) {
                  setCameraOpen(true);
                } else {
                  cameraInputRef.current?.click();
                }
              }}
              className="min-h-[34px] rounded-lg bg-ember px-3 font-semibold text-[#140E05] hover:bg-ember-hover"
            >
              Snap with camera
            </button>
          </div>
        </div>
      )}

      {/* Block 2: Quick manual food search & log */}
      <div className="ripple-card rounded-xl p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-ink">
              {t(uiLang, "heading.quickFoodLog")}{foodTotal !== null ? ` (${foodTotal} foods)` : ""}
            </h2>
            <p className="mt-0.5 text-[11px] text-ink-muted tabular-nums">
              Today: {day?.logged_item_count ?? 0} item(s) · ≈ ₹{day?.approx_cost_inr ?? 0} · {day?.total_mass_g ?? 0} g
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            <input
              ref={docInputRef}
              type="file"
              accept="application/pdf,image/png,image/jpeg,image/webp"
              className="hidden"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                await handleDocumentFile(file);
              }}
            />
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                await handleDocumentFile(file);
              }}
            />
            <button
              type="button"
              disabled={docBusy || sarvamMode === "degraded_manual"}
              onClick={() => {
                if (!hasConsent) {
                  onRequireConsent?.();
                  return;
                }
                const isTouch =
                  typeof window !== "undefined" &&
                  (window.matchMedia?.("(pointer: coarse)").matches || "ontouchstart" in window);
                if (!isTouch && typeof navigator !== "undefined" && Boolean(navigator.mediaDevices?.getUserMedia)) {
                  setCameraOpen(true);
                } else {
                  cameraInputRef.current?.click();
                }
              }}
              aria-label="Snap with camera"
              title="Snap with camera"
              className="inline-flex h-[34px] w-[34px] items-center justify-center rounded-lg bg-surface-inner text-ember transition hover:bg-surface-elevated disabled:opacity-45"
            >
              <Camera className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={docBusy || sarvamMode === "degraded_manual"}
              onClick={() => {
                if (!hasConsent) {
                  onRequireConsent?.();
                  return;
                }
                docInputRef.current?.click();
              }}
              aria-label="Upload menu or label"
              title="Upload menu or label"
              className="inline-flex h-[34px] w-[34px] items-center justify-center rounded-lg bg-surface-inner text-ember transition hover:bg-surface-elevated disabled:opacity-45"
            >
              <FileUp className="h-4 w-4" />
            </button>
            <CameraCaptureModal
              open={cameraOpen}
              onCapture={(file) => void handleDocumentFile(file)}
              onClose={() => setCameraOpen(false)}
            />
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setError(null);
                try {
                  const res = await copyPreviousMeals();
                  setPriceNote(`Copied ${res.item_count} item(s) from ${res.copied_from}.`);
                  await load();
                  onMealLogged?.();
                } catch (e) {
                  setError(e instanceof Error ? e.message : "No previous meals to copy.");
                } finally {
                  setBusy(false);
                }
              }}
              className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg bg-surface-inner px-3 text-xs font-semibold text-ink transition hover:bg-ember hover:text-[#140E05] disabled:opacity-45"
            >
              {t(uiLang, "cta.copyYesterday")}
            </button>
          </div>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="relative shrink-0">
            <select
              aria-label="Meal slot"
              value={slot}
              onChange={(e) => setSlot(e.target.value)}
              className="h-[42px] w-full appearance-none rounded-md bg-surface-inner pl-3 pr-9 text-xs font-medium leading-[42px] text-ink focus:outline-none focus:ring-1 focus:ring-ember sm:w-auto"
              style={{ WebkitAppearance: "none", MozAppearance: "none", appearance: "none" }}
            >
              <option value="breakfast">Breakfast</option>
              <option value="lunch">Lunch</option>
              <option value="dinner">Dinner</option>
              <option value="snack">Snack</option>
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
          </div>
          <input
            type="number"
            min={0.25}
            max={50}
            step="0.25"
            aria-label="Quantity to log"
            value={qtyDraft}
            onChange={(e) => setQtyDraft(e.target.value)}
            placeholder="Qty"
            title="Serving quantity"
            className="h-[42px] w-20 rounded-md bg-surface-inner px-3 text-xs text-ink tabular-nums focus:outline-none focus:ring-1 focus:ring-ember"
          />
          <div className="flex h-[42px] flex-1 items-center gap-2 rounded-md bg-surface-inner px-3">
            <Search className="h-4 w-4 shrink-0 text-ink-muted" />
            <input
              ref={searchInputRef}
              type="text"
              aria-label="Search foods"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search food or Tamil alias (e.g. idli, இட்லி, muttai, sambar)..."
              className="min-w-0 flex-1 bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
            />
          </div>
        </div>

        {docLabel && (
          <div className="mt-3 rounded-xl border border-hairline bg-surface-inner p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-ink">
                Detected Nutrition Facts{docLabel.facts.product_name ? `: ${docLabel.facts.product_name}` : ""}{" "}
                <span className="font-normal text-ink-muted">({docLabel.facts.basis.replace("_", " ")})</span>
              </span>
              <div className="flex items-center gap-2">
                <span className="rounded-full bg-canvas px-2 py-0.5 text-[10px] font-medium text-ink-muted">
                  Review only · not auto-logged
                </span>
                <button
                  type="button"
                  onClick={() => setDocLabel(null)}
                  aria-label="Dismiss scanned label preview"
                  className="inline-flex h-6 w-6 items-center justify-center rounded-md text-ink-muted hover:bg-canvas hover:text-ink"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
            <div className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-6">
              <div><span className="text-ink-muted">kcal</span><p className="font-bold text-ink tabular-nums">{docLabel.facts.kcal ?? "—"}</p></div>
              <div><span className="text-ink-muted">Protein</span><p className="font-bold text-ink tabular-nums">{docLabel.facts.protein_g !== null ? `${docLabel.facts.protein_g} g` : "—"}</p></div>
              <div><span className="text-ink-muted">Carbs</span><p className="font-bold text-ink tabular-nums">{docLabel.facts.carbs_g !== null ? `${docLabel.facts.carbs_g} g` : "—"}</p></div>
              <div><span className="text-ink-muted">Fat</span><p className="font-bold text-ink tabular-nums">{docLabel.facts.fat_g !== null ? `${docLabel.facts.fat_g} g` : "—"}</p></div>
              <div><span className="text-ink-muted">Fiber</span><p className="font-bold text-ink tabular-nums">{docLabel.facts.fiber_g !== null ? `${docLabel.facts.fiber_g} g` : "—"}</p></div>
              <div><span className="text-ink-muted">Sodium</span><p className="font-bold text-ink tabular-nums">{docLabel.facts.sodium_mg !== null ? `${docLabel.facts.sodium_mg} mg` : "—"}</p></div>
            </div>
            {docLabel.sanity_check.has_warning && docLabel.sanity_check.warning_message && (
              <div className="mt-2.5 rounded-lg border border-ember/40 bg-[#1D160B] px-3 py-2 text-[11px] font-medium text-champagne">
                {docLabel.sanity_check.warning_message}
              </div>
            )}
          </div>
        )}

        {docNote && (
          <div className="mt-3 rounded-xl border border-ember/35 bg-[#1D160B] px-3 py-2 text-xs text-champagne">
            {docNote}
          </div>
        )}

        {priceNote && (
          <div className="mt-3 rounded-xl border border-sage/35 bg-sage-soft px-3 py-2 text-xs text-sage">
            {priceNote}
          </div>
        )}

        {results.length > 0 && (
          <ul className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {results.map((f) => {
              const isEditing = editingPriceId === f.id;
              return (
                <li
                  key={f.id}
                  className="flex flex-col gap-2 rounded-xl border border-hairline bg-canvas px-3 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0 sm:flex-1">
                    <p className="truncate font-medium text-ink">{f.name}</p>
                    {isEditing ? (
                      <div className="mt-1 flex items-center gap-1.5">
                        <span className="text-ink-muted">₹</span>
                        <input
                          type="number"
                          min={1}
                          max={5000}
                          step="0.5"
                          value={priceDraft}
                          onChange={(e) => setPriceDraft(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") handleSavePrice(f);
                            if (e.key === "Escape") setEditingPriceId(null);
                          }}
                          aria-label={`Price in INR for ${f.name}`}
                          className="w-20 rounded-lg border border-ember/50 bg-surface-inner px-2 py-0.5 text-xs text-ink tabular-nums focus:outline-none"
                          autoFocus
                        />
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => handleSavePrice(f)}
                          className="rounded-md bg-ember px-2 py-0.5 text-[11px] font-semibold text-[#140E05] disabled:opacity-40"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingPriceId(null)}
                          className="rounded-md p-0.5 text-ink-muted hover:text-ink"
                          aria-label="Cancel price edit"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ) : (
                      <p className="flex items-center gap-1.5 text-ink-muted tabular-nums">
                        <span>
                          1 {f.serving_unit} ({f.grams_per_unit} g) · ≈ ₹{f.approx_price_inr}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingPriceId(f.id);
                            setPriceDraft(String(f.approx_price_inr));
                            setPriceNote(null);
                          }}
                          aria-label={`Edit price for ${f.name}`}
                          className="inline-flex items-center gap-0.5 rounded px-1 py-0.5 text-[10px] text-ember hover:bg-ember/10"
                        >
                          <Pencil className="h-2.5 w-2.5" />
                          Edit
                        </button>
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleAdd(f)}
                    className="inline-flex min-h-[34px] shrink-0 items-center gap-1 rounded-full bg-ember px-3 py-1 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-40"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Nutrient Gap Rescue (honesty-gated, diet & budget ranked) */}
      <NutrientGapRescue
        data={gapRescue}
        busy={busy}
        onQuickLog={async (foodId, _name) => {
          const qtyVal = Number(qtyDraft);
          if (!Number.isFinite(qtyVal) || qtyVal <= 0 || qtyVal > 50) {
            setError("Enter a valid quantity between 0.25 and 50.");
            return;
          }
          setBusy(true);
          setError(null);
          try {
            await logMealApi(foodId, qtyVal, slot);
            setQtyDraft("1");
            await load();
            onMealLogged?.();
          } catch (e) {
            setError(e instanceof Error ? e.message : "Could not log rescue food.");
          } finally {
            setBusy(false);
          }
        }}
      />

      {/* Collapsible Secondary Data: All Nutrients, B12/Vit D, 7d Completeness, Energy & Agent */}
      <button
        type="button"
        aria-expanded={showAllDetails}
        onClick={() => setShowAllDetails((v) => !v)}
        className="flex min-h-[42px] w-full items-center justify-between rounded-xl bg-surface px-4 text-xs font-semibold text-ink transition hover:bg-surface-inner"
      >
        <span>{showAllDetails ? "Hide all nutrients, energy & agent" : "View all nutrients, energy & agent"}</span>
        <ChevronDown
          className={`h-4 w-4 text-ink-muted transition-transform ${showAllDetails ? "rotate-180" : ""}`}
        />
      </button>

      {showAllDetails && (
        <div className="space-y-5">
          {/* Daily Energy, BMI & Goal Calorie Targets */}
          <EnergyMetricsCard
            data={energy}
            busy={busy}
            onActivityChange={(nextAct) => {
              setActivity(nextAct);
              const reqId = ++activityReqIdRef.current;
              fetchEnergyMetrics(nextAct)
                .then((res) => {
                  if (mountedRef.current && reqId === activityReqIdRef.current) {
                    setEnergy(res);
                    setSecondaryError(null);
                  }
                })
                .catch(() => {
                  if (mountedRef.current && reqId === activityReqIdRef.current) {
                    setSecondaryError("Could not update energy metrics.");
                  }
                });
            }}
            onSaveMetrics={async (payload) => {
              setBusy(true);
              setError(null);
              try {
                const updated = await updateBodyMetrics(payload);
                if (mountedRef.current) {
                  setEnergy(updated);
                }
              } catch (err) {
                if (mountedRef.current) {
                  setError(err instanceof Error ? err.message : "Could not save body metrics.");
                }
              } finally {
                if (mountedRef.current) setBusy(false);
              }
            }}
          />

          {/* 5-column nutrient honesty grid (live data!) */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {featured.map(({ code, icon: Icon }) => {
              const entry = day?.nutrients[code];
              const pat = assess?.patterns[code];
              const cov = entry?.coverage_pct ?? 0;
              const isWarn = cov < 80 || pat?.status === "insufficient_data" || pat?.status === "insufficient_logging";
              const displayVal =
                entry?.lower_bound !== null && entry?.lower_bound !== undefined
                  ? `≥ ${entry.lower_bound} ${entry.unit}`
                  : "Unknown";
              return (
                <div
                  key={code}
                  className={`flex min-w-0 flex-col justify-between overflow-hidden rounded-2xl p-4 ${
                    isWarn ? "ripple-card-ember" : "ripple-card-sage"
                  }`}
                >
                  <div>
                    <Icon className={`mb-2 h-5 w-5 ${isWarn ? "text-ember" : "text-sage"}`} />
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-ink">
                          {entry?.label || NUTRIENT_LABELS[code] || code}
                        </p>
                        <p className="mt-0.5 truncate text-lg font-bold text-ink tabular-nums">{displayVal}</p>
                        <p className="mt-0.5 text-[10px] text-ink-muted tabular-nums">
                          Data coverage: {Math.round(cov)}%
                        </p>
                      </div>
                      <RadialRing pct={cov} color={isWarn ? "#E89A3C" : "#6E736D"} />
                    </div>
                  </div>
                  <div
                    className={`mt-4 inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium ${
                      isWarn
                        ? "border-ember/35 bg-[#1E170C] text-ember"
                        : "border-sage/30 bg-sage-soft text-sage"
                    }`}
                  >
                    <Info className="h-3.5 w-3.5 shrink-0" />
                    <span>
                      {pat?.status === "insufficient_data"
                        ? "7d: Insufficient data"
                        : pat?.status === "insufficient_logging"
                        ? "7d: Insufficient logging"
                        : `7d: ${pat?.status ? pat.status.replace("_", " ") : "tracking"}`}
                    </span>
                  </div>
                </div>
              );
            })}

            {(assess?.non_assessable && assess.non_assessable.length > 0
              ? assess.non_assessable
              : [
                  {
                    code: "vit_b12_mcg",
                    label: "Vitamin B12",
                    reason: "Not assessable from food logs",
                  },
                  {
                    code: "vit_d_mcg",
                    label: "Vitamin D",
                    reason: "Not assessable from food logs",
                  },
                ]
            ).map((item) => {
              const isVitD = item.code.toLowerCase().includes("vit_d") || item.label.toLowerCase().includes("vitamin d");
              const badge = item.label.replace(/^Vitamin\s+/i, "").trim().slice(0, 4).toUpperCase() || item.code.slice(0, 4).toUpperCase();
              return (
                <div key={item.code} className="ripple-card-muted flex flex-col justify-between rounded-2xl p-4">
                  <div>
                    {isVitD ? (
                      <Sun className="mb-2 h-5 w-5 text-ink" />
                    ) : (
                      <span className="mb-2 inline-flex h-6 items-center rounded border border-white/25 px-1.5 text-[10px] font-bold text-ink">
                        {badge}
                      </span>
                    )}
                    <p className="text-sm font-semibold text-ink">{item.label}</p>
                  </div>
                  <div className="mt-4 flex items-start gap-2 rounded-xl border border-white/10 bg-rail p-2.5 text-xs leading-snug text-ink-muted">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{item.reason || "Not assessable from food logs"}</span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* All remaining macros & micronutrients (live from /api/nutrition/day) */}
          {(() => {
            const macroCodes = ["carbs_g", "fat_g", "fibre_g"];
            const microCodes = ["zinc_mg", "magnesium_mg", "potassium_mg", "vit_c_mg", "vit_a_mcg", "folate_mcg"];
            const renderCompactCard = (code: string) => {
              const entry = day?.nutrients[code];
              const pat = assess?.patterns[code];
              const cov = entry?.coverage_pct ?? 0;
              const isWarn = cov < 80 || pat?.status === "insufficient_data" || pat?.status === "insufficient_logging";
              const displayVal =
                entry?.lower_bound !== null && entry?.lower_bound !== undefined
                  ? `≥ ${entry.lower_bound} ${entry.unit}`
                  : "Unknown";
              const badgeText =
                pat?.status === "insufficient_data"
                  ? "Insufficient data"
                  : pat?.status === "insufficient_logging"
                  ? "Insufficient logging"
                  : `${Math.round(cov)}% covered`;
              return (
                <div key={code} className="min-w-0 rounded-lg bg-surface-inner p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate whitespace-nowrap text-xs font-medium text-ink-muted">
                      {entry?.label || NUTRIENT_LABELS[code] || code}
                    </span>
                    <span className="shrink-0 text-[10px] font-medium text-ink-muted tabular-nums">
                      {Math.round(cov)}% data
                    </span>
                  </div>
                  <p className="mt-1 text-base font-bold text-ink tabular-nums">{displayVal}</p>
                  <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-white/10">
                    <div
                      className={`h-full rounded-full ${isWarn ? "bg-ember" : "bg-[#6E736D]"}`}
                      style={{ width: `${Math.max(0, Math.min(100, cov))}%` }}
                    />
                  </div>
                  <p className="mt-1.5 text-[10px] text-ink-muted">{badgeText}</p>
                </div>
              );
            };
            return (
              <div className="ripple-card space-y-4 rounded-2xl p-4 sm:p-5">
                <div>
                  <h2 className="mb-2.5 text-sm font-semibold text-ink">
                    Macros &amp; Fibre
                  </h2>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    {macroCodes.map(renderCompactCard)}
                  </div>
                </div>
                <div>
                  <h2 className="mb-2.5 text-sm font-semibold text-ink">
                    More Micronutrients
                  </h2>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                    {microCodes.map(renderCompactCard)}
                  </div>
                </div>
              </div>
            );
          })()}

          {/* Read-only Sarvam Managed Agent Q&A */}
          <NutritionAgentCard />

          {/* 7-day completeness strip */}
          <div className="ripple-card flex flex-col gap-4 rounded-2xl p-4 sm:flex-row sm:items-center sm:p-5">
            <div className="flex shrink-0 items-center gap-2.5">
              <Calendar className="h-5 w-5 text-ink" />
              <h2 className="text-sm font-semibold text-ink">7-Day Completeness</h2>
            </div>
            <div className="grid flex-1 grid-cols-4 gap-2.5 sm:grid-cols-7">
              {(assess?.day_completeness || []).map((d) => (
                <div
                  key={d.date}
                  className={`flex flex-col items-center gap-2 rounded-xl border py-3 ${
                    d.is_complete ? "border-sage/40 bg-sage-soft" : "border-hairline bg-surface-inner"
                  }`}
                >
                  <span className="text-xs font-medium text-ink">{d.label}</span>
                  {d.is_complete ? (
                    <span className="flex h-6 w-6 items-center justify-center rounded-full bg-sage text-[#140E05]">
                      <Check className="h-3.5 w-3.5 stroke-[3]" />
                    </span>
                  ) : (
                    <span className="h-6 w-6 rounded-full border-2 border-white/25" />
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Bottom disclaimer */}
          <div className="ripple-card flex items-center gap-3 rounded-2xl px-4 py-3 text-xs text-ink-muted">
            <Info className="h-4 w-4 shrink-0 text-ink-muted" />
            <span>
              {assess?.disclaimer || "Describes recorded food logs, not blood levels or a medical diagnosis."} Prices are approximate and user-editable.
            </span>
          </div>
        </div>
      )}
    </div>
  );
};
