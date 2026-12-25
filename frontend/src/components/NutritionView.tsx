import React from "react";
import { Bone, Calendar, Check, Droplet, Info, Sun, type LucideIcon } from "lucide-react";

interface RadialRingProps {
  pct: number;
  color: string;
  trackColor: string;
}

const RadialRing: React.FC<RadialRingProps> = ({ pct, color, trackColor }) => {
  const r = 24;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - pct / 100);
  return (
    <div className="relative flex h-14 w-14 shrink-0 items-center justify-center">
      <svg className="h-14 w-14 -rotate-90" viewBox="0 0 60 60">
        <circle cx="30" cy="30" r={r} fill="none" stroke={trackColor} strokeWidth="5" />
        <circle
          cx="30"
          cy="30"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
        />
      </svg>
      <span className="absolute text-xs font-semibold text-ink tabular-nums">{pct}%</span>
    </div>
  );
};

const MiniBars: React.FC<{ color: string; heights: number[] }> = ({ color, heights }) => (
  <div className="mt-4 flex items-end gap-1.5" aria-hidden="true">
    {heights.map((h, i) => (
      <span
        key={i}
        className="w-2 rounded-full"
        style={{ height: `${h}px`, backgroundColor: color, opacity: 0.45 + i * 0.1 }}
      />
    ))}
  </div>
);

interface AssessedCard {
  name: string;
  value: string;
  pct: number;
  tone: "volt" | "amber";
  icon: LucideIcon;
  badge?: string;
  bars?: number[];
}

const ASSESSED: AssessedCard[] = [
  {
    name: "Protein",
    value: "≥ 68 g",
    pct: 96,
    tone: "volt",
    icon: Droplet,
    bars: [12, 16, 20, 22, 18, 24],
  },
  {
    name: "Calcium",
    value: "≥ 410 mg",
    pct: 84,
    tone: "volt",
    icon: Bone,
    bars: [10, 14, 18, 16, 22, 20],
  },
  {
    name: "Iron",
    value: "≥ 9.4 mg",
    pct: 78,
    tone: "amber",
    icon: Droplet,
    badge: "Insufficient data",
  },
];

const NON_ASSESSABLE = [
  { name: "Vitamin B12", badge: "B12" },
  { name: "Vitamin D", icon: Sun },
];

const DAYS = [
  { day: "Mon", done: true },
  { day: "Tue", done: true },
  { day: "Wed", done: true },
  { day: "Thu", done: true },
  { day: "Fri", done: true },
  { day: "Sat", done: false },
  { day: "Sun", done: false },
];

export const NutritionView: React.FC = () => (
  <div className="space-y-5">
    <div>
      <div className="flex items-center gap-3">
        <span className="h-8 w-1 rounded-full bg-volt" aria-hidden="true" />
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
          Logged intake with <span className="text-volt">honest coverage</span>
        </h1>
      </div>
      <div className="mt-3 inline-flex flex-wrap items-center gap-2 rounded-full border border-white/10 bg-[#111917] px-3.5 py-1.5 text-xs text-ink-muted">
        <Calendar className="h-3.5 w-3.5 text-ink" />
        <span className="font-medium text-ink">5 of 7 days complete</span>
        <span>· Incomplete days are never counted as zero</span>
        <span className="rounded-full bg-volt/15 px-2 py-0.5 text-[10px] font-medium text-volt">
          Synthetic preview (Day 2 API)
        </span>
      </div>
    </div>

    {/* 5-column nutrient honesty grid */}
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {ASSESSED.map((c) => {
        const Icon = c.icon;
        const isAmber = c.tone === "amber";
        return (
          <div
            key={c.name}
            className={`flex flex-col justify-between rounded-2xl p-4 ${
              isAmber ? "ripple-card-amber" : "ripple-card-volt"
            }`}
          >
            <div>
              <Icon className={`mb-2 h-5 w-5 ${isAmber ? "text-amber" : "text-volt"}`} />
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-ink">{c.name}</p>
                  <p className="mt-0.5 text-xl font-bold text-ink tabular-nums">{c.value}</p>
                </div>
                <RadialRing
                  pct={c.pct}
                  color={isAmber ? "#F5B041" : "#C6F94A"}
                  trackColor="rgba(255,255,255,0.12)"
                />
              </div>
            </div>

            {c.badge ? (
              <div className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-amber/35 bg-amber/10 px-2.5 py-1.5 text-xs font-medium text-amber">
                <Info className="h-3.5 w-3.5 shrink-0" />
                <span>{c.badge}</span>
              </div>
            ) : (
              c.bars && <MiniBars color="#C6F94A" heights={c.bars} />
            )}
          </div>
        );
      })}

      {NON_ASSESSABLE.map((item) => (
        <div key={item.name} className="ripple-card-muted flex flex-col justify-between rounded-2xl p-4">
          <div>
            {item.badge ? (
              <span className="mb-2 inline-flex h-6 items-center rounded border border-white/25 px-1.5 text-[10px] font-bold text-ink">
                {item.badge}
              </span>
            ) : (
              <Sun className="mb-2 h-5 w-5 text-ink" />
            )}
            <p className="text-sm font-semibold text-ink">{item.name}</p>
          </div>
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-white/10 bg-[#0D1314] p-2.5 text-xs leading-snug text-ink-muted">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" />
            <span>Not assessable from food logs</span>
          </div>
        </div>
      ))}
    </div>

    {/* 7-day completeness strip */}
    <div className="ripple-card flex flex-col gap-4 rounded-2xl p-4 sm:flex-row sm:items-center sm:p-5">
      <div className="flex shrink-0 items-center gap-2.5">
        <Calendar className="h-5 w-5 text-ink" />
        <h2 className="text-sm font-semibold text-ink">7-Day Completeness</h2>
      </div>
      <div className="grid flex-1 grid-cols-4 gap-2.5 sm:grid-cols-7">
        {DAYS.map((d) => (
          <div
            key={d.day}
            className={`flex flex-col items-center gap-2 rounded-xl border py-3 ${
              d.done
                ? "border-volt/35 bg-[#122017]"
                : "border-white/10 bg-[#0E1415]"
            }`}
          >
            <span className="text-xs font-medium text-ink">{d.day}</span>
            {d.done ? (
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
      <span>Describes recorded food logs, not blood levels or a medical diagnosis.</span>
    </div>
  </div>
);
