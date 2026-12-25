import React from "react";

interface Props {
  pattern: string;
  size?: "sm" | "md";
}

/**
 * Lightweight, offline-ready animated SVG movement-pattern preview matching Obsidian + Volt.
 * Uses CSS keyframes (GPU transform only) and honors prefers-reduced-motion.
 */
export const ExerciseMotion: React.FC<Props> = ({ pattern, size = "md" }) => {
  const cls = size === "sm" ? "h-10 w-10" : "h-16 w-full";
  const boxCls =
    size === "sm"
      ? "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-[#0A100F]"
      : "flex h-20 w-full items-center justify-center rounded-xl border border-white/10 bg-[#0A100F]";

  const renderGlyph = () => {
    switch (pattern) {
      case "horizontal_push":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="8" y1="40" x2="56" y2="40" stroke="rgba(255,255,255,0.22)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-push">
              <circle cx="44" cy="24" r="4" fill="#C6F94A" />
              <line x1="16" y1="30" x2="40" y2="27" stroke="#E5F4EC" strokeWidth="3" strokeLinecap="round" />
              <line x1="36" y1="28" x2="36" y2="39" stroke="#C6F94A" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="16" y1="30" x2="14" y2="39" stroke="rgba(255,255,255,0.45)" strokeWidth="2.5" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "horizontal_pull":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="12" x2="12" y2="42" stroke="rgba(255,255,255,0.25)" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="38" cy="18" r="4" fill="#E5F4EC" />
            <line x1="38" y1="22" x2="38" y2="36" stroke="#E5F4EC" strokeWidth="3" strokeLinecap="round" />
            <line x1="38" y1="36" x2="48" y2="44" stroke="rgba(255,255,255,0.45)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-pull">
              <line x1="12" y1="27" x2="38" y2="27" stroke="#C6F94A" strokeWidth="2.5" strokeLinecap="round" />
              <circle cx="24" cy="27" r="3" fill="#C6F94A" />
            </g>
          </svg>
        );
      case "vertical_push":
      case "isolation_shoulder":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <circle cx="32" cy="22" r="4" fill="#E5F4EC" />
            <line x1="32" y1="26" x2="32" y2="42" stroke="#E5F4EC" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-vpush">
              <line x1="18" y1="20" x2="46" y2="20" stroke="#C6F94A" strokeWidth="3" strokeLinecap="round" />
              <circle cx="16" cy="20" r="3" fill="#C6F94A" />
              <circle cx="48" cy="20" r="3" fill="#C6F94A" />
            </g>
          </svg>
        );
      case "vertical_pull":
      case "isolation_pull":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <circle cx="32" cy="28" r="4" fill="#E5F4EC" />
            <line x1="32" y1="32" x2="32" y2="44" stroke="#E5F4EC" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-vpull">
              <line x1="14" y1="16" x2="50" y2="16" stroke="#C6F94A" strokeWidth="3" strokeLinecap="round" />
              <line x1="20" y1="16" x2="26" y2="28" stroke="#C6F94A" strokeWidth="2" strokeLinecap="round" />
              <line x1="44" y1="16" x2="38" y2="28" stroke="#C6F94A" strokeWidth="2" strokeLinecap="round" />
            </g>
          </svg>
        );
      case "squat":
      case "isolation_leg":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="45" x2="52" y2="45" stroke="rgba(255,255,255,0.22)" strokeWidth="2.5" strokeLinecap="round" />
            <g className="ex-anim-squat">
              <circle cx="32" cy="14" r="4" fill="#E5F4EC" />
              <line x1="32" y1="18" x2="32" y2="30" stroke="#C6F94A" strokeWidth="3" strokeLinecap="round" />
              <path d="M24 41 L32 30 L40 41" fill="none" stroke="#E5F4EC" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
            </g>
          </svg>
        );
      case "hinge":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="12" y1="45" x2="52" y2="45" stroke="rgba(255,255,255,0.22)" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="32" y1="34" x2="32" y2="44" stroke="rgba(255,255,255,0.5)" strokeWidth="3" strokeLinecap="round" />
            <g className="ex-anim-hinge">
              <line x1="32" y1="34" x2="32" y2="16" stroke="#C6F94A" strokeWidth="3.2" strokeLinecap="round" />
              <circle cx="32" cy="12" r="4" fill="#E5F4EC" />
            </g>
          </svg>
        );
      case "isolation_arm":
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <line x1="28" y1="14" x2="28" y2="34" stroke="#E5F4EC" strokeWidth="3.2" strokeLinecap="round" />
            <circle cx="28" cy="34" r="2.5" fill="rgba(255,255,255,0.5)" />
            <g className="ex-anim-curl">
              <line x1="28" y1="34" x2="46" y2="34" stroke="#C6F94A" strokeWidth="3.2" strokeLinecap="round" />
              <circle cx="48" cy="34" r="3.5" fill="#C6F94A" />
            </g>
          </svg>
        );
      default:
        // core / recovery
        return (
          <svg viewBox="0 0 64 52" className={cls} aria-hidden="true">
            <g className="ex-anim-pulse">
              <circle cx="32" cy="26" r="13" fill="none" stroke="#C6F94A" strokeWidth="2.5" strokeDasharray="6 4" />
              <circle cx="32" cy="26" r="5" fill="#C6F94A" />
            </g>
          </svg>
        );
    }
  };

  return <div className={boxCls}>{renderGlyph()}</div>;
};
