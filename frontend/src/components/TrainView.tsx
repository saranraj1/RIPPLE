import React, { useEffect, useState } from "react";
import { Check, Dumbbell, ThumbsDown, ThumbsUp, Timer } from "lucide-react";
import { logWorkoutSet, submitFeedback } from "../services/api";
import type { PlanBundle } from "../types/api";

interface Props {
  planBundle: PlanBundle | null;
  onNotify: (msg: string) => void;
}

export const TrainView: React.FC<Props> = ({ planBundle, onNotify }) => {
  const [doneSets, setDoneSets] = useState<Record<string, boolean>>({});
  const [restSec, setRestSec] = useState<number>(0);

  useEffect(() => {
    if (restSec <= 0) return;
    const t = window.setInterval(() => setRestSec((s) => Math.max(0, s - 1)), 1000);
    return () => window.clearInterval(t);
  }, [restSec]);

  if (!planBundle) {
    return (
      <div className="ripple-card rounded-2xl p-6 text-sm text-ink-muted">
        Loading today&apos;s workout plan…
      </div>
    );
  }

  const { workout } = planBundle.plan;

  const handleToggleSet = async (exId: string, setNum: number, repsStr: string) => {
    const key = `${exId}:${setNum}`;
    const next = !doneSets[key];
    setDoneSets((prev) => ({ ...prev, [key]: next }));
    if (next) {
      setRestSec(60);
      const reps = parseInt(repsStr.split("-")[0], 10) || 10;
      try {
        await logWorkoutSet(planBundle.plan_id, {
          exercise_id: exId,
          set_num: setNum,
          reps,
          completed: true,
        });
        onNotify(`Logged set ${setNum} — rest timer started (60s).`);
      } catch (e) {
        onNotify(e instanceof Error ? e.message : "Could not log set.");
      }
    }
  };

  const handleFeedback = async (action: "accept" | "reject") => {
    try {
      await submitFeedback({
        plan_id: planBundle.plan_id,
        target_type: "workout",
        target_id: planBundle.plan_id,
        action,
      });
      onNotify(action === "accept" ? "Feedback saved: Workout works for you." : "Feedback saved: Noted for tuning.");
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Could not save feedback.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-ink sm:text-3xl">
            Train · <span className="text-volt">{workout.focus}</span>
          </h1>
          <p className="mt-1 text-xs text-ink-muted tabular-nums">
            Estimated {Math.round(workout.estimated_min)} min
            {workout.superset_applied ? " · Superset compression active (R1)" : ""}
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-full border border-white/10 bg-surface px-4 py-2 text-xs tabular-nums">
          <Timer className={`h-4 w-4 ${restSec > 0 ? "text-volt" : "text-ink-muted"}`} />
          <span className={restSec > 0 ? "font-semibold text-volt" : "text-ink-muted"}>
            {restSec > 0 ? `Rest: ${restSec}s` : "Rest timer ready"}
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {workout.items.map((ex) => (
          <div key={ex.id} className="ripple-card rounded-2xl p-4 sm:p-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <Dumbbell className="h-4 w-4 text-volt" />
                  <h2 className="text-base font-semibold text-ink">{ex.name}</h2>
                </div>
                <p className="mt-0.5 text-xs capitalize text-ink-muted">
                  Primary: {ex.primary_muscles.join(", ")} · Target RIR {ex.rir}
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{ex.cues}</p>
              </div>
              <span className="rounded-lg border border-white/10 bg-canvas px-2.5 py-1 text-xs font-medium text-ink tabular-nums">
                {ex.sets} × {ex.reps}
              </span>
            </div>

            <div className="mt-3 flex flex-wrap gap-2">
              {Array.from({ length: ex.sets }).map((_, i) => {
                const sNum = i + 1;
                const key = `${ex.id}:${sNum}`;
                const done = !!doneSets[key];
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => handleToggleSet(ex.id, sNum, ex.reps)}
                    className={`inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                      done
                        ? "bg-volt text-[#0A0F0D]"
                        : "border border-white/15 bg-surface-inner text-ink hover:border-volt/50"
                    }`}
                  >
                    {done && <Check className="h-3.5 w-3.5 stroke-[3]" />}
                    Set {sNum}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      <div className="ripple-card flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4 text-xs">
        <span className="text-ink-muted">{workout.heuristic_note}</span>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => handleFeedback("accept")}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-volt/35 bg-volt/10 px-3 text-volt"
          >
            <ThumbsUp className="h-3.5 w-3.5" /> Feels right
          </button>
          <button
            type="button"
            onClick={() => handleFeedback("reject")}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-white/15 bg-surface-inner px-3 text-ink-muted"
          >
            <ThumbsDown className="h-3.5 w-3.5" /> Too much
          </button>
        </div>
      </div>
    </div>
  );
};
