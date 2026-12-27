import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Check, Clock, Info, Plus, RefreshCw, Snowflake, Sparkles, X } from "lucide-react";
import { generatePantryRecipe, logMealsBatch, simulatePlan, updateProfile } from "../services/api";
import { t } from "../i18n/uiStrings";
import type {
  DinnerItem,
  DinnerPlan,
  KitchenMode,
  PantryOccasion,
  PantryRecipeResponse,
  PlanBundle,
  PlanData,
  PrepStep,
} from "../types/api";

interface PlateDisplayItem {
  food_id: string;
  name: string;
  approx_price_inr: number | null;
  protein_g: number | null;
}

interface Props {
  open: boolean;
  inline?: boolean;
  currentPlan: PlanData;
  preferredLanguage?: string;
  uiLang?: string;
  initialKitchenMode?: KitchenMode;
  initialNoFridge?: boolean;
  onSaved: (bundle: PlanBundle, saved: { kitchen_mode: KitchenMode; no_fridge: boolean }) => void;
  onMealLogged?: () => void;
  onClose: () => void;
}

const MODE_OPTIONS: {
  value: KitchenMode;
  label: string;
  subtitle: string;
  socketLabel: string;
}[] = [
  { value: "none", label: "No cooking", subtitle: "Shop & water", socketLabel: "0 W" },
  { value: "kettle", label: "Kettle only", subtitle: "Boil only", socketLabel: "1 socket" },
  { value: "full", label: "Full kitchen", subtitle: "Stove / mess", socketLabel: "Burner" },
];

const BUDGET_CHIPS = [
  { value: 70, label: "₹70 dinner" },
  { value: 120, label: "₹120 dinner" },
] as const;

const PANTRY_QUICK_ITEMS = [
  "Milk",
  "Banana",
  "Roasted peanuts",
  "Oats",
  "Boiled egg",
  "Sprouted moong",
  "Roasted chana",
] as const;

const OCCASION_OPTIONS: { value: PantryOccasion; label: string; slot: string }[] = [
  { value: "post_workout", label: "Post-workout", slot: "snack" },
  { value: "snack", label: "Snack", slot: "snack" },
  { value: "breakfast", label: "Breakfast", slot: "breakfast" },
  { value: "dinner", label: "Dinner", slot: "dinner" },
];

function buildLocalPlatePrep(items: DinnerItem[], kitchenMode: KitchenMode): PrepStep[] {
  if (items.length === 0) return [];
  const names = items.map((it) => it.name).join(", ");
  if (kitchenMode === "none") {
    return [
      {
        step: 1,
        title: "Lay out ready items",
        detail: `Set out ${names} on a clean plate with drinking water — no heat needed.`,
        minutes: 1,
      },
      {
        step: 2,
        title: "Season & eat fresh",
        detail: "Add a pinch of salt, pepper, or lemon if handy and finish right away.",
        minutes: 2,
      },
    ];
  }
  if (kitchenMode === "kettle") {
    return [
      {
        step: 1,
        title: "Boil water in kettle",
        detail: `Heat ~250 ml water for soaking or warm mixing alongside ${names}.`,
        minutes: 3,
      },
      {
        step: 2,
        title: "Plate together & season",
        detail: "Combine items in a clean bowl, unplug the kettle, and rinse right after pouring.",
        minutes: 2,
      },
    ];
  }
  return [
    {
      step: 1,
      title: "Plate your main & side",
      detail: `Portion ${names} while warm from the mess or kitchen counter.`,
      minutes: 2,
    },
    {
      step: 2,
      title: "Pair with clean water",
      detail: "Eat slowly and add a pinch of pepper or lemon if you want extra kick.",
      minutes: 1,
    },
  ];
}

function collectSwapPool(plan: PlanData): DinnerItem[] {
  const poolMap = new Map<string, DinnerItem>();
  const mealSlots = [
    ...(plan.meals?.breakfast?.items ?? []),
    ...(plan.meals?.lunch?.items ?? []),
    ...(plan.meals?.dinner?.items ?? []),
    ...(plan.dinner.items ?? []),
  ];
  for (const it of mealSlots) {
    if (it?.food_id && !poolMap.has(it.food_id)) {
      poolMap.set(it.food_id, it);
    }
  }
  return Array.from(poolMap.values());
}

export const HostelKitchenModal: React.FC<Props> = ({
  open,
  inline = false,
  currentPlan,
  preferredLanguage = "en-IN",
  uiLang = "en-IN",
  initialKitchenMode = "full",
  initialNoFridge = false,
  onSaved,
  onMealLogged,
  onClose,
}) => {
  const [activeTool, setActiveTool] = useState<"plate" | "pantry">("plate");
  const [kitchenMode, setKitchenMode] = useState<KitchenMode>(initialKitchenMode);
  const [noFridge, setNoFridge] = useState<boolean>(initialNoFridge);
  const [budgetInr, setBudgetInr] = useState<number>(70);
  const [previewDinner, setPreviewDinner] = useState<DinnerPlan>(currentPlan.dinner);
  const [swapPool, setSwapPool] = useState<DinnerItem[]>([]);
  const [swapHistory, setSwapHistory] = useState<Record<number, string[]>>({});
  const [swappingSlot, setSwappingSlot] = useState<number | null>(null);
  const [swapNote, setSwapNote] = useState<string | null>(null);
  const [hasBuiltPreview, setHasBuiltPreview] = useState(false);
  const [building, setBuilding] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loggingPlate, setLoggingPlate] = useState(false);
  const [plateStatusMsg, setPlateStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // "Use what I have" state
  const [pantryItems, setPantryItems] = useState<string[]>([]);
  const [pantryInput, setPantryInput] = useState("");
  const [pantryOccasion, setPantryOccasion] = useState<PantryOccasion>("post_workout");
  const [pantryResult, setPantryResult] = useState<PantryRecipeResponse | null>(null);
  const [pantryLoading, setPantryLoading] = useState(false);
  const [pantryLogging, setPantryLogging] = useState(false);
  const [pantryLoggedMsg, setPantryLoggedMsg] = useState<string | null>(null);
  const [pantryError, setPantryError] = useState<string | null>(null);
  const mountedRef = useRef(true);
  const buildReqIdRef = useRef(0);
  const pantryReqIdRef = useRef(0);
  const swapTimerRef = useRef<number | null>(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (swapTimerRef.current !== null) {
        window.clearTimeout(swapTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    setKitchenMode(initialKitchenMode);
    setNoFridge(initialNoFridge);
    setBudgetInr(Math.round(currentPlan.dinner.budget_inr) >= 100 ? 120 : 70);
    setPreviewDinner(currentPlan.dinner);
    setSwapPool(collectSwapPool(currentPlan));
    setSwapHistory({});
    setSwapNote(null);
    setHasBuiltPreview(false);
    setPlateStatusMsg(null);
    setError(null);
  }, [open, initialKitchenMode, initialNoFridge, currentPlan]);

  useEffect(() => {
    if (!open || inline) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, inline, onClose]);

  if (!open) return null;

  const activeCap = Math.round(currentPlan.dinner.budget_inr);
  const previewCap = Math.round(previewDinner.budget_inr);
  const setupChanged = kitchenMode !== initialKitchenMode || noFridge !== initialNoFridge;
  const needsPreviewRefresh =
    setupChanged ||
    (hasBuiltPreview ? budgetInr !== previewCap : budgetInr !== activeCap);

  const handleBuildPlate = async (next?: {
    kitchenMode?: KitchenMode;
    noFridge?: boolean;
    budgetInr?: number;
  }) => {
    const reqId = ++buildReqIdRef.current;
    const km = next?.kitchenMode ?? kitchenMode;
    const nf = next?.noFridge ?? noFridge;
    const bi = next?.budgetInr ?? budgetInr;
    setBuilding(true);
    setError(null);
    setPlateStatusMsg(null);
    try {
      const res = await simulatePlan({
        kitchen_mode: km,
        no_fridge: nf,
        budget_inr: bi,
      });
      if (!mountedRef.current || reqId !== buildReqIdRef.current) return;
      setPreviewDinner(res.plan.dinner);
      setSwapPool(collectSwapPool(res.plan));
      setSwapHistory({});
      setSwapNote(null);
      setHasBuiltPreview(true);
    } catch (e) {
      if (!mountedRef.current || reqId !== buildReqIdRef.current) return;
      setError(e instanceof Error ? e.message : "Could not preview hostel plate right now.");
    } finally {
      if (mountedRef.current && reqId === buildReqIdRef.current) {
        setBuilding(false);
      }
    }
  };

  const handleModeSelect = (nextMode: KitchenMode) => {
    setKitchenMode(nextMode);
    setPlateStatusMsg(null);
    if (activeTool === "plate") {
      void handleBuildPlate({ kitchenMode: nextMode });
    } else {
      setPantryResult(null);
      setPantryLoggedMsg(null);
    }
  };

  const handleSaveDefault = async () => {
    setSaving(true);
    setError(null);
    setPlateStatusMsg(null);
    try {
      const res = await updateProfile({
        kitchen_mode: kitchenMode,
        no_fridge: noFridge,
      });
      onSaved(res.plan_bundle, { kitchen_mode: kitchenMode, no_fridge: noFridge });
      setHasBuiltPreview(false);
      setPlateStatusMsg("Saved. Tonight's plan is updated for your room setup.");
      if (!inline) onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save hostel kitchen defaults.");
    } finally {
      setSaving(false);
    }
  };

  const handleLogPlate = async () => {
    const plateItems = previewDinner.items ?? [];
    if (plateItems.length === 0) return;
    setLoggingPlate(true);
    setError(null);
    setPlateStatusMsg(null);
    try {
      await logMealsBatch(
        "dinner",
        plateItems.map((it) => ({ food_id: it.food_id, qty: it.qty || 1 }))
      );
      setPlateStatusMsg(
        `Logged ${plateItems.length} item${plateItems.length > 1 ? "s" : ""} to tonight's dinner.`
      );
      onMealLogged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not log tonight's plate.");
    } finally {
      setLoggingPlate(false);
    }
  };

  const handleSwapCompartment = (slotIdx: number) => {
    const currentItems = previewDinner.items ?? [];
    const currentItem = currentItems[slotIdx];
    if (!currentItem) return;

    const currentIds = new Set(currentItems.map((it) => it.food_id));
    const otherCost = currentItems.reduce((sum, it, idx) => {
      if (idx === slotIdx) return sum;
      return sum + (Number.isFinite(it.approx_price_inr) ? it.approx_price_inr : 0);
    }, 0);
    const activeCapVal = hasBuiltPreview
      ? Math.round(previewDinner.budget_inr)
      : Math.round(currentPlan.dinner.budget_inr);
    const slotCap = Math.max(0, activeCapVal - otherCost);

    const eligible = swapPool
      .filter((cand) => {
        if (!cand?.food_id || currentIds.has(cand.food_id)) return false;
        const p = cand.approx_price_inr;
        if (!Number.isFinite(p) || p < 0 || p > slotCap) return false;
        return true;
      })
      .sort((a, b) => {
        const scoreA = (a.protein_g ?? 0) / Math.max(a.approx_price_inr || 1, 1);
        const scoreB = (b.protein_g ?? 0) / Math.max(b.approx_price_inr || 1, 1);
        if (scoreB !== scoreA) return scoreB - scoreA;
        return a.food_id.localeCompare(b.food_id);
      });

    if (eligible.length === 0) {
      setSwapNote("No cheaper swap fits this setup.");
      return;
    }

    const tried = swapHistory[slotIdx] ?? [];
    let next = eligible.find((c) => !tried.includes(c.food_id));
    let nextTried = [...tried, currentItem.food_id];
    if (!next) {
      next = eligible[0];
      nextTried = [currentItem.food_id];
    }

    const updatedItems = currentItems.map((it, idx) => (idx === slotIdx ? next! : it));
    const updatedCost =
      Math.round(
        updatedItems.reduce(
          (sum, it) => sum + (Number.isFinite(it.approx_price_inr) ? it.approx_price_inr : 0),
          0
        ) * 10
      ) / 10;

    setSwappingSlot(slotIdx);
    setSwapHistory((prev) => ({ ...prev, [slotIdx]: nextTried }));
    setPreviewDinner((prev) => ({
      ...prev,
      items: updatedItems,
      approx_price_inr: updatedCost,
      budget_shortfall: updatedItems.length === 0 || updatedCost > activeCapVal,
      prep_steps: buildLocalPlatePrep(updatedItems, kitchenMode),
    }));
    setHasBuiltPreview(true);
    setSwapNote(`Swapped ${currentItem.name} → ${next.name}`);
    setPlateStatusMsg(null);
    if (swapTimerRef.current !== null) {
      window.clearTimeout(swapTimerRef.current);
    }
    swapTimerRef.current = window.setTimeout(() => {
      if (mountedRef.current) {
        setSwappingSlot((curr) => (curr === slotIdx ? null : curr));
      }
    }, 220);
  };

  const addPantryItem = (raw: string) => {
    const cleaned = raw.trim();
    if (!cleaned) return;
    if (pantryItems.length >= 6) {
      setPantryError("Add up to 6 items at a time.");
      return;
    }
    if (pantryItems.some((x) => x.toLowerCase() === cleaned.toLowerCase())) {
      setPantryInput("");
      return;
    }
    setPantryError(null);
    setPantryLoggedMsg(null);
    setPantryResult(null);
    setPantryItems((prev) => [...prev, cleaned.slice(0, 60)]);
    setPantryInput("");
  };

  const removePantryItem = (target: string) => {
    setPantryItems((prev) => prev.filter((x) => x !== target));
    setPantryResult(null);
    setPantryLoggedMsg(null);
  };

  const handleMakePantryRecipe = async () => {
    const pending = pantryInput.trim();
    const list =
      pending &&
      pantryItems.length < 6 &&
      !pantryItems.some((x) => x.toLowerCase() === pending.toLowerCase())
        ? [...pantryItems, pending.slice(0, 60)]
        : pantryItems;
    if (pending) {
      setPantryItems(list);
      setPantryInput("");
    }
    if (list.length === 0) {
      setPantryError("Add at least 1 ingredient from your shelf first.");
      return;
    }
    const reqId = ++pantryReqIdRef.current;
    setPantryLoading(true);
    setPantryError(null);
    setPantryLoggedMsg(null);
    try {
      const res = await generatePantryRecipe({
        items: list,
        kitchen_mode: kitchenMode,
        occasion: pantryOccasion,
      });
      if (!mountedRef.current || reqId !== pantryReqIdRef.current) return;
      setPantryResult(res);
    } catch (e) {
      if (!mountedRef.current || reqId !== pantryReqIdRef.current) return;
      setPantryError(e instanceof Error ? e.message : "Could not build recipe right now.");
    } finally {
      if (mountedRef.current && reqId === pantryReqIdRef.current) {
        setPantryLoading(false);
      }
    }
  };

  const handleLogPantryMeal = async () => {
    if (!pantryResult || pantryResult.resolved_items.length === 0) return;
    setPantryLogging(true);
    setPantryError(null);
    try {
      const slot =
        OCCASION_OPTIONS.find((o) => o.value === pantryResult.occasion)?.slot ?? "snack";
      await logMealsBatch(
        slot,
        pantryResult.resolved_items.map((it) => ({ food_id: it.food_id, qty: it.qty || 1 }))
      );
      setPantryLoggedMsg(
        `Logged ${pantryResult.resolved_items.length} item${pantryResult.resolved_items.length > 1 ? "s" : ""} to today's ${slot}.`
      );
      onMealLogged?.();
    } catch (e) {
      setPantryError(e instanceof Error ? e.message : "Could not log this meal.");
    } finally {
      setPantryLogging(false);
    }
  };

  // --- Shared plate & slip computations (both modes keep the same steel plate) ---
  const isPantry = activeTool === "pantry";
  const plateItems: DinnerItem[] = previewDinner.items ?? [];
  const rawPrepSteps: PrepStep[] = previewDinner.prep_steps ?? [];
  const platePrepSteps: PrepStep[] =
    rawPrepSteps.length > 0 ? rawPrepSteps : buildLocalPlatePrep(plateItems, kitchenMode);

  const plateKnownProtein = plateItems.reduce<{ sum: number; any: boolean }>(
    (acc, it) => {
      if (it.protein_g !== null && it.protein_g !== undefined && Number.isFinite(it.protein_g)) {
        return { sum: acc.sum + it.protein_g, any: true };
      }
      return acc;
    },
    { sum: 0, any: false }
  );
  const plateApproxPrice = Math.round(previewDinner.approx_price_inr);

  // Build unified slip data for whichever mode is active
  const slipItems: { name: string; price: number | null; protein: number | null; note?: string }[] =
    isPantry
      ? pantryResult
        ? pantryResult.resolved_items.map((it) => ({
            name: it.name,
            price: it.approx_price_inr,
            protein: it.protein_g,
          }))
        : pantryItems.map((raw) => ({ name: raw, price: null, protein: null, note: "Pending check" }))
      : plateItems.map((it) => ({
          name: it.name,
          price: Number.isFinite(it.approx_price_inr) ? it.approx_price_inr : null,
          protein:
            it.protein_g !== null && it.protein_g !== undefined && Number.isFinite(it.protein_g)
              ? it.protein_g
              : null,
        }));

  const activeTotalPrice: number | null = isPantry
    ? pantryResult
      ? pantryResult.totals.approx_price_inr !== null
        ? Math.round(pantryResult.totals.approx_price_inr)
        : null
      : null
    : plateApproxPrice > 0
    ? plateApproxPrice
    : null;

  const activeTotalProtein: number | null = isPantry
    ? pantryResult
      ? pantryResult.totals.protein_g
      : null
    : plateKnownProtein.any
    ? Math.round(plateKnownProtein.sum * 10) / 10
    : null;

  const pricePerGramProtein =
    activeTotalPrice !== null &&
    activeTotalPrice > 0 &&
    activeTotalProtein !== null &&
    activeTotalProtein > 0
      ? `₹${(activeTotalPrice / activeTotalProtein).toFixed(2)} / g`
      : "—";

  const activePrepSteps: PrepStep[] = isPantry
    ? pantryResult?.prep_steps ?? []
    : platePrepSteps;
  const totalPrepMinutes = activePrepSteps.reduce((sum, s) => sum + s.minutes, 0);

  const activeModeLabel =
    MODE_OPTIONS.find((m) => m.value === kitchenMode)?.label ?? "Full kitchen";
  const modeMoodCaption =
    kitchenMode === "none"
      ? "Zero plug points needed."
      : kitchenMode === "kettle"
      ? "1 plug point · kettle boil only."
      : "Stove or mess access.";

  const targetCap = hasBuiltPreview ? previewCap : activeCap;
  const remainingInr = Math.max(0, targetCap - plateApproxPrice);
  const capSummaryLine = hasBuiltPreview
    ? activeCap !== previewCap
      ? `Approx ₹${plateApproxPrice} · Preview cap ₹${previewCap} (active ₹${activeCap})`
      : `Approx ₹${plateApproxPrice} · Cap ₹${previewCap}`
    : budgetInr !== activeCap
    ? `Approx ₹${plateApproxPrice} · Active cap ₹${activeCap} · Selected ₹${budgetInr}`
    : `Approx ₹${plateApproxPrice} · Cap ₹${activeCap}`;

  const primaryActionIsSave = setupChanged;

  // Compartment content for continuous plate (works for both Hostel plate & Use what I have)
  const pantryDisplaySlots: { label: string; item: PlateDisplayItem | null; pendingName?: string }[] = [0, 1, 2].map(
    (idx) => {
      if (pantryResult) {
        const res = pantryResult.resolved_items[idx];
        return {
          label: idx === 0 ? "Shelf 1" : idx === 1 ? "Shelf 2" : "Shelf 3",
          item: res
            ? {
                food_id: res.food_id,
                name: res.name,
                approx_price_inr: res.approx_price_inr,
                protein_g: res.protein_g,
              }
            : null,
        };
      }
      const rawName = pantryItems[idx];
      return {
        label: idx === 0 ? "Shelf 1" : idx === 1 ? "Shelf 2" : "Shelf 3",
        item: null,
        pendingName: rawName,
      };
    }
  );

  const extraCount = isPantry
    ? Math.max(0, (pantryResult ? pantryResult.resolved_items.length : pantryItems.length) - 3)
    : Math.max(0, plateItems.length - 3);

  const cardContent = (
    <div
      role={inline ? undefined : "dialog"}
      aria-modal={inline ? undefined : "true"}
      aria-labelledby="hostel-kitchen-title"
      aria-describedby="hostel-kitchen-subtitle"
      onClick={inline ? undefined : (e) => e.stopPropagation()}
      className={`flex w-full flex-col overflow-hidden text-ink ${
        inline
          ? "bg-transparent"
          : "max-h-[92vh] max-w-5xl rounded-t-2xl bg-rail shadow-2xl sm:rounded-xl"
      }`}
    >
      {/* Top header */}
      <div className="flex flex-wrap items-end justify-between gap-4 pb-6 pt-1">
        <div className="min-w-0 max-w-xl">
          <h2
            id="hostel-kitchen-title"
            className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl"
          >
            {t(uiLang, "kitchen.headline")}
          </h2>
          <p id="hostel-kitchen-subtitle" className="mt-1.5 text-sm text-ink-muted">
            {t(uiLang, "kitchen.subtitle")}
          </p>
        </div>

        <div className="flex w-full items-center justify-between gap-3 sm:w-auto">
          <div
            role="tablist"
            aria-label="Hostel kitchen mode"
            className="grid w-full grid-cols-2 gap-1 rounded-xl bg-surface p-1 sm:w-auto sm:min-w-[280px]"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTool === "plate"}
              onClick={() => setActiveTool("plate")}
              className={`min-h-[38px] rounded-lg px-3.5 text-xs font-semibold transition ${
                activeTool === "plate"
                  ? "bg-surface-elevated text-ember"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              {t(uiLang, "heading.hostelPlate")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTool === "pantry"}
              onClick={() => setActiveTool("pantry")}
              className={`min-h-[38px] rounded-lg px-3.5 text-xs font-semibold transition ${
                activeTool === "pantry"
                  ? "bg-surface-elevated text-ember"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              {t(uiLang, "heading.useWhatIHave")}
            </button>
          </div>

          {!inline && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close hostel kitchen modal"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface text-ink-muted transition hover:bg-surface-elevated hover:text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Main 2-column hostel study table */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden">
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-[360px_1fr] lg:items-start">
          {/* LEFT COLUMN: Wall socket strip + mode-specific controls */}
          <div className="flex flex-col gap-6 rounded-xl bg-surface p-5 sm:p-6">
            {/* 1. Physical Wall Socket & Burner Strip */}
            <div>
              <p className="mb-2.5 text-xs font-medium text-ink-muted">{t(uiLang, "heading.cookingSetup")}</p>
              <div
                role="radiogroup"
                aria-label="Cooking setup"
                className="grid grid-cols-3 gap-1.5 rounded-xl bg-rail p-1.5"
              >
                {MODE_OPTIONS.map((opt) => {
                  const active = kitchenMode === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => handleModeSelect(opt.value)}
                      className={`flex min-h-[82px] flex-col items-start justify-between rounded-lg px-2.5 py-2.5 text-left transition-all duration-150 ${
                        active
                          ? "bg-surface-elevated text-ink"
                          : "bg-transparent text-ink-muted hover:bg-surface hover:text-ink"
                      }`}
                    >
                      <div className="flex w-full items-center justify-between gap-1">
                        <SocketIcon mode={opt.value} active={active} />
                        <span
                          className={`text-[10px] font-medium tabular-nums ${
                            active ? "text-ember" : "text-ink-muted/70"
                          }`}
                        >
                          {opt.socketLabel}
                        </span>
                      </div>
                      <div className="mt-2">
                        <span className="block text-[11px] font-bold leading-tight">
                          {opt.label}
                        </span>
                        <span className="mt-0.5 block text-[10px] leading-tight text-ink-muted">
                          {opt.subtitle}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {isPantry ? (
              <>
                {/* Pantry shelf controls */}
                <div>
                  <div className="mb-2.5 flex items-center justify-between">
                    <p className="text-xs font-medium text-ink-muted tabular-nums">
                      On your shelf ({pantryItems.length}/6)
                    </p>
                    {pantryItems.length > 0 && (
                      <button
                        type="button"
                        onClick={() => {
                          setPantryItems([]);
                          setPantryResult(null);
                          setPantryLoggedMsg(null);
                        }}
                        className="text-xs font-medium text-ink-muted underline-offset-2 hover:text-ink hover:underline"
                      >
                        Clear
                      </button>
                    )}
                  </div>

                  <div className="flex gap-2">
                    <input
                      type="text"
                      aria-label="Add shelf ingredient"
                      value={pantryInput}
                      maxLength={60}
                      onChange={(e) => setPantryInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          addPantryItem(pantryInput);
                        }
                      }}
                      placeholder="Type milk, banana, peanuts…"
                      className="min-h-[42px] flex-1 rounded-xl bg-rail px-3 text-xs text-ink placeholder:text-ink-muted/60 focus:outline-none focus:ring-1 focus:ring-[#E89A3C]/60"
                    />
                    <button
                      type="button"
                      onClick={() => addPantryItem(pantryInput)}
                      aria-label="Add ingredient"
                      className="flex h-[42px] w-[42px] shrink-0 items-center justify-center rounded-xl bg-surface-elevated text-ink transition hover:bg-[#2B2B27]"
                    >
                      <Plus className="h-4 w-4" />
                    </button>
                  </div>

                  {pantryItems.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {pantryItems.map((item) => (
                        <span
                          key={item}
                          className="inline-flex items-center gap-1 rounded-full bg-[#241C12] px-2.5 py-1 text-[11px] font-medium text-ink"
                        >
                          {item}
                          <button
                            type="button"
                            onClick={() => removePantryItem(item)}
                            aria-label={`Remove ${item}`}
                            className="ml-0.5 text-ink-muted hover:text-ember"
                          >
                            <X className="h-3 w-3" />
                          </button>
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {PANTRY_QUICK_ITEMS.map((sug) => {
                      const added = pantryItems.some(
                        (x) => x.toLowerCase() === sug.toLowerCase()
                      );
                      return (
                        <button
                          key={sug}
                          type="button"
                          disabled={added || pantryItems.length >= 6}
                          onClick={() => addPantryItem(sug)}
                          className={`rounded-full px-2.5 py-1 text-[11px] transition ${
                            added
                              ? "bg-sage-soft text-sage"
                              : "bg-surface-elevated text-ink-muted hover:bg-[#2B2B27] hover:text-ink disabled:opacity-40"
                          }`}
                        >
                          {added ? `✓ ${sug}` : `+ ${sug}`}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <p className="mb-2.5 text-xs font-medium text-ink-muted">{t(uiLang, "label.occasion")}</p>
                  <div className="grid grid-cols-2 gap-1.5">
                    {OCCASION_OPTIONS.map((occ) => {
                      const active = pantryOccasion === occ.value;
                      return (
                        <button
                          key={occ.value}
                          type="button"
                          aria-pressed={active}
                          onClick={() => {
                            setPantryOccasion(occ.value);
                            setPantryResult(null);
                            setPantryLoggedMsg(null);
                          }}
                          className={`min-h-[40px] rounded-xl px-3 text-xs font-semibold transition ${
                            active
                              ? "bg-surface-elevated text-ember"
                              : "bg-rail text-ink-muted hover:bg-surface-elevated hover:text-ink"
                          }`}
                        >
                          {occ.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="space-y-2.5">
                  <button
                    type="button"
                    disabled={pantryLoading || (pantryItems.length === 0 && !pantryInput.trim())}
                    onClick={() => void handleMakePantryRecipe()}
                    className="flex min-h-[46px] w-full items-center justify-center gap-2 rounded-xl bg-ember px-4 text-sm font-bold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-50"
                  >
                    <Sparkles className="h-4 w-4" />
                    {pantryLoading ? "Checking shelf…" : t(uiLang, "cta.makeRecipe")}
                  </button>
                  <p className="text-[11px] leading-relaxed text-ink-muted">
                    Totals come strictly from the 83-food database in plain Python. Nothing is logged until you tap{" "}
                    <span className="font-medium text-ink">Log this meal</span>.
                  </p>
                </div>

                {pantryResult && pantryResult.resolved_items.length > 0 && (
                  <button
                    type="button"
                    disabled={pantryLogging}
                    onClick={() => void handleLogPantryMeal()}
                    className="flex min-h-[42px] w-full items-center justify-center gap-1.5 rounded-xl bg-surface-elevated px-4 text-xs font-bold text-ink transition hover:bg-[#2B2B27] disabled:opacity-50"
                  >
                    <Check className="h-3.5 w-3.5 text-sage" />
                    {pantryLogging ? "Logging…" : t(uiLang, "cta.logMeal")}
                  </button>
                )}

                {pantryLoggedMsg && (
                  <p className="rounded-xl bg-sage-soft px-3.5 py-2.5 text-xs text-sage">
                    {pantryLoggedMsg}
                  </p>
                )}

                {pantryError && (
                  <div
                    role="alert"
                    className="rounded-xl bg-danger/10 px-3 py-2.5 text-xs text-danger"
                  >
                    {pantryError}
                  </div>
                )}
              </>
            ) : (
              <>
                {/* No fridge switch */}
                <button
                  type="button"
                  role="switch"
                  aria-checked={noFridge}
                  onClick={() => {
                    const nextVal = !noFridge;
                    setNoFridge(nextVal);
                    setPlateStatusMsg(null);
                    void handleBuildPlate({ noFridge: nextVal });
                  }}
                  className={`flex w-full items-center justify-between gap-3 rounded-xl p-4 text-left transition-all duration-150 ${
                    noFridge ? "bg-[#241C12]" : "bg-surface-elevated/75 hover:bg-surface-elevated"
                  }`}
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <span
                      className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition ${
                        noFridge ? "bg-ember/20 text-ember" : "bg-surface text-ink-muted"
                      }`}
                    >
                      <Snowflake className="h-4 w-4" />
                    </span>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-ink">{t(uiLang, "label.noFridge")}</p>
                      <p className="mt-0.5 text-[11px] leading-snug text-ink-muted">
                        Room-temp safe only — switches off curd, fresh milk, cooked meats.
                      </p>
                    </div>
                  </div>
                  <span
                    aria-hidden="true"
                    className={`relative h-6 w-11 shrink-0 rounded-full transition-colors duration-150 ${
                      noFridge ? "bg-ember" : "bg-rail"
                    }`}
                  >
                    <span
                      className={`absolute top-[3px] rounded-full transition-transform duration-150 ${
                        noFridge
                          ? "translate-x-[22px] bg-[#140E05]"
                          : "translate-x-[3px] bg-[#F2F0EC]/65"
                      }`}
                      style={{ width: "18px", height: "18px" }}
                    />
                  </span>
                </button>

                {/* Budget toggle */}
                <div>
                  <p className="mb-2.5 text-xs font-medium text-ink-muted">{t(uiLang, "label.budget")}</p>
                  <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-rail p-1">
                    {BUDGET_CHIPS.map((chip) => {
                      const active = budgetInr === chip.value;
                      return (
                        <button
                          key={chip.value}
                          type="button"
                          aria-pressed={active}
                          onClick={() => {
                            setBudgetInr(chip.value);
                            setPlateStatusMsg(null);
                            void handleBuildPlate({ budgetInr: chip.value });
                          }}
                          className={`min-h-[40px] rounded-lg px-3 text-xs font-semibold tabular-nums transition ${
                            active
                              ? "bg-surface-elevated text-ember"
                              : "text-ink-muted hover:text-ink"
                          }`}
                        >
                          {chip.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Primary CTA */}
                <div className="space-y-2.5">
                  {primaryActionIsSave ? (
                    <button
                      type="button"
                      disabled={saving || building}
                      onClick={() => void handleSaveDefault()}
                      className="flex min-h-[46px] w-full items-center justify-center gap-2 rounded-xl bg-ember px-4 text-sm font-bold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-60"
                    >
                      <Check className="h-4 w-4" />
                      {saving ? "Saving…" : t(uiLang, "cta.saveDefault")}
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={loggingPlate || building || plateItems.length === 0}
                      onClick={() => void handleLogPlate()}
                      className="flex min-h-[46px] w-full items-center justify-center gap-2 rounded-xl bg-ember px-4 text-sm font-bold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-60"
                    >
                      <Check className="h-4 w-4" />
                      {loggingPlate ? "Logging…" : t(uiLang, "cta.logPlate")}
                    </button>
                  )}

                  <p className="text-[11px] leading-relaxed text-ink-muted">
                    {primaryActionIsSave
                      ? "Preview updates automatically with zero database writes until you save."
                      : "Matches your saved room setup. Nothing is logged until you tap above."}
                  </p>

                  {needsPreviewRefresh && (
                    <button
                      type="button"
                      disabled={building}
                      onClick={() => void handleBuildPlate()}
                      className="inline-flex items-center gap-1.5 text-[11px] font-medium text-ember transition hover:text-[#F0A94E] disabled:opacity-50"
                    >
                      <RefreshCw className={`h-3 w-3 ${building ? "animate-spin" : ""}`} />
                      {building ? "Updating preview…" : "Refresh preview"}
                    </button>
                  )}
                </div>

                {plateStatusMsg && (
                  <p className="rounded-xl bg-sage-soft px-3.5 py-2.5 text-xs text-sage">
                    {plateStatusMsg}
                  </p>
                )}

                {error && (
                  <div role="alert" className="rounded-xl bg-danger/10 px-3 py-2.5 text-xs text-danger">
                    {error}
                  </div>
                )}
              </>
            )}
          </div>

          {/* RIGHT COLUMN: Continuous Steel Plate + Warm-Chalk Mess Slip */}
          <div className="flex flex-col gap-6">
            {/* Plate header */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-sm font-semibold text-ink">
                  {isPantry
                    ? pantryResult
                      ? pantryResult.title
                      : "Your shelf plate"
                    : `Tonight's plate · ${activeModeLabel}${noFridge ? " · Room-temp" : ""}`}
                </p>
                <p className="mt-0.5 text-xs text-ink-muted tabular-nums">
                  {isPantry
                    ? pantryResult
                      ? `${pantryResult.resolved_items.length} matched · ${
                          OCCASION_OPTIONS.find((o) => o.value === pantryResult.occasion)?.label ??
                          pantryResult.occasion
                        }`
                      : pantryItems.length > 0
                      ? `${pantryItems.length} item${pantryItems.length > 1 ? "s" : ""} staged on plate — tap Make quick recipe`
                      : "Add staples on the left to fill the plate live"
                    : `${capSummaryLine}${previewDinner.budget_shortfall ? " · Shortfall" : ""}`}
                </p>
              </div>
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                  isPantry
                    ? pantryResult
                      ? "bg-[#241C12] text-ember"
                      : "bg-surface text-ink-muted"
                    : hasBuiltPreview
                    ? "bg-[#241C12] text-ember"
                    : "bg-sage-soft text-sage"
                }`}
              >
                {building || pantryLoading
                  ? "Updating…"
                  : isPantry
                  ? pantryResult
                    ? "Checked"
                    : "Shelf mode"
                  : hasBuiltPreview
                  ? "Preview"
                  : "Active plan"}
              </span>
            </div>

            {/* 2. Continuous Brushed-Steel Tiffin Plate (anchored in both modes) */}
            <div className="relative flex flex-col items-center py-2">
              {kitchenMode === "full" && (
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute left-1/2 top-1/2 h-[340px] w-[340px] -translate-x-1/2 -translate-y-1/2 rounded-full sm:h-[420px] sm:w-[420px]"
                  style={{
                    background:
                      "radial-gradient(circle, rgba(232, 154, 60, 0.15) 0%, rgba(232, 154, 60, 0.05) 45%, rgba(17, 17, 16, 0) 74%)",
                  }}
                />
              )}
              {kitchenMode === "kettle" && (
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute left-1/2 top-1/2 h-[300px] w-[300px] -translate-x-1/2 -translate-y-1/2 rounded-full sm:h-[360px] sm:w-[360px]"
                  style={{
                    background:
                      "radial-gradient(circle, rgba(232, 154, 60, 0.08) 0%, rgba(17, 17, 16, 0) 70%)",
                  }}
                />
              )}

              <div className="relative flex w-full max-w-[320px] items-center justify-center sm:max-w-[360px]">
                {/* Kettle steam wisps */}
                {kitchenMode === "kettle" && (
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 180 56"
                    className="pointer-events-none absolute -top-9 left-1/2 z-10 h-14 w-44 -translate-x-1/2 overflow-visible"
                    fill="none"
                  >
                    <path
                      d="M52 50 C48 36, 58 26, 52 10"
                      stroke="#F2F0EC"
                      strokeOpacity="0.45"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                      className="kettle-steam-wisp"
                    />
                    <path
                      d="M90 52 C96 34, 82 22, 92 6"
                      stroke="#E89A3C"
                      strokeOpacity="0.5"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                      className="kettle-steam-wisp"
                      style={{ animationDelay: "1.4s" }}
                    />
                    <path
                      d="M128 50 C124 36, 134 24, 128 10"
                      stroke="#F2F0EC"
                      strokeOpacity="0.4"
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      className="kettle-steam-wisp"
                      style={{ animationDelay: "2.6s" }}
                    />
                  </svg>
                )}

                {kitchenMode === "kettle" && (
                  <span
                    title="Electric kettle connected"
                    aria-hidden="true"
                    className="absolute right-6 top-6 z-20 h-2.5 w-2.5 rounded-full bg-ember shadow-[0_0_10px_rgba(232,154,60,0.9),0_0_0_3px_rgba(24,24,22,0.95)]"
                  />
                )}

                <div
                  className="relative flex aspect-square w-full items-center justify-center rounded-full p-3 transition-all duration-300 motion-reduce:transition-none sm:p-3.5"
                  style={{
                    background:
                      kitchenMode === "none"
                        ? "linear-gradient(145deg, rgba(205,212,216,0.22) 0%, rgba(112,118,122,0.16) 32%, rgba(36,37,38,0.96) 68%, rgba(18,18,18,0.98) 100%)"
                        : "linear-gradient(145deg, rgba(242,240,236,0.28) 0%, rgba(145,140,130,0.18) 28%, rgba(42,41,38,0.95) 68%, rgba(18,18,16,0.98) 100%)",
                    boxShadow:
                      kitchenMode === "none"
                        ? "0 22px 48px rgba(0,0,0,0.62), 0 0 0 1px rgba(205,212,216,0.14), inset 0 2px 3px rgba(226,232,235,0.2), inset 0 -10px 22px rgba(0,0,0,0.72)"
                        : "0 26px 56px rgba(0,0,0,0.68), 0 0 0 1px rgba(242,240,236,0.16), inset 0 2px 3px rgba(242,240,236,0.28), inset 0 -10px 22px rgba(0,0,0,0.72)",
                  }}
                >
                  <div
                    className="relative grid h-full w-full grid-cols-2 grid-rows-2 gap-2.5 overflow-hidden rounded-full p-2.5"
                    style={{
                      background:
                        "radial-gradient(circle at 30% 24%, #2F2E2A 0%, #1F1F1C 45%, #121210 100%)",
                      boxShadow: "inset 0 2px 8px rgba(0,0,0,0.78)",
                    }}
                  >
                    {isPantry ? (
                      <>
                        <ShelfCompartment
                          slot={pantryDisplaySlots[0]}
                          spanTop
                          loading={pantryLoading}
                        />
                        <ShelfCompartment
                          slot={pantryDisplaySlots[1]}
                          compact
                          loading={pantryLoading}
                        />
                        <ShelfCompartment
                          slot={pantryDisplaySlots[2]}
                          compact
                          loading={pantryLoading}
                        />
                      </>
                    ) : (
                      <>
                        {/* Main top compartment */}
                        {plateItems[0] ? (
                          <button
                            type="button"
                            onClick={() => handleSwapCompartment(0)}
                            aria-label={`Swap ${plateItems[0].name}`}
                            className={`group col-span-2 flex flex-col items-center justify-center rounded-t-[160px] rounded-b-xl px-4 pt-3 text-center transition-all duration-200 hover:ring-1 hover:ring-[#E89A3C]/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E89A3C] motion-reduce:transition-none ${
                              building || swappingSlot === 0 ? "scale-[0.97] opacity-55" : "opacity-100"
                            }`}
                            style={{
                              background:
                                "radial-gradient(circle at 50% 18%, rgba(46,45,41,0.95) 0%, rgba(20,20,18,0.96) 86%)",
                              boxShadow:
                                "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.08)",
                            }}
                          >
                            <CompartmentContent item={plateItems[0]} slotLabel="Main" tappable />
                          </button>
                        ) : (
                          <div
                            className="col-span-2 flex flex-col items-center justify-center rounded-t-[160px] rounded-b-xl px-4 pt-3 text-center"
                            style={{
                              background:
                                "radial-gradient(circle at 50% 18%, rgba(46,45,41,0.95) 0%, rgba(20,20,18,0.96) 86%)",
                              boxShadow:
                                "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.08)",
                            }}
                          >
                            <CompartmentContent item={null} slotLabel="Main" />
                          </div>
                        )}

                        {/* Bottom-left side compartment */}
                        {plateItems[1] ? (
                          <button
                            type="button"
                            onClick={() => handleSwapCompartment(1)}
                            aria-label={`Swap ${plateItems[1].name}`}
                            className={`group flex flex-col items-center justify-center rounded-bl-[140px] rounded-br-lg rounded-tl-lg rounded-tr-lg px-2.5 pb-3 pt-1 text-center transition-all duration-200 hover:ring-1 hover:ring-[#E89A3C]/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E89A3C] motion-reduce:transition-none ${
                              building || swappingSlot === 1 ? "scale-[0.97] opacity-55" : "opacity-100"
                            }`}
                            style={{
                              background:
                                "radial-gradient(circle at 38% 28%, rgba(42,41,37,0.95) 0%, rgba(20,20,18,0.96) 86%)",
                              boxShadow:
                                "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.07)",
                            }}
                          >
                            <CompartmentContent
                              item={plateItems[1]}
                              slotLabel="Side"
                              compact
                              tappable
                            />
                          </button>
                        ) : (
                          <div
                            className="flex flex-col items-center justify-center rounded-bl-[140px] rounded-br-lg rounded-tl-lg rounded-tr-lg px-2.5 pb-3 pt-1 text-center"
                            style={{
                              background:
                                "radial-gradient(circle at 38% 28%, rgba(42,41,37,0.95) 0%, rgba(20,20,18,0.96) 86%)",
                              boxShadow:
                                "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.07)",
                            }}
                          >
                            <CompartmentContent item={null} slotLabel="Side" compact />
                          </div>
                        )}

                        {/* Bottom-right compartment */}
                        {plateItems[2] ? (
                          <button
                            type="button"
                            onClick={() => handleSwapCompartment(2)}
                            aria-label={`Swap ${plateItems[2].name}`}
                            className={`group flex flex-col items-center justify-center rounded-br-[140px] rounded-bl-lg rounded-tl-lg rounded-tr-lg px-2.5 pb-3 pt-1 text-center transition-all duration-200 hover:ring-1 hover:ring-[#E89A3C]/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E89A3C] motion-reduce:transition-none ${
                              building || swappingSlot === 2 ? "scale-[0.97] opacity-55" : "opacity-100"
                            }`}
                            style={{
                              background:
                                "radial-gradient(circle at 62% 28%, rgba(42,41,37,0.95) 0%, rgba(20,20,18,0.96) 86%)",
                              boxShadow:
                                "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.07)",
                            }}
                          >
                            <CompartmentContent
                              item={plateItems[2]}
                              slotLabel="Boost"
                              compact
                              tappable
                            />
                          </button>
                        ) : (
                          <div
                            className={`flex flex-col items-center justify-center rounded-br-[140px] rounded-bl-lg rounded-tl-lg rounded-tr-lg px-2.5 pb-3 pt-1 text-center transition-opacity duration-200 motion-reduce:transition-none ${
                              building ? "opacity-55" : "opacity-100"
                            }`}
                            style={{
                              background:
                                "radial-gradient(circle at 62% 28%, rgba(42,41,37,0.95) 0%, rgba(20,20,18,0.96) 86%)",
                              boxShadow:
                                "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.07)",
                            }}
                          >
                            <button
                              type="button"
                              onClick={() => setActiveTool("pantry")}
                              className="group flex flex-col items-center gap-1 rounded-lg px-2 py-1 text-center transition hover:bg-surface-elevated/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E89A3C]"
                            >
                              <span className="text-[11px] font-semibold text-ember tabular-nums">
                                {remainingInr > 0 ? `+ ₹${remainingInr} left` : "+ Extra item"}
                              </span>
                              <span className="text-[10px] leading-tight text-ink-muted group-hover:text-ink">
                                Add protein →
                              </span>
                            </button>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </div>

              {/* Excluded unknown items sit cleanly outside the plate rim (NULL != 0 visual proof) */}
              {isPantry && pantryResult && pantryResult.unresolved_items.length > 0 && (
                <div className="mt-3 flex flex-wrap justify-center gap-1.5">
                  {pantryResult.unresolved_items.map((u) => (
                    <span
                      key={u.name}
                      className="rounded-full bg-[#241C12] px-3 py-1 text-[11px] font-medium text-ember"
                    >
                      {u.name} · Excluded — unknown
                    </span>
                  ))}
                </div>
              )}

              {extraCount > 0 && (
                <p className="mt-2.5 text-center text-[11px] text-ink-muted">
                  + {extraCount} more item{extraCount > 1 ? "s" : ""} on the slip below
                </p>
              )}

              {/* Honest ₹ / g protein readout + physical mode caption */}
              <div className="mt-4 flex flex-col items-center gap-1 text-center">
                <p className="text-xs font-medium text-ink tabular-nums">
                  {activeTotalPrice !== null ? `≈₹${activeTotalPrice}` : "—"} ·{" "}
                  {activeTotalProtein !== null ? `${activeTotalProtein}g protein` : "— protein"} ·{" "}
                  <span className="text-ember">{pricePerGramProtein}</span>
                </p>
                <p className="text-[11px] text-ink-muted">
                  {modeMoodCaption}
                  {!isPantry && plateItems.length > 0 ? " Tap any dish to swap." : ""}
                </p>
                {!isPantry && swapNote && (
                  <p
                    role="status"
                    aria-live="polite"
                    className="mt-1 rounded-full bg-surface px-3 py-1 text-[11px] text-ember"
                  >
                    {swapNote}
                  </p>
                )}
              </div>
            </div>

            {/* Allergen & diet conflict warnings (pantry mode) */}
            {isPantry && pantryResult && pantryResult.allergen_warnings.length > 0 && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl bg-danger/10 px-4 py-3 text-xs text-danger"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <div className="space-y-0.5">
                  {pantryResult.allergen_warnings.map((w) => (
                    <p key={w} className="leading-snug">
                      {w}
                    </p>
                  ))}
                </div>
              </div>
            )}
            {isPantry &&
              pantryResult &&
              pantryResult.resolved_items.some((it) => Boolean(it.diet_conflict)) && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-xl bg-[#241C12] px-4 py-3 text-xs text-ember"
                >
                  <Info className="mt-0.5 h-4 w-4 shrink-0" />
                  <div className="space-y-0.5">
                    {pantryResult.resolved_items
                      .filter((it) => Boolean(it.diet_conflict))
                      .map((it) => (
                        <p key={`${it.food_id}-diet`} className="leading-snug">
                          <span className="font-semibold">{it.name}:</span> {it.diet_conflict}
                        </p>
                      ))}
                  </div>
                </div>
              )}

            {/* Honest kitchen note */}
            {!isPantry && previewDinner.kitchen_note && (
              <div className="flex items-start gap-2.5 rounded-xl bg-[#241C12] px-4 py-3 text-xs text-ink">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ember" />
                <p className="leading-snug">{previewDinner.kitchen_note}</p>
              </div>
            )}

            {/* 3. Signature Warm-Chalk Mess Slip (flat #E8E4DC paper artefact, dark ink) */}
            <div className="overflow-hidden rounded-xl bg-[#E8E4DC] text-[#141412]">
              <div className="px-5 pb-6 pt-5 sm:px-7 sm:pb-7 sm:pt-6">
                {/* Slip header */}
                <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-dashed border-[#141412]/25 pb-3.5">
                  <div>
                    <p className="text-base font-bold tracking-tight text-[#141412] sm:text-lg">
                      {isPantry ? "Shelf slip" : "Tonight's slip"} · {activeModeLabel}
                    </p>
                    <p className="mt-0.5 text-xs text-[#141412]/70">
                      {isPantry
                        ? pantryResult
                          ? pantryResult.recipe_source === "sarvam_105b"
                            ? `Plain Python totals · Sarvam 105B ${pantryResult.latency_ms} ms`
                            : "Plain Python totals · Offline steps"
                          : "Estimates stay blank until checked"
                        : `Approximate local hostel prices${noFridge ? " · room-temp safe" : ""}`}
                    </p>
                  </div>
                  {totalPrepMinutes > 0 && (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-[#141412]/10 px-3 py-1 text-xs font-semibold text-[#141412] tabular-nums">
                      <Clock className="h-3.5 w-3.5" />
                      ~{totalPrepMinutes} min
                    </span>
                  )}
                </div>

                {/* Dotted-leader line items */}
                {slipItems.length > 0 ? (
                  <ul className="mt-4 space-y-2.5 text-sm">
                    {slipItems.map((it, idx) => (
                      <li
                        key={`${it.name}-${idx}`}
                        className="flex items-baseline gap-2"
                      >
                        <span className="shrink-0 font-semibold text-[#141412]">{it.name}</span>
                        <span
                          aria-hidden="true"
                          className="mb-1 min-w-[18px] flex-1 border-b border-dotted border-[#141412]/35"
                        />
                        <span className="shrink-0 text-[13px] font-medium text-[#141412]/85 tabular-nums">
                          {it.note
                            ? it.note
                            : `${it.price !== null ? `≈₹${Math.round(it.price)}` : "—"} · ${
                                it.protein !== null ? `${it.protein}g P` : "—"
                              }`}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-4 text-sm text-[#141412]/65">
                    {isPantry && pantryResult && pantryResult.unresolved_items.length > 0
                      ? "No matching catalog items — unknown foods stay excluded."
                      : "Add items on the left to fill tonight's slip."}
                  </p>
                )}

                {/* Receipt total rule */}
                <div className="mt-5 flex flex-wrap items-baseline justify-between gap-2 border-t border-dashed border-[#141412]/25 pt-3.5 text-sm font-bold tabular-nums sm:text-base">
                  <span>
                    Total {activeTotalPrice !== null ? `≈₹${activeTotalPrice}` : "—"} ·{" "}
                    {activeTotalProtein !== null ? `${activeTotalProtein}g P` : "—"}
                  </span>
                  <span className="rounded-md bg-[#141412] px-2.5 py-1 text-xs font-semibold text-ember sm:text-sm">
                    {pricePerGramProtein}
                  </span>
                </div>

                {/* Pantry lower-bound coverage line (honest NULL != 0) */}
                {isPantry && pantryResult && (
                  <p className="mt-3 text-xs text-[#141412]/75 tabular-nums">
                    Carbs {pantryResult.totals.carbs_g !== null ? `${pantryResult.totals.carbs_g}g` : "—"} ·{" "}
                    Fat {pantryResult.totals.fat_g !== null ? `${pantryResult.totals.fat_g}g` : "—"} ·{" "}
                    Fibre {pantryResult.totals.fibre_g !== null ? `${pantryResult.totals.fibre_g}g` : "—"} (
                    {pantryResult.totals.coverage_pct?.protein_g ?? 0}% protein mass known)
                  </p>
                )}

                {/* Large, easy-to-read Recipe Steps */}
                {activePrepSteps.length > 0 && (
                  <div className="mt-5 border-t border-[#141412]/15 pt-4">
                    <p className="mb-3.5 text-sm font-bold tracking-tight text-[#141412] sm:text-base">
                      {t(uiLang, "label.howToMake")}
                    </p>
                    <ol className="space-y-3.5">
                      {activePrepSteps.map((step, idx) => (
                        <li
                          key={`${step.step}-${step.title}`}
                          className="flex items-start justify-between gap-3 rounded-xl bg-[#141412]/[0.055] px-4 py-3.5"
                        >
                          <div className="flex min-w-0 items-start gap-3">
                            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#141412] text-xs font-bold text-[#E8E4DC] tabular-nums">
                              {idx + 1}
                            </span>
                            <div className="min-w-0">
                              <p className="text-sm font-bold leading-snug text-[#141412] sm:text-[15px]">
                                {step.title}
                              </p>
                              <p className="mt-1 text-sm leading-relaxed text-[#141412]/85">
                                {step.detail}
                              </p>
                            </div>
                          </div>
                          <span className="shrink-0 rounded-full bg-[#141412]/10 px-2.5 py-0.5 text-xs font-semibold text-[#141412] tabular-nums">
                            {step.minutes} min
                          </span>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Modal-only close footer */}
      {!inline && (
        <div className="mt-4 flex items-center justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="min-h-[40px] rounded-xl bg-surface px-4 text-xs font-semibold text-ink-muted transition hover:bg-surface-elevated hover:text-ink"
          >
            Close
          </button>
        </div>
      )}
    </div>
  );

  if (inline) {
    return <div className="pb-24 lg:pb-8">{cardContent}</div>;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/80 p-0 sm:items-center sm:p-4 lg:p-6"
      onClick={onClose}
    >
      <div className="w-full max-w-5xl rounded-t-2xl bg-rail p-5 sm:rounded-xl sm:p-7">
        {cardContent}
      </div>
    </div>
  );
};

const SocketIcon: React.FC<{ mode: KitchenMode; active: boolean }> = ({ mode, active }) => {
  const stroke = active ? "#E89A3C" : "#8F8B82";
  if (mode === "none") {
    return (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="2.5" y="2.5" width="15" height="15" rx="3" stroke={stroke} strokeWidth="1.4" strokeOpacity="0.65" />
        <circle cx="10" cy="6.8" r="1.1" fill={stroke} fillOpacity="0.45" />
        <circle cx="7.2" cy="12.2" r="1" fill={stroke} fillOpacity="0.45" />
        <circle cx="12.8" cy="12.2" r="1" fill={stroke} fillOpacity="0.45" />
      </svg>
    );
  }
  if (mode === "kettle") {
    return (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="2.5" y="2.5" width="15" height="15" rx="3" stroke={stroke} strokeWidth="1.4" />
        <circle cx="10" cy="6.8" r="1.3" fill={active ? "#E89A3C" : stroke} />
        <circle cx="7.2" cy="12.2" r="1.1" fill={active ? "#E89A3C" : stroke} />
        <circle cx="12.8" cy="12.2" r="1.1" fill={active ? "#E89A3C" : stroke} />
      </svg>
    );
  }
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <circle cx="10" cy="10" r="6.8" stroke={stroke} strokeWidth="1.4" />
      <circle cx="10" cy="10" r="3.4" stroke={stroke} strokeWidth="1.4" strokeDasharray="2 2" />
    </svg>
  );
};

const ShelfCompartment: React.FC<{
  slot: { label: string; item: PlateDisplayItem | null; pendingName?: string };
  spanTop?: boolean;
  compact?: boolean;
  loading?: boolean;
}> = ({ slot, spanTop = false, compact = false, loading = false }) => {
  const shapeClass = spanTop
    ? "col-span-2 rounded-t-[160px] rounded-b-xl px-4 pt-3"
    : "rounded-b-[120px] rounded-t-lg px-2.5 pb-3 pt-1";

  return (
    <div
      className={`flex flex-col items-center justify-center text-center transition-opacity duration-200 motion-reduce:transition-none ${shapeClass} ${
        loading ? "opacity-55" : "opacity-100"
      }`}
      style={{
        background:
          "radial-gradient(circle at 50% 24%, rgba(44,43,39,0.95) 0%, rgba(20,20,18,0.96) 86%)",
        boxShadow:
          "inset 0 2px 10px rgba(0,0,0,0.72), inset 0 -1px 0 rgba(242,240,236,0.07)",
      }}
    >
      {slot.item ? (
        <CompartmentContent item={slot.item} slotLabel={slot.label} compact={compact} />
      ) : slot.pendingName ? (
        <div className="flex flex-col items-center gap-1">
          <p className="line-clamp-2 max-w-[130px] text-xs font-semibold leading-tight text-ink">
            {slot.pendingName}
          </p>
          <span className="rounded-full bg-[#241C12] px-2 py-0.5 text-[9px] font-medium text-ember">
            Staged
          </span>
        </div>
      ) : (
        <span className="text-[11px] text-ink-muted/55">{slot.label}</span>
      )}
    </div>
  );
};

const CompartmentContent: React.FC<{
  item: PlateDisplayItem | null;
  slotLabel: string;
  compact?: boolean;
  tappable?: boolean;
}> = ({ item, slotLabel, compact = false, tappable = false }) => {
  if (!item) {
    return <span className="text-[11px] text-ink-muted/70">{slotLabel}</span>;
  }

  const priceVal =
    item.approx_price_inr !== null && item.approx_price_inr !== undefined && Number.isFinite(item.approx_price_inr)
      ? `≈₹${Math.round(item.approx_price_inr)}`
      : "—";

  const proteinVal =
    item.protein_g !== null && item.protein_g !== undefined && Number.isFinite(item.protein_g)
      ? `${item.protein_g}g P`
      : "—";

  return (
    <div className="flex max-w-full flex-col items-center gap-1.5">
      <p
        className={`line-clamp-2 font-semibold leading-tight text-ink ${
          compact ? "max-w-[115px] text-[11px]" : "max-w-[200px] text-xs sm:text-sm"
        }`}
      >
        {item.name}
      </p>
      <div className="flex flex-wrap items-center justify-center gap-1">
        <span className="rounded-full bg-[#241C12] px-2 py-0.5 text-[10px] font-semibold text-ember tabular-nums">
          {priceVal}
        </span>
        <span className="rounded-full bg-sage-soft px-2 py-0.5 text-[10px] font-medium text-sage tabular-nums">
          {proteinVal}
        </span>
      </div>
      {tappable && (
        <span className="text-[9px] font-medium text-ember/80 opacity-65 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100 motion-reduce:transition-none">
          Swap
        </span>
      )}
    </div>
  );
};
