import React, { useState } from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import type { MuscleStateResponse, MuscleStatusKey } from "../types/api";

interface Props {
  data: MuscleStateResponse | null;
  compact?: boolean;
  busy?: boolean;
  onFlagPain?: (region: string) => Promise<void>;
  onClearPain?: () => Promise<void>;
}

const STATE_FILL: Record<MuscleStatusKey, string> = {
  pain: "#E56F65",
  sore: "#E89A3C",
  targeted: "#FAF7F2",
  recent: "rgba(132, 186, 110, 0.5)",
  ready: "#2A2A26",
};

const STATE_LABEL: Record<MuscleStatusKey, string> = {
  pain: "Pain / Excluded",
  sore: "Sore / Fatigued",
  targeted: "Targeted today",
  recent: "Trained <72h",
  ready: "Ready",
};

const MUSCLE_LABEL: Record<string, string> = {
  chest: "Chest",
  back: "Back",
  shoulders: "Shoulders",
  rear_delt: "Rear delts",
  biceps: "Biceps",
  triceps: "Triceps",
  forearms: "Forearms",
  core: "Core",
  glutes: "Glutes",
  quads: "Quads",
  hamstrings: "Hamstrings",
  legs: "Legs",
  calves: "Calves",
};

const MUSCLE_TO_FLAG_REGION: Record<string, string> = {
  shoulders: "shoulder",
  rear_delt: "shoulder",
  quads: "knee",
  hamstrings: "hamstring",
  legs: "knee",
  calves: "calf",
  back: "lower_back",
  forearms: "wrist",
  chest: "chest",
  biceps: "elbow",
  triceps: "elbow",
  glutes: "hip",
  core: "core",
};

export const MuscleMap: React.FC<Props> = ({
  data,
  compact = false,
  busy = false,
  onFlagPain,
  onClearPain,
}) => {
  const [selected, setSelected] = useState<string | null>(null);

  const getState = (muscleKey: string): { state: MuscleStatusKey; reason: string } => {
    const entry = data?.muscles?.[muscleKey];
    if (entry) return entry;
    if (muscleKey === "quads" || muscleKey === "hamstrings") {
      return data?.muscles?.legs ?? { state: "ready", reason: "Ready" };
    }
    return { state: "ready", reason: "Ready / no active flags" };
  };

  const regionProps = (muscleKey: string) => {
    const info = getState(muscleKey);
    const isSelected = selected === muscleKey;
    return {
      fill: STATE_FILL[info.state],
      stroke: isSelected ? "#FAF7F2" : "#0C0C0B",
      strokeWidth: isSelected ? 2 : 1.2,
      role: compact ? undefined : "button",
      tabIndex: compact ? undefined : 0,
      "aria-label": `${MUSCLE_LABEL[muscleKey] ?? muscleKey}: ${STATE_LABEL[info.state]}`,
      className: compact ? "transition-colors duration-200" : "cursor-pointer transition-opacity duration-150 hover:opacity-85 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-400",
      onClick: compact ? undefined : () => setSelected((cur) => (cur === muscleKey ? null : muscleKey)),
      onKeyDown: compact
        ? undefined
        : (e: React.KeyboardEvent<SVGElement>) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              setSelected((cur) => (cur === muscleKey ? null : muscleKey));
            }
          },
    };
  };

  const svgHeight = compact ? 132 : 230;
  const activeInfo = selected ? getState(selected) : null;

  return (
    <div className={`flex flex-col ${compact ? "gap-2" : "gap-4"}`}>
      <div className={`grid grid-cols-2 ${compact ? "gap-2" : "gap-4 sm:gap-6"}`}>
        {/* FRONT VIEW */}
        <div className="flex flex-col items-center rounded-md bg-canvas px-2 py-2.5">
          <svg
            viewBox="0 0 120 210"
            height={svgHeight}
            className="w-auto select-none"
            role="img"
            aria-label="Front body muscle map"
          >
            {/* Head & neck silhouette */}
            <circle cx="60" cy="18" r="11" fill="#1F1F1C" stroke="#363631" strokeWidth="1" />
            <rect x="55" y="29" width="10" height="8" rx="3" fill="#1F1F1C" />
            {/* Shoulders */}
            <ellipse cx="36" cy="46" rx="9" ry="7" {...regionProps("shoulders")} />
            <ellipse cx="84" cy="46" rx="9" ry="7" {...regionProps("shoulders")} />
            {/* Chest */}
            <path d="M43 40 H77 L75 64 H45 Z" {...regionProps("chest")} />
            {/* Core / Abs */}
            <rect x="47" y="66" width="26" height="36" rx="5" {...regionProps("core")} />
            {/* Biceps */}
            <rect x="26" y="54" width="10" height="24" rx="5" {...regionProps("biceps")} />
            <rect x="84" y="54" width="10" height="24" rx="5" {...regionProps("biceps")} />
            {/* Forearms */}
            <rect x="21" y="80" width="9" height="26" rx="4.5" {...regionProps("forearms")} />
            <rect x="90" y="80" width="9" height="26" rx="4.5" {...regionProps("forearms")} />
            {/* Hip / pelvis base */}
            <path d="M45 104 H75 L73 116 H47 Z" fill="#1F1F1C" />
            {/* Quads */}
            <rect x="44" y="116" width="14" height="40" rx="6" {...regionProps("quads")} />
            <rect x="62" y="116" width="14" height="40" rx="6" {...regionProps("quads")} />
            {/* Calves (front tibia) */}
            <rect x="45" y="159" width="12" height="36" rx="5" {...regionProps("calves")} />
            <rect x="63" y="159" width="12" height="36" rx="5" {...regionProps("calves")} />
          </svg>
          <span className="mt-1 text-[10px] font-medium uppercase tracking-wider text-ink-muted">
            Front
          </span>
        </div>

        {/* BACK VIEW */}
        <div className="flex flex-col items-center rounded-md bg-canvas px-2 py-2.5">
          <svg
            viewBox="0 0 120 210"
            height={svgHeight}
            className="w-auto select-none"
            role="img"
            aria-label="Back body muscle map"
          >
            {/* Head & neck silhouette */}
            <circle cx="60" cy="18" r="11" fill="#1F1F1C" stroke="#363631" strokeWidth="1" />
            <rect x="55" y="29" width="10" height="8" rx="3" fill="#1F1F1C" />
            {/* Rear Delts */}
            <ellipse cx="36" cy="46" rx="9" ry="7" {...regionProps("rear_delt")} />
            <ellipse cx="84" cy="46" rx="9" ry="7" {...regionProps("rear_delt")} />
            {/* Upper/Mid Back */}
            <path d="M43 40 H77 L73 94 H47 Z" {...regionProps("back")} />
            {/* Triceps */}
            <rect x="26" y="54" width="10" height="24" rx="5" {...regionProps("triceps")} />
            <rect x="84" y="54" width="10" height="24" rx="5" {...regionProps("triceps")} />
            {/* Forearms */}
            <rect x="21" y="80" width="9" height="26" rx="4.5" {...regionProps("forearms")} />
            <rect x="90" y="80" width="9" height="26" rx="4.5" {...regionProps("forearms")} />
            {/* Glutes */}
            <rect x="44" y="96" width="15" height="20" rx="7" {...regionProps("glutes")} />
            <rect x="61" y="96" width="15" height="20" rx="7" {...regionProps("glutes")} />
            {/* Hamstrings */}
            <rect x="44" y="118" width="14" height="38" rx="6" {...regionProps("hamstrings")} />
            <rect x="62" y="118" width="14" height="38" rx="6" {...regionProps("hamstrings")} />
            {/* Calves */}
            <rect x="45" y="159" width="12" height="36" rx="5" {...regionProps("calves")} />
            <rect x="63" y="159" width="12" height="36" rx="5" {...regionProps("calves")} />
          </svg>
          <span className="mt-1 text-[10px] font-medium uppercase tracking-wider text-ink-muted">
            Back
          </span>
        </div>
      </div>

      {/* Compact legend */}
      <div className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 text-[10px] text-ink-muted">
        {(["pain", "sore", "targeted", "recent", "ready"] as MuscleStatusKey[]).map((key) => (
          <span key={key} className="inline-flex items-center gap-1.5">
            <span
              className="h-2 w-2 rounded-sm"
              style={{ backgroundColor: STATE_FILL[key] }}
              aria-hidden="true"
            />
            {STATE_LABEL[key]}
          </span>
        ))}
      </div>

      {/* Interactive inspector & quick pain toggle (Train tab only) */}
      {!compact && selected && activeInfo && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-surface-inner px-3.5 py-2.5 text-xs">
          <div className="min-w-0">
            <p className="font-semibold text-ink">
              {MUSCLE_LABEL[selected] ?? selected}{" "}
              <span
                className={`ml-1.5 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                  activeInfo.state === "pain"
                    ? "bg-danger/20 text-danger"
                    : activeInfo.state === "sore"
                    ? "bg-ember/20 text-ember"
                    : activeInfo.state === "targeted"
                    ? "bg-ink/15 text-ink"
                    : activeInfo.state === "recent"
                    ? "bg-sage-soft text-sage"
                    : "bg-canvas text-ink-muted"
                }`}
              >
                {STATE_LABEL[activeInfo.state]}
              </span>
            </p>
            <p className="mt-0.5 text-[11px] text-ink-muted">{activeInfo.reason}</p>
          </div>

          <div className="flex shrink-0 gap-2">
            {activeInfo.state === "pain" && onClearPain ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void onClearPain()}
                className="inline-flex min-h-[32px] items-center gap-1.5 rounded-md bg-sage-soft px-3 text-[11px] font-semibold text-sage transition hover:bg-sage/25 disabled:opacity-40"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Clear pain
              </button>
            ) : (
              onFlagPain && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void onFlagPain(MUSCLE_TO_FLAG_REGION[selected] ?? selected)}
                  className="inline-flex min-h-[32px] items-center gap-1.5 rounded-md bg-danger/15 px-3 text-[11px] font-semibold text-danger transition hover:bg-danger/25 disabled:opacity-40"
                >
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Flag pain (R8)
                </button>
              )
            )}
          </div>
        </div>
      )}
      {!compact && !selected && (
        <p className="text-center text-[11px] text-ink-muted">
          Tap any muscle to inspect status or toggle a pain flag — or just say &ldquo;right shoulder hurts&rdquo; by voice.
        </p>
      )}
    </div>
  );
};
