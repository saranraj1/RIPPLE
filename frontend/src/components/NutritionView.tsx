import React, { useEffect, useState } from "react";
import { Bone, Calendar, Check, Droplet, Info, Plus, Search, Sun } from "lucide-react";
import {
  fetchNutritionAssessment,
  fetchNutritionDay,
  logMealApi,
  searchFoodsApi,
  toggleDayComplete,
} from "../services/api";
import type {
  FoodSearchItem,
  NutritionAssessmentResponse,
  NutritionDayResponse,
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
      <svg className="h-12 w-12 -rotate-90" viewBox="0 0 52 52">
        <circle cx="26" cy="26" r={r} fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth="4.5" />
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
}

export const NutritionView: React.FC<Props> = ({ refreshToken }) => {
  const [day, setDay] = useState<NutritionDayResponse | null>(null);
  const [assess, setAssess] = useState<NutritionAssessmentResponse | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<FoodSearchItem[]>([]);
  const [foodTotal, setFoodTotal] = useState<number | null>(null);
  const [slot, setSlot] = useState("lunch");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setError(null);
      const [d, a] = await Promise.all([fetchNutritionDay(), fetchNutritionAssessment(7)]);
      setDay(d);
      setAssess(a);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load nutrition data.");
    }
  };

  useEffect(() => {
    load();
    searchFoodsApi("")
      .then((res) => {
        if (typeof res.total === "number") setFoodTotal(res.total);
      })
      .catch(() => {});
  }, [refreshToken]);

  useEffect(() => {
    const t = window.setTimeout(async () => {
      if (!query.trim()) {
        setResults([]);
        return;
      }
      try {
        const res = await searchFoodsApi(query.trim());
        setResults(res.items);
      } catch {
        // ignore transient search error
      }
    }, 180);
    return () => window.clearTimeout(t);
  }, [query]);

  const handleAdd = async (food: FoodSearchItem) => {
    setBusy(true);
    try {
      await logMealApi(food.id, 1, slot);
      setQuery("");
      setResults([]);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not log meal.");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleComplete = async () => {
    if (!day) return;
    setBusy(true);
    try {
      await toggleDayComplete(day.date, !day.is_complete);
      await load();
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
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-3">
            <span className="h-8 w-1 rounded-full bg-volt" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Logged intake with <span className="text-volt">honest coverage</span>
            </h1>
          </div>
          <div className="mt-3 inline-flex flex-wrap items-center gap-2 rounded-full border border-white/10 bg-[#111917] px-3.5 py-1.5 text-xs text-ink-muted">
            <Calendar className="h-3.5 w-3.5 text-ink" />
            <span className="font-medium text-ink tabular-nums">
              {assess ? `${assess.complete_days} of ${assess.days} days complete` : "Loading…"}
            </span>
            <span>· Incomplete days are never counted as zero</span>
            <span className="rounded-full bg-volt/15 px-2 py-0.5 text-[10px] font-medium text-volt">
              Live SQLite
            </span>
          </div>
        </div>

        {day && (
          <button
            type="button"
            disabled={busy}
            onClick={handleToggleComplete}
            className={`min-h-[40px] rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              day.is_complete
                ? "border border-volt/40 bg-[#122017] text-volt"
                : "bg-volt text-[#0A0F0D] hover:bg-volt-hover"
            }`}
          >
            {day.is_complete ? "✓ Today marked complete" : "Mark today complete"}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-danger/35 bg-danger/10 px-4 py-2.5 text-xs text-danger">
          {error}
        </div>
      )}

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
                isWarn ? "ripple-card-amber" : "ripple-card-volt"
              }`}
            >
              <div>
                <Icon className={`mb-2 h-5 w-5 ${isWarn ? "text-amber" : "text-volt"}`} />
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">
                      {entry?.label || NUTRIENT_LABELS[code] || code}
                    </p>
                    <p className="mt-0.5 truncate text-lg font-bold text-ink tabular-nums">{displayVal}</p>
                  </div>
                  <RadialRing pct={cov} color={isWarn ? "#F5B041" : "#C6F94A"} />
                </div>
              </div>
              <div
                className={`mt-4 inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium ${
                  isWarn
                    ? "border-amber/35 bg-amber/10 text-amber"
                    : "border-volt/25 bg-volt/10 text-volt"
                }`}
              >
                <Info className="h-3.5 w-3.5 shrink-0" />
                <span>
                  {pat?.status === "insufficient_data"
                    ? "Insufficient data"
                    : pat?.status === "insufficient_logging"
                    ? "Insufficient logging"
                    : `${Math.round(cov)}% mass covered`}
                </span>
              </div>
            </div>
          );
        })}

        <div className="ripple-card-muted flex flex-col justify-between rounded-2xl p-4">
          <div>
            <span className="mb-2 inline-flex h-6 items-center rounded border border-white/25 px-1.5 text-[10px] font-bold text-ink">
              B12
            </span>
            <p className="text-sm font-semibold text-ink">Vitamin B12</p>
          </div>
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-white/10 bg-[#0D1314] p-2.5 text-xs leading-snug text-ink-muted">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>Not assessable from food logs</span>
          </div>
        </div>

        <div className="ripple-card-muted flex flex-col justify-between rounded-2xl p-4">
          <div>
            <Sun className="mb-2 h-5 w-5 text-ink" />
            <p className="text-sm font-semibold text-ink">Vitamin D</p>
          </div>
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-white/10 bg-[#0D1314] p-2.5 text-xs leading-snug text-ink-muted">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>Not assessable from food logs</span>
          </div>
        </div>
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
            <div key={code} className="min-w-0 rounded-xl border border-white/10 bg-surface-inner p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate whitespace-nowrap text-xs font-medium text-ink-muted">
                  {entry?.label || NUTRIENT_LABELS[code] || code}
                </span>
                <span className={`shrink-0 text-[10px] font-semibold tabular-nums ${isWarn ? "text-amber" : "text-volt"}`}>
                  {Math.round(cov)}%
                </span>
              </div>
              <p className="mt-1 text-base font-bold text-ink tabular-nums">{displayVal}</p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                <div
                  className={`h-full rounded-full ${isWarn ? "bg-amber" : "bg-volt"}`}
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
              <h2 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Macros &amp; Fibre
              </h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {macroCodes.map(renderCompactCard)}
              </div>
            </div>
            <div>
              <h2 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                More Micronutrients
              </h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                {microCodes.map(renderCompactCard)}
              </div>
            </div>
          </div>
        );
      })()}

      {/* Quick manual food search & log (uses 80-food DB + Tamil aliases) */}
      <div className="ripple-card rounded-2xl p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">
            Quick Food Log{foodTotal !== null ? ` (${foodTotal} South Indian & Hostel Foods)` : ""}
          </h2>
          <span className="text-xs text-ink-muted tabular-nums">
            Today: {day?.logged_item_count ?? 0} item(s) · ≈ ₹{day?.approx_cost_inr ?? 0} · {day?.total_mass_g ?? 0} g
          </span>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <select
            value={slot}
            onChange={(e) => setSlot(e.target.value)}
            className="min-h-[42px] rounded-xl border border-white/10 bg-surface-inner px-3 text-xs text-ink focus:border-volt/50 focus:outline-none"
          >
            <option value="breakfast">Breakfast</option>
            <option value="lunch">Lunch</option>
            <option value="dinner">Dinner</option>
            <option value="snack">Snack</option>
          </select>
          <div className="flex min-h-[42px] flex-1 items-center gap-2 rounded-xl border border-white/10 bg-surface-inner px-3">
            <Search className="h-4 w-4 shrink-0 text-ink-muted" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search food or Tamil alias (e.g. idli, இட்லி, muttai, sambar)..."
              className="min-w-0 flex-1 bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
            />
          </div>
        </div>

        {results.length > 0 && (
          <ul className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {results.map((f) => (
              <li
                key={f.id}
                className="flex items-center justify-between rounded-xl border border-white/10 bg-canvas px-3 py-2 text-xs"
              >
                <div>
                  <p className="font-medium text-ink">{f.name}</p>
                  <p className="text-ink-muted tabular-nums">
                    1 {f.serving_unit} ({f.grams_per_unit} g) · ≈ ₹{f.approx_price_inr}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleAdd(f)}
                  className="inline-flex min-h-[34px] items-center gap-1 rounded-lg bg-volt px-2.5 py-1 text-xs font-semibold text-[#0A0F0D] hover:bg-volt-hover disabled:opacity-40"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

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
                d.is_complete ? "border-volt/35 bg-[#122017]" : "border-white/10 bg-[#0E1415]"
              }`}
            >
              <span className="text-xs font-medium text-ink">{d.label}</span>
              {d.is_complete ? (
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-volt text-[#0A0F0D]">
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
  );
};
