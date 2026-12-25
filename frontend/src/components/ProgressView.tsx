import React, { useEffect, useRef, useState } from "react";
import { Activity, Calendar, Check, Layers, Sparkles, ThumbsUp, Volume2, X } from "lucide-react";
import { fetchProgressWeek, generateWeeklyRecap, synthesizeTts } from "../services/api";
import type { ProgressWeekResponse } from "../types/api";

interface Props {
  preferredLanguage?: string;
  preferredLanguageLabel?: string;
  hasConsent?: boolean;
  sarvamMode?: "live" | "degraded_manual";
  onRequireConsent?: () => void;
}

export const ProgressView: React.FC<Props> = ({
  preferredLanguage = "ta-IN",
  preferredLanguageLabel = "தமிழ்",
  hasConsent = false,
  sarvamMode = "live",
  onRequireConsent,
}) => {
  const [data, setData] = useState<ProgressWeekResponse | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [recap, setRecap] = useState<{ text: string; source: string; model: string } | null>(null);
  const [recapBusy, setRecapBusy] = useState(false);
  const [ttsBusy, setTtsBusy] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const ttsReqIdRef = useRef(0);

  useEffect(() => {
    let cancelled = false;
    fetchProgressWeek()
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((e) => {
        if (!cancelled) setLoadError(e instanceof Error ? e.message : "Failed to load progress.");
      });
    return () => {
      cancelled = true;
      ttsReqIdRef.current += 1;
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
    };
  }, []);

  const handleGenerateRecap = async () => {
    setRecapBusy(true);
    setActionError(null);
    try {
      const res = await generateWeeklyRecap(preferredLanguage);
      setRecap({ text: res.recap, source: res.source, model: res.model });
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Could not generate weekly recap.");
    } finally {
      setRecapBusy(false);
    }
  };

  const handleSpeakRecap = async () => {
    if (!recap) return;
    if (!hasConsent) {
      onRequireConsent?.();
      return;
    }
    const reqId = ++ttsReqIdRef.current;
    setActionError(null);
    setTtsBusy(true);
    try {
      const res = await synthesizeTts(recap.text, {
        languageCode: preferredLanguage,
        translate: false,
      });
      if (reqId !== ttsReqIdRef.current) return;
      if (audioRef.current) audioRef.current.pause();
      const audio = new Audio(`data:audio/${res.codec || "wav"};base64,${res.audio_base64}`);
      audioRef.current = audio;
      await audio.play();
    } catch (e) {
      if (reqId === ttsReqIdRef.current) {
        setActionError(e instanceof Error ? e.message : "Could not play recap audio.");
      }
    } finally {
      if (reqId === ttsReqIdRef.current) {
        setTtsBusy(false);
      }
    }
  };

  if (loadError && !data) {
    return (
      <div className="rounded-xl border border-danger/35 bg-danger/10 p-4 text-xs text-danger">
        {loadError}
      </div>
    );
  }
  if (!data) {
    return <div className="ripple-card rounded-2xl p-6 text-sm text-ink-muted">Loading weekly progress…</div>;
  }

  const maxLogged = Math.max(1, ...data.day_completeness.map((d) => d.logged_item_count));

  return (
    <div className="space-y-5">
      {actionError && (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-danger/35 bg-danger/10 px-4 py-2.5 text-xs text-danger">
          <span>{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError(null)}
            aria-label="Dismiss error"
            className="rounded p-0.5 text-danger hover:bg-danger/15"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
      <div>
        <p className="mb-1 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.22em] text-ink-muted">
          <span className="h-0.5 w-4 rounded-full bg-ember" aria-hidden="true" />
          Progress
        </p>
        <h1 className="font-display text-4xl font-semibold italic text-champagne sm:text-5xl">
          Weekly Progress
        </h1>
        <p className="mt-1 text-xs text-ink-muted">
          Live rollup from SQLite events and plan history.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="ripple-card-sage rounded-2xl p-4 sm:p-5">
          <Calendar className="mb-2 h-4 w-4 text-sage" />
          <p className="text-xs text-ink-muted">Complete Food Days</p>
          <p className="mt-1 font-display text-4xl font-semibold italic text-champagne tabular-nums">
            {data.complete_food_days} <span className="text-2xl text-ink-muted">/ {data.window_days}</span>
          </p>
        </div>
        <div className="ripple-card rounded-2xl p-4 sm:p-5">
          <Activity className="mb-2 h-4 w-4 text-champagne" />
          <p className="text-xs text-ink-muted">Sets Logged</p>
          <p className="mt-1 font-display text-4xl font-semibold italic text-champagne tabular-nums">
            {data.sets_logged}
          </p>
        </div>
        <div className="ripple-card rounded-2xl p-4 sm:p-5">
          <Layers className="mb-2 h-4 w-4 text-champagne" />
          <p className="text-xs text-ink-muted">Plans Generated</p>
          <p className="mt-1 font-display text-4xl font-semibold italic text-champagne tabular-nums">
            {data.plans_generated}
          </p>
        </div>
        <div className="ripple-card-ember rounded-2xl p-4 sm:p-5">
          <ThumbsUp className="mb-2 h-4 w-4 text-ember" />
          <p className="text-xs text-ink-muted">Plan Feedback</p>
          <p className="mt-1 font-display text-4xl font-semibold italic text-champagne tabular-nums">
            <span className="text-sage">↑{data.feedback_summary.accept}</span>{" "}
            <span className="text-ink-muted">·</span>{" "}
            <span className="text-ember">↓{data.feedback_summary.reject}</span>
          </p>
        </div>
      </div>

      <div className="ripple-card-ember flex flex-col gap-3 rounded-2xl p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="flex items-center gap-1.5 text-sm font-semibold text-champagne">
              <Sparkles className="h-4 w-4 text-ember" />
              Weekly Recap Brief (Token Factory)
            </p>
            <p className="text-[11px] text-ink-muted">
              Grounded strictly in your SQLite counts · translated into {preferredLanguageLabel} via Mayura.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={recapBusy}
              onClick={handleGenerateRecap}
              className="min-h-[36px] rounded-full bg-ember px-4 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-45"
            >
              {recapBusy ? "Generating…" : recap ? "Regenerate Recap" : "Generate Recap"}
            </button>
            {recap && sarvamMode === "live" && (
              <button
                type="button"
                disabled={ttsBusy}
                onClick={handleSpeakRecap}
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-hairline bg-surface-inner px-3.5 text-xs font-semibold text-champagne hover:border-ember/50 disabled:opacity-45"
              >
                <Volume2 className="h-3.5 w-3.5 text-ember" />
                {ttsBusy ? "Speaking…" : `Listen · ${preferredLanguageLabel}`}
              </button>
            )}
          </div>
        </div>
        {recap && (
          <div className="rounded-xl border border-hairline bg-canvas/70 px-4 py-3 text-xs leading-relaxed text-ink">
            <p>{recap.text}</p>
            <p className="mt-2 font-mono text-[10px] text-ink-muted">
              source: {recap.source} · model: {recap.model}
            </p>
          </div>
        )}
      </div>

      <div className="ripple-card flex flex-col gap-4 rounded-2xl p-4 sm:p-5">
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4 text-champagne" />
          <span className="text-sm font-semibold text-ink">7-Day Food Log Consistency</span>
        </div>
        <div className="grid grid-cols-4 gap-2.5 sm:grid-cols-7">
          {data.day_completeness.map((d) => (
            <div
              key={d.date}
              className={`flex flex-col items-center gap-2 rounded-xl border py-3 ${
                d.is_complete
                  ? "border-sage/40 bg-sage-soft"
                  : "border-hairline bg-surface-inner"
              }`}
            >
              <span className="text-xs font-medium text-ink">{d.label}</span>
              {d.is_complete ? (
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-sage text-[#09120D]">
                  <Check className="h-3.5 w-3.5 stroke-[3]" />
                </span>
              ) : (
                <span className="h-6 w-6 rounded-full border-2 border-[rgba(234,216,183,0.22)]" />
              )}
              <span className="text-[10px] text-ink-muted tabular-nums">
                {d.logged_item_count} item{d.logged_item_count === 1 ? "" : "s"}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Real-data inline SVG bar chart (no fabricated series!) */}
      <div className="ripple-card rounded-2xl p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">Logged Food Items per Day (Real 7-Day Count)</h2>
          <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-muted">
            <span className="h-2.5 w-2.5 rounded-sm bg-sage" />
            Complete
            <span className="ml-2 h-2.5 w-2.5 rounded-sm bg-ember/70" />
            Incomplete
          </span>
        </div>
        <svg viewBox="0 0 560 130" className="h-36 w-full" role="img" aria-label="Logged food items per day">
          <line x1="20" y1="102" x2="540" y2="102" stroke="rgba(234,216,183,0.16)" strokeWidth="1" />
          {data.day_completeness.map((d, idx) => {
            const x = 44 + idx * 72;
            const ratio = d.logged_item_count / maxLogged;
            const barH = d.logged_item_count === 0 ? 4 : Math.max(12, Math.round(ratio * 76));
            const y = 102 - barH;
            const fill =
              d.logged_item_count === 0
                ? "rgba(234,216,183,0.12)"
                : d.is_complete
                ? "#8AB870"
                : "#E6A44C";
            return (
              <g key={d.date}>
                <rect x={x} y={y} width="36" height={barH} rx="6" fill={fill} />
                <text
                  x={x + 18}
                  y={y - 6}
                  textAnchor="middle"
                  fontSize="10"
                  fill="#EAD8B7"
                  opacity={d.logged_item_count > 0 ? 1 : 0.4}
                >
                  {d.logged_item_count}
                </text>
                <text x={x + 18} y="120" textAnchor="middle" fontSize="11" fill="#9BA398">
                  {d.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};
