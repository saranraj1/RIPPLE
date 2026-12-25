import React, { useState } from "react";
import { Info, Plus } from "lucide-react";
import type { GapRescueResponse, GapSuggestion } from "../types/api";

interface Props {
  data: GapRescueResponse | null;
  busy?: boolean;
  onQuickLog: (foodId: string, name: string) => Promise<void>;
}

const SuggestionRow: React.FC<{
  item: GapSuggestion;
  disabled?: boolean;
  onLog: () => void;
}> = ({ item, disabled, onLog }) => (
  <div className="flex items-center justify-between gap-2 rounded-md bg-canvas px-3 py-2 text-xs">
    <div className="min-w-0 flex-1">
      <p className="truncate font-medium text-ink">
        {item.name}{" "}
        <span className="text-ink-muted">
          ({item.serving_unit}, {item.grams_per_unit} g)
        </span>
      </p>
      <p className="mt-0.5 text-[11px] text-ink-muted tabular-nums">{item.why}</p>
    </div>
    <button
      type="button"
      disabled={disabled}
      onClick={onLog}
      className="inline-flex min-h-[30px] shrink-0 items-center gap-1 rounded-md bg-surface-inner px-2.5 py-1 text-[11px] font-semibold text-ink transition hover:bg-ember hover:text-[#140E05] disabled:opacity-40"
    >
      <Plus className="h-3 w-3" />
      Log
    </button>
  </div>
);

export const NutrientGapRescue: React.FC<Props> = ({ data, busy, onQuickLog }) => {
  const [loggingId, setLoggingId] = useState<string | null>(null);

  if (!data) return null;

  const handleLog = async (foodId: string, name: string) => {
    setLoggingId(foodId);
    try {
      await onQuickLog(foodId, name);
    } finally {
      setLoggingId(null);
    }
  };

  return (
    <section className="ripple-card space-y-4 rounded-md p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-ink">Nutrient Gap Rescue</h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            Affordable {data.diet_type.replace("_", "-")} foods ranked by nutrient value per rupee.
          </p>
        </div>
        <span className="rounded-md bg-surface-inner px-2.5 py-1 text-[11px] font-medium text-ink-muted tabular-nums">
          {data.complete_days} / {data.min_complete_days} complete days needed
        </span>
      </div>

      {data.gated ? (
        <div className="space-y-3">
          <div className="flex items-start gap-2.5 rounded-md bg-surface-inner px-3.5 py-3 text-xs text-ink-muted">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-ember" />
            <span>
              <strong className="text-ink">Not enough logged days to claim a gap.</strong>{" "}
              Mark at least {data.min_complete_days} days complete (or load the 5-day sample log in{" "}
              <strong className="text-ink">Progress</strong>) to unlock personalized gap claims. Below are general high-value foods — not a gap claim.
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {data.sample_picks.map((pick) => (
              <div key={pick.code} className="space-y-2 rounded-md bg-surface-inner p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-ink">{pick.label}</span>
                  <span className="text-[10px] text-ink-muted tabular-nums">
                    {pick.foods_with_data} foods tracked
                  </span>
                </div>
                <div className="space-y-1.5">
                  {pick.suggestions.map((s) => (
                    <SuggestionRow
                      key={`${pick.code}-${s.food_id}`}
                      item={s}
                      disabled={busy || loggingId === s.food_id}
                      onLog={() => void handleLog(s.food_id, s.name)}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : data.gaps.length === 0 ? (
        <div className="rounded-md bg-sage-soft px-3.5 py-3 text-xs text-sage">
          All assessed nutrients with sufficient coverage are on track across your logged days.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {data.gaps.map((gap) => (
            <div key={gap.code} className="space-y-2.5 rounded-md bg-surface-inner p-3.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-ink">{gap.label}</p>
                  <p className="text-[11px] text-ink-muted tabular-nums">
                    {gap.avg_lower_bound !== null ? `${gap.avg_lower_bound}` : "Unknown"} / {gap.reference}{" "}
                    {gap.unit} ref
                  </p>
                </div>
                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-semibold ${
                    gap.status === "consistently_low"
                      ? "bg-ember/20 text-ember"
                      : "bg-canvas text-ink-muted"
                  }`}
                >
                  {gap.status === "consistently_low" ? "Low avg" : "Below ref"}
                </span>
              </div>

              <p className="text-[11px] leading-snug text-ink-muted">{gap.reason}</p>

              <div className="space-y-1.5">
                {gap.suggestions.map((s) => (
                  <SuggestionRow
                    key={`${gap.code}-${s.food_id}`}
                    item={s}
                    disabled={busy || loggingId === s.food_id}
                    onLog={() => void handleLog(s.food_id, s.name)}
                  />
                ))}
              </div>

              <p className="text-[10px] text-ink-muted tabular-nums">
                Data coverage: {Math.round(gap.coverage_pct)}% · {gap.foods_with_data} foods have {gap.label.toLowerCase()} data
              </p>
            </div>
          ))}
        </div>
      )}

      <p className="text-[11px] text-ink-muted">{data.disclaimer}</p>
    </section>
  );
};
