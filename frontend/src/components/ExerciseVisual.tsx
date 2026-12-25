import React, { useEffect, useRef, useState } from "react";
import { ExerciseMotion } from "./ExerciseMotion";
import manifestRaw from "../data/exerciseMediaManifest.json";

export interface MediaEntry {
  frames: string[];
  hero?: string;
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

export function hasExerciseHero(exerciseId?: string): boolean {
  if (!exerciseId) return false;
  return Boolean(MEDIA_MANIFEST[exerciseId]?.hero);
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
  /** When true and frames exist, show 2-frame photo instead of bespoke hero diagram. */
  preferPhoto?: boolean;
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
 * Hybrid exercise visual:
 * 1) Bespoke Forest-Obsidian editorial hero diagram (no grayscale filter — native #EAD8B7 + #8AB870)
 * 2) Bundled offline 2-frame pose photos (free-exercise-db, Unlicense) with dark tint
 * 3) Exercise-ID-aware ExerciseMotion SVG fallback
 */
export const ExerciseVisual: React.FC<Props> = ({
  exerciseId,
  name,
  pattern = "recovery",
  size = "md",
  autoPlay = false,
  preferPhoto = false,
  activeFrame,
  onFrameChange,
  className = "",
}) => {
  const entry = MEDIA_MANIFEST[exerciseId];
  const frames = entry?.frames ?? [];
  const heroSrc = entry?.hero;
  const [heroError, setHeroError] = useState(false);
  const [imgError, setImgError] = useState(false);
  const [internalFrame, setInternalFrame] = useState<0 | 1>(0);

  useEffect(() => {
    setHeroError(false);
    setImgError(false);
    setInternalFrame(0);
  }, [exerciseId]);

  const showHero = Boolean(heroSrc && !heroError && (!preferPhoto || frames.length === 0));
  const onFrameChangeRef = useRef(onFrameChange);
  onFrameChangeRef.current = onFrameChange;

  useEffect(() => {
    if (showHero || !autoPlay || frames.length < 2 || imgError || prefersReducedMotion()) return;
    const t = window.setInterval(() => {
      setInternalFrame((prev) => {
        const next: 0 | 1 = prev === 0 ? 1 : 0;
        onFrameChangeRef.current?.(next);
        return next;
      });
    }, 1350);
    return () => window.clearInterval(t);
  }, [showHero, autoPlay, frames.length, imgError]);

  const boxCls =
    size === "sm"
      ? "relative h-12 w-12 shrink-0 overflow-hidden rounded-lg border border-hairline bg-[#070E0B]"
      : size === "lg"
      ? "relative h-56 w-full overflow-hidden rounded-2xl border border-hairline bg-[#070E0B] sm:h-64"
      : showHero
      ? "relative aspect-video w-full overflow-hidden rounded-xl border border-hairline bg-[#070E0B]"
      : "relative h-28 w-full overflow-hidden rounded-xl border border-hairline bg-[#070E0B]";

  if (showHero && heroSrc) {
    return (
      <div className={`${boxCls} ${className}`}>
        <img
          src={heroSrc}
          alt={`${name} — editorial form guide`}
          loading="lazy"
          onError={() => setHeroError(true)}
          className={`h-full w-full bg-[#070E0B] ${size === "sm" ? "object-cover object-center" : "object-contain"}`}
        />
        {size === "md" && (
          <span className="absolute bottom-1.5 right-1.5 rounded bg-[#070E0B]/85 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-sage">
            Guide
          </span>
        )}
      </div>
    );
  }

  const frameIdx: 0 | 1 = activeFrame ?? internalFrame;

  if (frames.length === 0 || imgError) {
    return (
      <div className={className || (size === "sm" ? "h-12 w-12 shrink-0" : "w-full")}>
        <ExerciseMotion
          exerciseId={exerciseId}
          pattern={pattern}
          size={size}
          fillContainer={Boolean(className)}
        />
      </div>
    );
  }

  const currentSrc = frames[Math.min(frameIdx, frames.length - 1)];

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
