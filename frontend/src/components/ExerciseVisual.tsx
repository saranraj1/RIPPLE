import React, { useEffect, useState } from "react";
import { ExerciseMotion } from "./ExerciseMotion";
import manifestRaw from "../data/exerciseMediaManifest.json";

interface MediaEntry {
  frames: string[];
  source: string;
  sourceId: string;
  license: string;
}

const MEDIA_MANIFEST = manifestRaw as Record<string, MediaEntry>;

export function hasExercisePhotos(exerciseId?: string): boolean {
  if (!exerciseId) return false;
  const entry = MEDIA_MANIFEST[exerciseId];
  return Boolean(entry && entry.frames.length > 0);
}

export function getExerciseMediaMeta(exerciseId?: string): MediaEntry | null {
  if (!exerciseId) return null;
  return MEDIA_MANIFEST[exerciseId] ?? null;
}

interface Props {
  exerciseId: string;
  name: string;
  pattern?: string;
  size?: "sm" | "md" | "lg";
  /** When true, smoothly alternates between Start (0) and Peak (1) frames. */
  autoPlay?: boolean;
  /** Optional externally controlled frame (used in How-To Drawer). */
  activeFrame?: 0 | 1;
  /** Optional callback when internal autoPlay advances. */
  onFrameChange?: (frame: 0 | 1) => void;
  className?: string;
}

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || !window.matchMedia) return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * Hybrid exercise visual: renders bundled offline 2-frame pose photos
 * (free-exercise-db, Unlicense) with Forest-Obsidian dark tinting, and falls
 * back seamlessly to exercise-ID-aware ExerciseMotion SVGs.
 */
export const ExerciseVisual: React.FC<Props> = ({
  exerciseId,
  name,
  pattern = "recovery",
  size = "md",
  autoPlay = false,
  activeFrame,
  onFrameChange,
  className = "",
}) => {
  const entry = MEDIA_MANIFEST[exerciseId];
  const frames = entry?.frames ?? [];
  const [imgError, setImgError] = useState(false);
  const [internalFrame, setInternalFrame] = useState<0 | 1>(0);

  useEffect(() => {
    setImgError(false);
    setInternalFrame(0);
  }, [exerciseId]);

  useEffect(() => {
    if (!autoPlay || frames.length < 2 || imgError || prefersReducedMotion()) return;
    const t = window.setInterval(() => {
      setInternalFrame((prev) => {
        const next: 0 | 1 = prev === 0 ? 1 : 0;
        onFrameChange?.(next);
        return next;
      });
    }, 1350);
    return () => window.clearInterval(t);
  }, [autoPlay, frames.length, imgError, onFrameChange]);

  const frameIdx: 0 | 1 = activeFrame ?? internalFrame;

  if (frames.length === 0 || imgError) {
    return (
      <div className={className}>
        <ExerciseMotion exerciseId={exerciseId} pattern={pattern} size={size} />
      </div>
    );
  }

  const currentSrc = frames[Math.min(frameIdx, frames.length - 1)];

  const boxCls =
    size === "sm"
      ? "relative h-12 w-12 shrink-0 overflow-hidden rounded-lg border border-hairline bg-[#08110D]"
      : size === "lg"
      ? "relative h-56 w-full overflow-hidden rounded-2xl border border-hairline bg-[#08110D] sm:h-64"
      : "relative h-24 w-full overflow-hidden rounded-xl border border-hairline bg-[#08110D]";

  return (
    <div className={`${boxCls} ${className}`}>
      <img
        src={currentSrc}
        alt={`${name} — ${frameIdx === 0 ? "start position" : "peak position"}`}
        loading="lazy"
        onError={() => setImgError(true)}
        className="ripple-exercise-photo h-full w-full object-cover object-center transition-opacity duration-300"
      />
      <div
        className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#070E0B]/70 via-transparent to-[#070E0B]/20"
        aria-hidden="true"
      />
      {size === "lg" && frames.length >= 2 && (
        <span className="absolute bottom-2.5 left-2.5 rounded-full border border-hairline bg-[#070E0B]/85 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-champagne backdrop-blur-sm">
          {frameIdx === 0 ? "1 · Start" : "2 · Peak"}
        </span>
      )}
      {size === "md" && frames.length >= 2 && (
        <span className="absolute bottom-1.5 right-1.5 rounded bg-[#070E0B]/80 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-champagne/90">
          {autoPlay ? "2-step" : "Guide"}
        </span>
      )}
    </div>
  );
};
