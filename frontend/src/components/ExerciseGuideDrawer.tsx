import React, { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Dumbbell, Pause, Play, ShieldCheck, Volume2, X } from "lucide-react";
import { ExerciseVisual, getExerciseMediaMeta, hasExerciseHero, hasExercisePhotos } from "./ExerciseVisual";
import { synthesizeTts } from "../services/api";

export interface GuideExerciseInput {
  id: string;
  name: string;
  movement_pattern?: string;
  equipment?: string[];
  primary_muscles?: string[];
  secondary_muscles?: string[];
  cues: string;
  sets?: number;
  reps?: string;
  rir?: string;
  is_override?: boolean;
  override_reason?: string | null;
}

interface Props {
  exercise: GuideExerciseInput | null;
  painRegions?: string[];
  sarvamMode?: "live" | "degraded_manual";
  hasConsent?: boolean;
  preferredLanguage?: string;
  preferredLanguageLabel?: string;
  onRequireConsent?: () => void;
  onClose: () => void;
  onNotify?: (msg: string) => void;
}

function splitCuesToSteps(cues: string): string[] {
  const raw = cues
    .replace(/\.+$/, "")
    .split(/,\s*|\.\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (raw.length === 0) return ["Move smoothly with full control and steady breathing."];
  return raw.slice(0, 4).map((s) => s.charAt(0).toUpperCase() + s.slice(1));
}

export const ExerciseGuideDrawer: React.FC<Props> = ({
  exercise,
  painRegions = [],
  sarvamMode = "live",
  hasConsent = false,
  preferredLanguage = "ta-IN",
  preferredLanguageLabel = "தமிழ்",
  onRequireConsent,
  onClose,
  onNotify,
}) => {
  const [autoPlay, setAutoPlay] = useState(true);
  const [frame, setFrame] = useState<0 | 1>(0);
  const [viewMode, setViewMode] = useState<"hero" | "photo">("hero");
  const [ttsBusy, setTtsBusy] = useState(false);
  const [ttsError, setTtsError] = useState<string | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const ttsReqIdRef = useRef(0);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
  };

  useEffect(() => {
    if (!exercise) return;
    setFrame(0);
    setAutoPlay(true);
    setViewMode(hasExerciseHero(exercise.id) ? "hero" : "photo");
    setTtsBusy(false);
    setTtsError(null);
    closeBtnRef.current?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseRef.current();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      ttsReqIdRef.current += 1;
      setTtsBusy(false);
      stopAudio();
    };
  }, [exercise]);

  const steps = useMemo(() => (exercise ? splitCuesToSteps(exercise.cues) : []), [exercise]);

  if (!exercise) return null;

  const hasHero = hasExerciseHero(exercise.id);
  const hasPhotos = hasExercisePhotos(exercise.id);
  const showingPhoto = !hasHero || viewMode === "photo";
  const mediaMeta = getExerciseMediaMeta(exercise.id);
  const isLandmineSafe = exercise.id === "landmine_press";
  const hasSafetyNote =
    (exercise.is_override && Boolean(exercise.override_reason)) ||
    (isLandmineSafe && painRegions.some((r) => r.toLowerCase().includes("shoulder")));

  const handleExplainTamil = async () => {
    if (!hasConsent) {
      onRequireConsent?.();
      return;
    }
    if (sarvamMode === "degraded_manual") {
      setTtsError(`${preferredLanguageLabel} voice playback is unavailable in Manual Fallback mode.`);
      return;
    }
    const reqId = ++ttsReqIdRef.current;
    setTtsBusy(true);
    setTtsError(null);
    try {
      const text = `${exercise.name}. Form tips: ${exercise.cues}. Move slowly, breathe steadily, and stop if you feel sharp pain.`;
      const res = await synthesizeTts(text, {
        languageCode: preferredLanguage,
        translate: preferredLanguage !== "en-IN",
      });
      if (reqId !== ttsReqIdRef.current) return;
      stopAudio();
      const audio = new Audio(`data:audio/${res.codec || "wav"};base64,${res.audio_base64}`);
      audioRef.current = audio;
      audio.onended = () => {
        if (audioRef.current === audio) {
          audio.onended = null;
          audio.onerror = null;
          audioRef.current = null;
        }
      };
      audio.onerror = () => {
        if (audioRef.current === audio) {
          audio.onended = null;
          audio.onerror = null;
          audioRef.current = null;
        }
        if (reqId === ttsReqIdRef.current) {
          setTtsError(`Could not play ${preferredLanguageLabel} audio cue.`);
        }
      };
      await audio.play();
      if (reqId !== ttsReqIdRef.current) return;
      onNotify?.(
        res.cached
          ? `Playing cached ${preferredLanguageLabel} form cue.`
          : `Playing ${preferredLanguageLabel} form cue.`
      );
    } catch (e) {
      if (reqId === ttsReqIdRef.current) {
        setTtsError(e instanceof Error ? e.message : `Could not play ${preferredLanguageLabel} audio cue.`);
      }
    } finally {
      if (reqId === ttsReqIdRef.current) {
        setTtsBusy(false);
      }
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/80 p-0 sm:items-center sm:p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="exercise-guide-title"
        onClick={(e) => e.stopPropagation()}
        className="ripple-card max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-3xl border-hairline p-5 sm:rounded-3xl sm:p-6"
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 id="exercise-guide-title" className="font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              {exercise.name}
            </h2>
            {exercise.sets && exercise.reps && (
              <p className="mt-0.5 text-xs text-ink-muted tabular-nums">
                {exercise.sets} sets × {exercise.reps} reps
                {exercise.rir ? ` · Target RIR ${exercise.rir}` : ""}
              </p>
            )}
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            aria-label="Close exercise guide"
            onClick={onClose}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-hairline bg-surface-inner text-ink-muted transition hover:border-ember/50 hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Interactive Visual Stage */}
        <div className="space-y-2.5">
          {hasHero && hasPhotos && (
            <div className="inline-flex rounded-full border border-hairline bg-surface-inner p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode("hero")}
                className={`rounded-full px-3 py-1 font-medium transition ${
                  viewMode === "hero" ? "bg-ember text-[#140E05]" : "text-ink-muted hover:text-ink"
                }`}
              >
                Editorial Diagram
              </button>
              <button
                type="button"
                onClick={() => setViewMode("photo")}
                className={`rounded-full px-3 py-1 font-medium transition ${
                  viewMode === "photo" ? "bg-ember text-[#140E05]" : "text-ink-muted hover:text-ink"
                }`}
              >
                2-Step Photo
              </button>
            </div>
          )}

          <ExerciseVisual
            exerciseId={exercise.id}
            name={exercise.name}
            pattern={exercise.movement_pattern || "recovery"}
            size="lg"
            autoPlay={showingPhoto && autoPlay}
            preferPhoto={showingPhoto}
            activeFrame={showingPhoto && hasPhotos ? frame : undefined}
            onFrameChange={(f) => setFrame(f)}
          />

          {showingPhoto && hasPhotos && (mediaMeta?.frames.length ?? 0) >= 2 && (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex rounded-full border border-hairline bg-surface-inner p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setAutoPlay(false);
                    setFrame(0);
                  }}
                  className={`rounded-full px-3 py-1 font-medium transition ${
                    frame === 0 ? "bg-ember text-[#140E05]" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  1 · Start
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAutoPlay(false);
                    setFrame(1);
                  }}
                  className={`rounded-full px-3 py-1 font-medium transition ${
                    frame === 1 ? "bg-ember text-[#140E05]" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  2 · Peak
                </button>
              </div>
              <button
                type="button"
                onClick={() => setAutoPlay((p) => !p)}
                className="inline-flex min-h-[32px] items-center gap-1.5 rounded-full border border-hairline bg-surface-inner px-3 text-xs font-medium text-champagne hover:border-ember/50"
              >
                {autoPlay ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                {autoPlay ? "Pause loop" : "Play loop"}
              </button>
            </div>
          )}
        </div>

        {/* R8 Safety / Override Context */}
        {hasSafetyNote && (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber/35 bg-amber/10 px-3.5 py-2.5 text-xs text-amber">
            {isLandmineSafe ? (
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <span>
              {isLandmineSafe
                ? "R8 Shoulder-Safe Alternative: Press along an angled upward arc (not vertical overhead) to reduce shoulder impingement."
                : exercise.override_reason}
            </span>
          </div>
        )}

        {/* Muscles & Equipment */}
        <div className="mt-4 flex flex-wrap gap-1.5 text-[11px]">
          {(exercise.primary_muscles ?? []).map((m) => (
            <span
              key={`p-${m}`}
              className="rounded-full border border-sage/35 bg-sage-soft px-2.5 py-0.5 font-medium capitalize text-sage"
            >
              {m.replace("_", " ")}
            </span>
          ))}
          {(exercise.secondary_muscles ?? []).map((m) => (
            <span
              key={`s-${m}`}
              className="rounded-full border border-hairline bg-surface-inner px-2.5 py-0.5 capitalize text-ink-muted"
            >
              {m.replace("_", " ")}
            </span>
          ))}
          {(exercise.equipment ?? []).map((eq) => (
            <span
              key={`eq-${eq}`}
              className="inline-flex items-center gap-1 rounded-full border border-ember/30 bg-[#1B160D] px-2.5 py-0.5 capitalize text-champagne"
            >
              <Dumbbell className="h-3 w-3 text-ember" />
              {eq.replace("_", " ")}
            </span>
          ))}
        </div>

        {/* Step-by-step Form Cues */}
        <div className="mt-4 rounded-2xl border border-hairline bg-surface-inner p-4">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-champagne">
            Form Checklist
          </p>
          <ol className="space-y-2 text-xs leading-relaxed text-ink">
            {steps.map((step, idx) => (
              <li key={idx} className="flex items-start gap-2.5">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-ember/40 bg-[#1B160D] text-[10px] font-bold text-ember">
                  {idx + 1}
                </span>
                <span>{step}</span>
              </li>
            ))}
          </ol>
        </div>

        {/* Optional Tamil Audio Cue via Bulbul v3 */}
        <div className="mt-4 flex flex-col gap-2">
          <button
            type="button"
            disabled={ttsBusy || sarvamMode === "degraded_manual"}
            onClick={handleExplainTamil}
            className="inline-flex min-h-[42px] w-full items-center justify-center gap-2 rounded-full bg-ember px-4 text-xs font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-45"
          >
            <Volume2 className="h-4 w-4" />
            {ttsBusy
              ? "Generating audio cue…"
              : sarvamMode === "degraded_manual"
              ? "Audio unavailable (Manual mode)"
              : hasConsent
              ? `Hear form cue in ${preferredLanguageLabel}`
              : `Enable consent for ${preferredLanguageLabel} form cue`}
          </button>
          {ttsError && <p className="text-center text-[11px] text-danger">{ttsError}</p>}
        </div>

        <p className="mt-3 text-center text-[10px] text-ink-muted">
          {hasHero && !showingPhoto
            ? "Offline bundled form diagram"
            : hasPhotos
            ? `Visuals: ${mediaMeta?.source} (${mediaMeta?.license})`
            : "Offline SVG movement guide"}
          {" · Stop immediately if you feel sharp pain."}
        </p>
      </div>
    </div>
  );
};
