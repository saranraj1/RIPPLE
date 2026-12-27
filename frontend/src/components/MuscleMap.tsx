import React, { useId, useState } from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import type { MuscleStateResponse, MuscleStatusKey } from "../types/api";

interface Props {
  data: MuscleStateResponse | null;
  compact?: boolean;
  busy?: boolean;
  onFlagPain?: (region: string) => Promise<void>;
  onClearPain?: () => Promise<void>;
}

const STATE_LEGEND_SWATCH: Record<MuscleStatusKey, string> = {
  pain: "#E56F65",
  sore: "#E89A3C",
  targeted: "linear-gradient(180deg, #F4B860 0%, #D9822B 100%)",
  recent: "rgba(132, 186, 110, 0.58)",
  ready: "#1B1B18",
};

const STATE_STROKE: Record<MuscleStatusKey, string> = {
  pain: "#F09088",
  sore: "#F2B66A",
  targeted: "#F6C97E",
  recent: "#84BA6E",
  ready: "#2F2F29",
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

// Shared full-body athletic silhouette (centerline x=100, viewBox="0 0 200 420")
const BODY_SILHOUETTE_PATH =
  "M100 18 " +
  "C111 18 118 27 118 39 C118 48 113 56 109 60 " +
  "L110 70 C119 74 134 79 144 86 C152 92 155 102 156 114 " +
  "L162 158 L169 202 C170 209 174 218 173 226 C172 232 167 235 164 233 " +
  "C161 231 160 223 159 214 L155 204 L146 164 L138 122 " +
  "L133 136 L128 182 C128 194 131 206 131 218 " +
  "C131 236 133 262 129 286 L124 316 C126 336 127 354 121 378 " +
  "L121 392 C125 397 126 402 119 404 L109 404 C106 401 107 394 109 388 " +
  "L108 360 L105 316 L104 282 L100 242 L96 282 L95 316 L92 360 L91 388 " +
  "C93 394 94 401 91 404 L81 404 C74 402 75 397 79 392 L79 378 " +
  "C73 354 74 336 76 316 L71 286 C67 262 69 236 69 218 " +
  "C69 206 72 194 72 182 L67 136 L62 122 L54 164 L45 204 " +
  "L41 214 C40 223 39 231 36 233 C33 235 28 232 27 226 " +
  "C26 218 30 209 31 202 L38 158 L44 114 C45 102 48 92 56 86 " +
  "C66 79 81 74 90 70 L91 60 C87 56 82 48 82 39 C82 27 89 18 100 18 Z";

export const MuscleMap: React.FC<Props> = ({
  data,
  compact = false,
  busy = false,
  onFlagPain,
  onClearPain,
}) => {
  const [selected, setSelected] = useState<string | null>(null);
  const uid = useId().replace(/:/g, "");

  const gradTargeted = `mm-targeted-${uid}`;
  const gradSore = `mm-sore-${uid}`;
  const gradPain = `mm-pain-${uid}`;
  const gradRecent = `mm-recent-${uid}`;
  const gradReady = `mm-ready-${uid}`;
  const glowAmber = `mm-glow-amber-${uid}`;
  const glowPain = `mm-glow-pain-${uid}`;

  const getState = (muscleKey: string): { state: MuscleStatusKey; reason: string } => {
    const entry = data?.muscles?.[muscleKey];
    if (entry) return entry;
    if (muscleKey === "quads" || muscleKey === "hamstrings") {
      return data?.muscles?.legs ?? { state: "ready", reason: "Ready" };
    }
    return { state: "ready", reason: "Ready / no active flags" };
  };

  const fillFor = (state: MuscleStatusKey) => {
    if (state === "targeted") return `url(#${gradTargeted})`;
    if (state === "sore") return `url(#${gradSore})`;
    if (state === "pain") return `url(#${gradPain})`;
    if (state === "recent") return `url(#${gradRecent})`;
    return `url(#${gradReady})`;
  };

  const filterFor = (state: MuscleStatusKey) => {
    if (state === "pain") return `url(#${glowPain})`;
    if (state === "targeted" || state === "sore") return `url(#${glowAmber})`;
    return undefined;
  };

  const regionProps = (muscleKey: string) => {
    const info = getState(muscleKey);
    const isSelected = selected === muscleKey;
    return {
      fill: fillFor(info.state),
      stroke: isSelected ? "#FAF7F2" : STATE_STROKE[info.state],
      strokeWidth: isSelected ? 2 : info.state === "ready" ? 0.9 : 1.15,
      strokeLinejoin: "round" as const,
      filter: filterFor(info.state),
      role: compact ? undefined : "button",
      tabIndex: compact ? undefined : 0,
      "aria-label": `${MUSCLE_LABEL[muscleKey] ?? muscleKey}: ${STATE_LABEL[info.state]}`,
      className: compact
        ? "transition-all duration-200"
        : "cursor-pointer transition-all duration-150 hover:brightness-125 hover:stroke-[#FAF7F2]/80 focus:outline-none focus-visible:stroke-[#FAF7F2] focus-visible:stroke-[2.2]",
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

  const renderDefs = () => (
    <defs>
      <linearGradient id={gradTargeted} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="#F4B860" stopOpacity="0.96" />
        <stop offset="100%" stopColor="#D9822B" stopOpacity="0.88" />
      </linearGradient>
      <linearGradient id={gradSore} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="#F0AC55" stopOpacity="0.88" />
        <stop offset="100%" stopColor="#C87522" stopOpacity="0.82" />
      </linearGradient>
      <linearGradient id={gradPain} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="#EC8279" stopOpacity="0.95" />
        <stop offset="100%" stopColor="#C95249" stopOpacity="0.88" />
      </linearGradient>
      <linearGradient id={gradRecent} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="#84BA6E" stopOpacity="0.62" />
        <stop offset="100%" stopColor="#5E8F4B" stopOpacity="0.48" />
      </linearGradient>
      <linearGradient id={gradReady} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="#22221E" />
        <stop offset="100%" stopColor="#181815" />
      </linearGradient>
      <filter id={glowAmber} x="-22%" y="-22%" width="144%" height="144%">
        <feDropShadow dx="0" dy="0" stdDeviation="2.6" floodColor="#E89A3C" floodOpacity="0.34" />
      </filter>
      <filter id={glowPain} x="-28%" y="-28%" width="156%" height="156%">
        <feDropShadow dx="0" dy="0" stdDeviation="3.4" floodColor="#E56F65" floodOpacity="0.52" />
      </filter>
    </defs>
  );

  const svgHeight = compact ? 156 : 292;
  const activeInfo = selected ? getState(selected) : null;

  return (
    <div className={`flex flex-col ${compact ? "gap-2" : "gap-3.5"}`}>
      <div className={`grid grid-cols-2 ${compact ? "gap-2" : "gap-3 sm:gap-4"}`}>
        {/* FRONT VIEW */}
        <div className="flex flex-col items-center rounded-xl bg-canvas px-2 py-3 sm:py-4">
          <svg
            viewBox="0 0 200 420"
            height={svgHeight}
            className="w-auto select-none"
            role="img"
            aria-label="Front body muscle map"
          >
            {renderDefs()}

            {/* Full figure silhouette base */}
            <path
              d={BODY_SILHOUETTE_PATH}
              fill="#141412"
              stroke="#262622"
              strokeWidth="1.2"
              strokeLinejoin="round"
            />
            {/* Subtle collar / facial contour line */}
            <path d="M88 73 Q100 81 112 73" fill="none" stroke="#262622" strokeWidth="1" />

            {/* Shoulders (Deltoids L / R) */}
            <path
              d="M66 82 C54 84 46 93 45 107 C46 116 53 121 61 119 C66 111 68 96 66 82 Z"
              {...regionProps("shoulders")}
            />
            <path
              d="M134 82 C146 84 154 93 155 107 C154 116 147 121 139 119 C134 111 132 96 134 82 Z"
              {...regionProps("shoulders")}
            />

            {/* Chest (Split L / R Pecs) */}
            <path
              d="M98 86 L72 86 C68 96 68 112 74 123 C81 128 91 127 98 124 Z"
              {...regionProps("chest")}
            />
            <path
              d="M102 86 L128 86 C132 96 132 112 126 123 C119 128 109 127 102 124 Z"
              {...regionProps("chest")}
            />

            {/* Core (Tapered Abs) */}
            <path
              d="M80 129 L120 129 L118 193 C113 198 87 198 82 193 Z"
              {...regionProps("core")}
            />
            <path
              d="M100 132 L100 194 M84 148 Q100 151 116 148 M85 166 Q100 169 115 166 M86 182 Q100 185 114 182"
              fill="none"
              stroke="#0C0C0B"
              strokeOpacity="0.45"
              strokeWidth="1"
              pointerEvents="none"
            />

            {/* Biceps (L / R) */}
            <path
              d="M47 118 C43 130 42 146 46 158 C51 160 57 156 60 148 C62 136 62 124 58 118 Z"
              {...regionProps("biceps")}
            />
            <path
              d="M153 118 C157 130 158 146 154 158 C149 160 143 156 140 148 C138 136 138 124 142 118 Z"
              {...regionProps("biceps")}
            />

            {/* Forearms (L / R) */}
            <path
              d="M44 162 L35 204 C38 208 44 208 47 203 L57 162 Z"
              {...regionProps("forearms")}
            />
            <path
              d="M156 162 L165 204 C162 208 156 208 153 203 L143 162 Z"
              {...regionProps("forearms")}
            />

            {/* Quads (Teardrop L / R) */}
            <path
              d="M73 210 C82 208 92 213 96 226 L94 282 C91 298 83 305 78 296 C72 280 69 240 73 210 Z"
              {...regionProps("quads")}
            />
            <path
              d="M127 210 C118 208 108 213 104 226 L106 282 C109 298 117 305 122 296 C128 280 131 240 127 210 Z"
              {...regionProps("quads")}
            />

            {/* Calves (Front lower leg flare L / R) */}
            <path
              d="M79 316 C75 330 75 348 81 368 C83 374 88 374 90 366 C93 346 93 330 91 316 Z"
              {...regionProps("calves")}
            />
            <path
              d="M121 316 C125 330 125 348 119 368 C117 374 112 374 110 366 C107 346 107 330 109 316 Z"
              {...regionProps("calves")}
            />
          </svg>
          <span className="mt-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
            Front
          </span>
        </div>

        {/* BACK VIEW */}
        <div className="flex flex-col items-center rounded-xl bg-canvas px-2 py-3 sm:py-4">
          <svg
            viewBox="0 0 200 420"
            height={svgHeight}
            className="w-auto select-none"
            role="img"
            aria-label="Back body muscle map"
          >
            {renderDefs()}

            {/* Full figure silhouette base */}
            <path
              d={BODY_SILHOUETTE_PATH}
              fill="#141412"
              stroke="#262622"
              strokeWidth="1.2"
              strokeLinejoin="round"
            />

            {/* Rear Delts (L / R) */}
            <path
              d="M66 82 C54 84 46 93 45 107 C46 116 53 121 61 119 C66 111 68 96 66 82 Z"
              {...regionProps("rear_delt")}
            />
            <path
              d="M134 82 C146 84 154 93 155 107 C154 116 147 121 139 119 C134 111 132 96 134 82 Z"
              {...regionProps("rear_delt")}
            />

            {/* Back (Traps + Lats V-Taper + Lower Back) */}
            <path
              d="M90 71 L110 71 L130 87 C134 104 130 128 122 152 L117 188 C109 194 91 194 83 188 L78 152 C70 128 66 104 70 87 Z"
              {...regionProps("back")}
            />
            <path
              d="M100 74 L100 189 M76 110 Q100 124 124 110 M82 146 Q100 156 118 146"
              fill="none"
              stroke="#0C0C0B"
              strokeOpacity="0.4"
              strokeWidth="1"
              pointerEvents="none"
            />

            {/* Triceps (L / R) */}
            <path
              d="M47 118 C43 130 42 146 46 158 C51 160 57 156 60 148 C62 136 62 124 58 118 Z"
              {...regionProps("triceps")}
            />
            <path
              d="M153 118 C157 130 158 146 154 158 C149 160 143 156 140 148 C138 136 138 124 142 118 Z"
              {...regionProps("triceps")}
            />

            {/* Forearms (L / R) */}
            <path
              d="M44 162 L35 204 C38 208 44 208 47 203 L57 162 Z"
              {...regionProps("forearms")}
            />
            <path
              d="M156 162 L165 204 C162 208 156 208 153 203 L143 162 Z"
              {...regionProps("forearms")}
            />

            {/* Glutes (L / R) */}
            <path
              d="M99 194 L77 194 C71 206 72 226 82 232 C90 236 97 232 99 224 Z"
              {...regionProps("glutes")}
            />
            <path
              d="M101 194 L123 194 C129 206 128 226 118 232 C110 236 103 232 101 224 Z"
              {...regionProps("glutes")}
            />

            {/* Hamstrings (L / R) */}
            <path
              d="M75 234 C82 238 92 238 96 234 L94 294 C91 304 82 304 79 294 C74 274 72 252 75 234 Z"
              {...regionProps("hamstrings")}
            />
            <path
              d="M125 234 C118 238 108 238 104 234 L106 294 C109 304 118 304 121 294 C126 274 128 252 125 234 Z"
              {...regionProps("hamstrings")}
            />

            {/* Calves (Diamond gastrocnemius L / R) */}
            <path
              d="M79 314 C73 328 74 348 80 370 C82 376 88 376 90 368 C94 346 94 328 91 314 Z"
              {...regionProps("calves")}
            />
            <path
              d="M121 314 C127 328 126 348 120 370 C118 376 112 376 110 368 C106 346 106 328 109 314 Z"
              {...regionProps("calves")}
            />
          </svg>
          <span className="mt-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
            Back
          </span>
        </div>
      </div>

      {/* Synced editorial legend */}
      <div className="flex flex-wrap items-center justify-center gap-x-3.5 gap-y-1.5 text-[10px] text-ink-muted">
        {(["pain", "sore", "targeted", "recent", "ready"] as MuscleStatusKey[]).map((key) => (
          <span key={key} className="inline-flex items-center gap-1.5">
            <span
              className="h-2 w-2 rounded-sm"
              style={{
                background: STATE_LEGEND_SWATCH[key],
                border: key === "ready" ? "1px solid #2F2F29" : undefined,
              }}
              aria-hidden="true"
            />
            {STATE_LABEL[key]}
          </span>
        ))}
      </div>

      {/* Interactive inspector & quick pain toggle (Train tab only) */}
      {!compact && selected && activeInfo && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-inner px-3.5 py-2.5 text-xs">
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
                    ? "bg-ember/20 text-ember"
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
