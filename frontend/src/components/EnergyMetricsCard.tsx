import React, { useState } from "react";
import { Pencil, X } from "lucide-react";
import type { EnergyMetricsResponse } from "../types/api";

interface Props {
  data: EnergyMetricsResponse | null;
  busy?: boolean;
  onSaveMetrics: (payload: {
    age: number;
    height_cm: number;
    weight_kg: number;
    goal?: "fat_loss" | "maintenance" | "muscle_gain";
  }) => Promise<void>;
  onActivityChange: (activity: string) => void;
}

const ACTIVITIES = [
  { key: "sedentary", label: "Sedentary (1.2×)" },
  { key: "light", label: "Light (1.375×)" },
  { key: "moderate", label: "Moderate (1.55×)" },
  { key: "active", label: "Active (1.725×)" },
];

export const EnergyMetricsCard: React.FC<Props> = ({
  data,
  busy,
  onSaveMetrics,
  onActivityChange,
}) => {
  const [editing, setEditing] = useState(false);
  const [age, setAge] = useState("22");
  const [heightCm, setHeightCm] = useState("172");
  const [weightKg, setWeightKg] = useState("65");
  const [goal, setGoal] = useState<"fat_loss" | "maintenance" | "muscle_gain">("muscle_gain");
  const [formErr, setFormErr] = useState<string | null>(null);

  if (!data) return null;

  const openEdit = () => {
    setAge(String(data.profile.age ?? 22));
    setHeightCm(String(data.profile.height_cm ?? 172));
    setWeightKg(String(data.profile.weight_kg ?? 65));
    setGoal(data.active_goal ?? "muscle_gain");
    setFormErr(null);
    setEditing(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const a = Number(age);
    const h = Number(heightCm);
    const w = Number(weightKg);
    if (!Number.isFinite(a) || a < 14 || a > 100) {
      setFormErr("Age must be between 14 and 100.");
      return;
    }
    if (!Number.isFinite(h) || h < 100 || h > 250) {
      setFormErr("Height must be between 100 and 250 cm.");
      return;
    }
    if (!Number.isFinite(w) || w < 30 || w > 250) {
      setFormErr("Weight must be between 30 and 250 kg.");
      return;
    }
    setFormErr(null);
    await onSaveMetrics({ age: Math.round(a), height_cm: h, weight_kg: w, goal });
    setEditing(false);
  };

  const pct =
    data.logged_kcal !== null && data.active_target_kcal
      ? Math.min(100, Math.round((data.logged_kcal / data.active_target_kcal) * 100))
      : 0;

  return (
    <section className="ripple-card space-y-4 rounded-md p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">Daily Energy, BMI &amp; Calorie Targets</h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            Mifflin-St Jeor equation with Asian-Indian BMI cutoffs (18.5–22.9 normal).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Activity level"
            value={data.profile.activity}
            onChange={(e) => onActivityChange(e.target.value)}
            className="h-8 rounded-md bg-surface-inner px-2.5 text-xs text-ink focus:outline-none focus:ring-1 focus:ring-ember"
          >
            {ACTIVITIES.map((a) => (
              <option key={a.key} value={a.key}>
                {a.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => (editing ? setEditing(false) : openEdit())}
            className="inline-flex h-8 items-center gap-1.5 rounded-md bg-surface-inner px-3 text-xs font-medium text-ink transition hover:bg-ember hover:text-[#140E05]"
          >
            {editing ? <X className="h-3.5 w-3.5" /> : <Pencil className="h-3.5 w-3.5" />}
            {editing ? "Cancel" : data.has_metrics ? "Edit body" : "Add body metrics"}
          </button>
        </div>
      </div>

      {editing && (
        <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-3 rounded-md bg-surface-inner p-3.5 sm:grid-cols-5">
          <div>
            <label htmlFor="energy-age" className="mb-1 block text-[11px] text-ink-muted">Age</label>
            <input
              id="energy-age"
              type="number"
              value={age}
              onChange={(e) => setAge(e.target.value)}
              className="h-9 w-full rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums focus:outline-none focus:ring-1 focus:ring-ember"
            />
          </div>
          <div>
            <label htmlFor="energy-height" className="mb-1 block text-[11px] text-ink-muted">Height (cm)</label>
            <input
              id="energy-height"
              type="number"
              step="0.5"
              value={heightCm}
              onChange={(e) => setHeightCm(e.target.value)}
              className="h-9 w-full rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums focus:outline-none focus:ring-1 focus:ring-ember"
            />
          </div>
          <div>
            <label htmlFor="energy-weight" className="mb-1 block text-[11px] text-ink-muted">Weight (kg)</label>
            <input
              id="energy-weight"
              type="number"
              step="0.5"
              value={weightKg}
              onChange={(e) => setWeightKg(e.target.value)}
              className="h-9 w-full rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums focus:outline-none focus:ring-1 focus:ring-ember"
            />
          </div>
          <div>
            <label htmlFor="energy-goal" className="mb-1 block text-[11px] text-ink-muted">Goal</label>
            <select
              id="energy-goal"
              value={goal}
              onChange={(e) => setGoal(e.target.value as "fat_loss" | "maintenance" | "muscle_gain")}
              className="h-9 w-full rounded-md bg-canvas px-2 text-xs text-ink focus:outline-none focus:ring-1 focus:ring-ember"
            >
              <option value="fat_loss">Fat loss</option>
              <option value="maintenance">Maintenance</option>
              <option value="muscle_gain">Muscle gain</option>
            </select>
          </div>
          <div className="col-span-2 flex items-end sm:col-span-1">
            <button
              type="submit"
              disabled={busy}
              className="h-9 w-full rounded-md bg-ember text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-50"
            >
              Save
            </button>
          </div>
          {formErr && <p className="col-span-full text-xs text-danger">{formErr}</p>}
        </form>
      )}

      {!data.has_metrics || !data.bmi || !data.bmr || !data.tdee || !data.targets ? (
        <div className="rounded-md bg-surface-inner px-4 py-3 text-xs text-ink-muted">
          {data.note || "Add age, height, and weight to compute BMI, BMR, and goal calorie targets."}
        </div>
      ) : (
        <div className="space-y-4">
          {/* Today's intake + BMI + BMR/TDEE */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {/* Daily Calorie Intake */}
            <div className="rounded-md bg-surface-inner p-3.5">
              <p className="text-[11px] text-ink-muted">Today&apos;s logged intake</p>
              <p className="mt-1 font-display text-2xl font-extrabold text-ink tabular-nums">
                {data.logged_kcal !== null ? `${data.logged_kcal}` : "Unknown"}{" "}
                <span className="text-xs font-normal text-ink-muted">
                  / {data.active_target_kcal} kcal
                </span>
              </p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full bg-ember transition-all duration-300"
                  style={{ width: `${pct}%` }}
                />
              </div>
              <p className="mt-1.5 text-[11px] text-ink-muted tabular-nums">
                {data.remaining_kcal !== null
                  ? data.remaining_kcal >= 0
                    ? `${data.remaining_kcal} kcal remaining`
                    : `${Math.abs(data.remaining_kcal)} kcal above estimate`
                  : "Log meals to calculate intake"}
              </p>
            </div>

            {/* BMI */}
            <div className="rounded-md bg-surface-inner p-3.5">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[11px] text-ink-muted">BMI</p>
                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-semibold ${
                    data.bmi.tone === "good"
                      ? "bg-sage-soft text-sage"
                      : data.bmi.tone === "alert"
                      ? "bg-danger/15 text-danger"
                      : "bg-ember/20 text-ember"
                  }`}
                >
                  {data.bmi.category}
                </span>
              </div>
              <p className="mt-1 font-display text-2xl font-extrabold text-ink tabular-nums">
                {data.bmi.value}
              </p>
              <p className="mt-1.5 text-[11px] leading-snug text-ink-muted">
                {data.profile.height_cm} cm · {data.profile.weight_kg} kg · {data.profile.age}y
              </p>
            </div>

            {/* BMR & TDEE range */}
            <div className="rounded-md bg-surface-inner p-3.5">
              <p className="text-[11px] text-ink-muted">Maintenance (TDEE estimate)</p>
              <p className="mt-1 font-display text-2xl font-extrabold text-ink tabular-nums">
                {data.tdee.midpoint} <span className="text-xs font-normal text-ink-muted">kcal</span>
              </p>
              <p className="mt-1.5 text-[11px] text-ink-muted tabular-nums">
                BMR {data.bmr.low}–{data.bmr.high} · TDEE {data.tdee.low}–{data.tdee.high}
              </p>
            </div>
          </div>

          {/* 3 Goal Targets */}
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            {(["fat_loss", "maintenance", "muscle_gain"] as const).map((gKey) => {
              const t = data.targets![gKey];
              const active = data.active_goal === gKey;
              return (
                <div
                  key={gKey}
                  className={`rounded-md p-3 ${
                    active ? "bg-surface-inner ring-1 ring-ember/50" : "bg-canvas"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">{t.label}</span>
                    <span className="text-[10px] font-medium text-ink-muted tabular-nums">
                      {t.delta}
                    </span>
                  </div>
                  <p className="mt-1 text-lg font-extrabold text-ink tabular-nums">
                    {t.kcal} <span className="text-xs font-normal text-ink-muted">kcal/day</span>
                  </p>
                  <p className="mt-0.5 text-[11px] text-ink-muted">{t.note}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <p className="text-[11px] text-ink-muted">{data.disclaimer}</p>
    </section>
  );
};
