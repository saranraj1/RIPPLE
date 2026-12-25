import React from "react";

interface Props {
  exerciseId?: string;
  pattern: string;
  size?: "sm" | "md" | "lg";
  fillContainer?: boolean;
}

/**
 * Lightweight, offline-ready animated SVG movement previews matching Forest-Obsidian Editorial.
 * Checks exerciseId FIRST so safety alternatives (e.g. R8 landmine_press) never show a
 * misleading overhead-press glyph. Uses GPU transforms and honors prefers-reduced-motion.
 */
export const ExerciseMotion: React.FC<Props> = ({
  exerciseId,
  pattern,
  size = "md",
  fillContainer = false,
}) => {
  const cls = fillContainer
    ? "h-full w-full p-1"
    : size === "sm"
    ? "h-10 w-10"
    : size === "lg"
    ? "h-40 w-full max-w-[260px]"
    : "h-16 w-full";
  const boxCls = fillContainer
    ? "flex h-full w-full items-center justify-center rounded-lg border border-hairline bg-[#08110D]"
    : size === "sm"
    ? "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-hairline bg-[#08110D]"
    : size === "lg"
    ? "flex h-52 w-full items-center justify-center rounded-2xl border border-hairline bg-[#08110D]"
    : "flex h-20 w-full items-center justify-center rounded-xl border border-hairline bg-[#08110D]";

  const renderByExerciseId = () => {
    switch (exerciseId) {
      case "landmine_press":
        // Angled ~45° upward arc from anchored base — clearly NOT vertical overhead
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="45" x2="56" y2="45" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="14" cy="43" r="3" fill="rgba(234,216,183,0.45)" />
            <circle cx="38" cy="19" r="3.6" fill="#EAD8B7" />
            <line x1="38" y1="23" x2="38" y2="38" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <line x1="38" y1="38" x2="34" y2="45" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="38" y1="38" x2="43" y2="45" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-landmine">
              <line x1="14" y1="43" x2="35" y2="23" stroke="#8AB870" strokeWidth="3" strokeLinecap="round" />
              <circle cx="35" cy="23" r="3.2" fill="#8AB870" />
            </g>
          </svg>
        );
      case "lateral_raise":
        // Arms abducting out to the sides (shoulder height, NOT overhead barbell)
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="46" x2="52" y2="46" stroke="rgba(234,216,183,0.2)" strokeWidth="2" strokeLinecap="round" />
            <circle cx="32" cy="16" r="4" fill="#EAD8B7" />
            <line x1="32" y1="20" x2="32" y2="36" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <line x1="32" y1="36" x2="27" y2="45" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="32" y1="36" x2="37" y2="45" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-lat-left">
              <line x1="30" y1="22" x2="17" y2="31" stroke="#8AB870" strokeWidth="2.8" strokeLinecap="round" />
              <circle cx="16" cy="32" r="2.8" fill="#8AB870" />
            </g>
            <g className="ex-anim-lat-right">
              <line x1="34" y1="22" x2="47" y2="31" stroke="#8AB870" strokeWidth="2.8" strokeLinecap="round" />
              <circle cx="48" cy="32" r="2.8" fill="#8AB870" />
            </g>
          </svg>
        );
      case "plank":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="40" x2="56" y2="40" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-breathe">
              <circle cx="46" cy="24" r="3.8" fill="#EAD8B7" />
              <line x1="15" y1="32" x2="43" y2="27" stroke="#8AB870" strokeWidth="3.2" strokeLinecap="round" />
              <line x1="41" y1="28" x2="41" y2="39" stroke="#EAD8B7" strokeWidth="2.6" strokeLinecap="round" />
              <line x1="41" y1="39" x2="47" y2="39" stroke="#EAD8B7" strokeWidth="2.6" strokeLinecap="round" />
              <line x1="15" y1="32" x2="14" y2="39" stroke="rgba(234,216,183,0.55)" strokeWidth="2.5" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "bird_dog":
      case "dead_bug":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="42" x2="56" y2="42" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="43" cy="25" r="3.6" fill="#EAD8B7" />
            <line x1="22" y1="29" x2="40" y2="27" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <line x1="37" y1="28" x2="37" y2="41" stroke="rgba(234,216,183,0.45)" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="23" y1="29" x2="23" y2="41" stroke="rgba(234,216,183,0.45)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-extend-right">
              <line x1="40" y1="27" x2="53" y2="25" stroke="#8AB870" strokeWidth="2.8" strokeLinecap="round" />
            </g>
            <g className="ex-anim-extend-left">
              <line x1="22" y1="29" x2="9" y2="27" stroke="#8AB870" strokeWidth="2.8" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "farmer_carry":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="45" x2="56" y2="45" stroke="rgba(234,216,183,0.2)" strokeWidth="2" strokeLinecap="round" />
            <g className="ex-anim-walk">
              <circle cx="32" cy="14" r="3.8" fill="#EAD8B7" />
              <line x1="32" y1="18" x2="32" y2="33" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
              <line x1="26" y1="20" x2="24" y2="34" stroke="#8AB870" strokeWidth="2.4" strokeLinecap="round" />
              <rect x="21" y="34" width="6" height="4" rx="1" fill="#8AB870" />
              <line x1="38" y1="20" x2="40" y2="34" stroke="#8AB870" strokeWidth="2.4" strokeLinecap="round" />
              <rect x="37" y="34" width="6" height="4" rx="1" fill="#8AB870" />
              <line x1="32" y1="33" x2="27" y2="44" stroke="rgba(234,216,183,0.55)" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="32" y1="33" x2="37" y2="44" stroke="rgba(234,216,183,0.55)" strokeWidth="2.5" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "glute_bridge":
      case "single_leg_glute_bridge":
      case "seated_hip_thrust":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="42" x2="56" y2="42" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="15" cy="37" r="3.5" fill="#EAD8B7" />
            <g className="ex-anim-bridge">
              <line x1="18" y1="39" x2="34" y2="31" stroke="#8AB870" strokeWidth="3.2" strokeLinecap="round" />
              <line x1="34" y1="31" x2="46" y2="31" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            </g>
            <line x1="46" y1="31" x2="48" y2="41" stroke="rgba(234,216,183,0.55)" strokeWidth="2.6" strokeLinecap="round" />
          </svg>
        );
      case "band_pull_apart":
        // Isometric Wall W-Hold — back flat to wall, elbows tucked in W shape
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="14" y1="10" x2="14" y2="46" stroke="rgba(234,216,183,0.25)" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="32" cy="14" r="3.8" fill="#EAD8B7" />
            <line x1="32" y1="18" x2="32" y2="36" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-breathe">
              <path
                d="M19 18 L24 27 L32 22 L40 27 L45 18"
                fill="none"
                stroke="#8AB870"
                strokeWidth="2.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </g>
          </svg>
        );
      case "mobility_flow":
      case "thoracic_mobility":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="10" y1="45" x2="54" y2="45" stroke="rgba(234,216,183,0.2)" strokeWidth="2" strokeLinecap="round" />
            <circle cx="32" cy="16" r="3.8" fill="#EAD8B7" />
            <line x1="32" y1="20" x2="32" y2="36" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-hinge">
              <path d="M18 24 Q32 16 46 24" fill="none" stroke="#8AB870" strokeWidth="2.6" strokeLinecap="round" />
            </g>
            <line x1="32" y1="36" x2="26" y2="44" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="32" y1="36" x2="38" y2="44" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
          </svg>
        );
      default:
        return null;
    }
  };

  const renderByPattern = () => {
    switch (pattern) {
      case "horizontal_push":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="40" x2="56" y2="40" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-push">
              <circle cx="44" cy="24" r="4" fill="#8AB870" />
              <line x1="16" y1="30" x2="40" y2="27" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
              <line x1="36" y1="28" x2="36" y2="39" stroke="#8AB870" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="16" y1="30" x2="14" y2="39" stroke="rgba(234,216,183,0.45)" strokeWidth="2.5" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "horizontal_pull":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="12" x2="12" y2="42" stroke="rgba(234,216,183,0.22)" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="38" cy="18" r="4" fill="#EAD8B7" />
            <line x1="38" y1="22" x2="38" y2="36" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <line x1="38" y1="36" x2="48" y2="44" stroke="rgba(234,216,183,0.45)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-pull">
              <line x1="12" y1="27" x2="38" y2="27" stroke="#8AB870" strokeWidth="2.5" strokeLinecap="round" />
              <circle cx="24" cy="27" r="3" fill="#8AB870" />
            </g>
          </svg>
        );
      case "vertical_push":
      case "isolation_shoulder":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <circle cx="32" cy="22" r="4" fill="#EAD8B7" />
            <line x1="32" y1="26" x2="32" y2="42" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-vpush">
              <line x1="18" y1="20" x2="46" y2="20" stroke="#8AB870" strokeWidth="3" strokeLinecap="round" />
              <circle cx="16" cy="20" r="3" fill="#8AB870" />
              <circle cx="48" cy="20" r="3" fill="#8AB870" />
            </g>
          </svg>
        );
      case "vertical_pull":
      case "isolation_pull":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <circle cx="32" cy="28" r="4" fill="#EAD8B7" />
            <line x1="32" y1="32" x2="32" y2="44" stroke="#EAD8B7" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-vpull">
              <line x1="14" y1="16" x2="50" y2="16" stroke="#8AB870" strokeWidth="3" strokeLinecap="round" />
              <line x1="20" y1="16" x2="26" y2="28" stroke="#8AB870" strokeWidth="2" strokeLinecap="round" />
              <line x1="44" y1="16" x2="38" y2="28" stroke="#8AB870" strokeWidth="2" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "squat":
      case "isolation_leg":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="45" x2="52" y2="45" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-squat">
              <circle cx="32" cy="14" r="4" fill="#EAD8B7" />
              <line x1="32" y1="18" x2="32" y2="30" stroke="#8AB870" strokeWidth="3" strokeLinecap="round" />
              <path d="M24 41 L32 30 L40 41" fill="none" stroke="#EAD8B7" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
            </g>
          </svg>
        );
      case "hinge":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="45" x2="52" y2="45" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="32" y1="34" x2="32" y2="44" stroke="rgba(234,216,183,0.48)" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-hinge">
              <line x1="32" y1="34" x2="32" y2="16" stroke="#8AB870" strokeWidth="3.2" strokeLinecap="round" />
              <circle cx="32" cy="12" r="4" fill="#EAD8B7" />
            </g>
          </svg>
        );
      case "isolation_arm":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="28" y1="14" x2="28" y2="34" stroke="#EAD8B7" strokeWidth="3.2" strokeLinecap="round" />
            <circle cx="28" cy="34" r="2.5" fill="rgba(234,216,183,0.5)" />
            <g className="ex-anim-curl">
              <line x1="28" y1="34" x2="46" y2="34" stroke="#8AB870" strokeWidth="3.2" strokeLinecap="round" />
              <circle cx="48" cy="34" r="3.5" fill="#8AB870" />
            </g>
          </svg>
        );
      case "core":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="41" x2="56" y2="41" stroke="rgba(234,216,183,0.2)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-breathe">
              <circle cx="44" cy="25" r="3.8" fill="#EAD8B7" />
              <line x1="16" y1="32" x2="42" y2="28" stroke="#8AB870" strokeWidth="3" strokeLinecap="round" />
              <line x1="40" y1="29" x2="40" y2="40" stroke="#EAD8B7" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="16" y1="32" x2="15" y2="40" stroke="rgba(234,216,183,0.5)" strokeWidth="2.5" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "recovery":
      default:
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <g className="ex-anim-breathe">
              <circle cx="32" cy="18" r="3.8" fill="#EAD8B7" />
              <line x1="32" y1="22" x2="32" y2="36" stroke="#8AB870" strokeWidth="3" strokeLinecap="round" />
              <path d="M20 28 Q32 22 44 28" fill="none" stroke="#8AB870" strokeWidth="2.4" strokeLinecap="round" />
              <line x1="32" y1="36" x2="26" y2="45" stroke="rgba(234,216,183,0.5)" strokeWidth="2.4" strokeLinecap="round" />
              <line x1="32" y1="36" x2="38" y2="45" stroke="rgba(234,216,183,0.5)" strokeWidth="2.4" strokeLinecap="round" />
            </g>
          </svg>
        );
    }
  };

  return <div className={boxCls}>{renderByExerciseId() ?? renderByPattern()}</div>;
};
