import React, { useEffect, useState } from "react";
import { Activity, Calendar, Check, Layers, ThumbsUp } from "lucide-react";
import { fetchProgressWeek } from "../services/api";
import type { ProgressWeekResponse } from "../types/api";

export const ProgressView: React.FC = () => {
  const [data, setData] = useState<ProgressWeekResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchProgressWeek()
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load progress."));
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-danger/35 bg-danger/10 p-4 text-xs text-danger">
        {error}
      </div>
    );
  }
  if (!data) {
    return <div className="ripple-card rounded-2xl p-6 text-sm text-ink-muted">Loading weekly progress…</div>;
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-ink sm:text-3xl">
          Weekly <span className="text-volt">Progress</span>
        </h1>
        <p className="mt-1 text-xs text-ink-muted">Live rollup from SQLite events and plan history.</p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="ripple-card-volt rounded-2xl p-4">
          <Calendar className="mb-2 h-5 w-5 text-volt" />
          <p className="text-xs text-ink-muted">Complete Food Days</p>
          <p className="mt-1 text-2xl font-bold text-ink tabular-nums">
            {data.complete_food_days} / {data.window_days}
          </p>
        </div>
        <div className="ripple-card rounded-2xl p-4">
          <Activity className="mb-2 h-5 w-5 text-volt" />
          <p className="text-xs text-ink-muted">Sets Logged</p>
          <p className="mt-1 text-2xl font-bold text-ink tabular-nums">{data.sets_logged}</p>
        </div>
        <div className="ripple-card rounded-2xl p-4">
          <Layers className="mb-2 h-5 w-5 text-volt" />
          <p className="text-xs text-ink-muted">Plans Generated</p>
          <p className="mt-1 text-2xl font-bold text-ink tabular-nums">{data.plans_generated}</p>
        </div>
        <div className="ripple-card rounded-2xl p-4">
          <ThumbsUp className="mb-2 h-5 w-5 text-volt" />
          <p className="text-xs text-ink-muted">Plan Feedback</p>
          <p className="mt-1 text-2xl font-bold text-ink tabular-nums">
            {data.feedback_summary.accept} ↑ · {data.feedback_summary.reject} ↓
          </p>
        </div>
      </div>

      <div className="ripple-card flex flex-col gap-4 rounded-2xl p-4 sm:flex-row sm:items-center sm:p-5">
        <span className="shrink-0 text-sm font-semibold text-ink">7-Day Food Log Consistency</span>
        <div className="grid flex-1 grid-cols-4 gap-2.5 sm:grid-cols-7">
          {data.day_completeness.map((d) => (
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
    </div>
  );
};
