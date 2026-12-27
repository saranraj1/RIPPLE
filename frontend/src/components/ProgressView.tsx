import React, { useEffect, useRef, useState } from "react";
import { Activity, Calendar, Check, Layers, ThumbsUp, Volume2, X } from "lucide-react";
import {
  clearMemoryPreference,
  fetchMemory,
  fetchProgressWeek,
  generateWeeklyRecap,
  respondConstraintPromotion,
  seedFiveDaySampleLog,
  synthesizeTts,
} from "../services/api";
import { MemoryPanel } from "./MemoryPanel";
import { t } from "../i18n/uiStrings";
import type { ConstraintPromotion, MemoryResponse, PlanBundle, ProgressWeekResponse } from "../types/api";

interface Props {
  preferredLanguage?: string;
  uiLang?: string;
  preferredLanguageLabel?: string;
  xrayMode?: boolean;
  hasConsent?: boolean;
  sarvamMode?: "live" | "degraded_manual";
  onRequireConsent?: () => void;
  onPlanUpdated?: (pb: PlanBundle) => void;
  onNotify?: (msg: string) => void;
}

export const ProgressView: React.FC<Props> = ({
  preferredLanguage = "ta-IN",
  uiLang = "en-IN",
  preferredLanguageLabel = "தமிழ்",
  xrayMode = false,
  hasConsent = false,
  sarvamMode = "live",
  onRequireConsent,
  onPlanUpdated,
  onNotify,
}) => {
  const [data, setData] = useState<ProgressWeekResponse | null>(null);
  const [memory, setMemory] = useState<MemoryResponse | null>(null);
  const [memoryBusy, setMemoryBusy] = useState(false);
  const [memoryError, setMemoryError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [recap, setRecap] = useState<{ text: string; source: string; model: string } | null>(null);
  const [recapBusy, setRecapBusy] = useState(false);
  const [ttsBusy, setTtsBusy] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const ttsReqIdRef = useRef(0);
  const mountedRef = useRef(true);

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
  };

  const loadMemory = () => {
    setMemoryError(null);
    return fetchMemory()
      .then((mem) => {
        if (mountedRef.current) {
          setMemory(mem);
          setMemoryError(null);
        }
      })
      .catch(() => {
        if (mountedRef.current) {
          setMemoryError("Could not load saved memory preferences.");
        }
      });
  };

  useEffect(() => {
    mountedRef.current = true;
    let cancelled = false;
    fetchProgressWeek()
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((e) => {
        if (!cancelled) setLoadError(e instanceof Error ? e.message : "Failed to load progress.");
      });
    fetchMemory()
      .then((mem) => {
        if (!cancelled) {
          setMemory(mem);
          setMemoryError(null);
        }
      })
      .catch(() => {
        if (!cancelled) setMemoryError("Could not load saved memory preferences.");
      });
    return () => {
      cancelled = true;
      mountedRef.current = false;
      ttsReqIdRef.current += 1;
      stopAudio();
    };
  }, []);

  const handleGenerateRecap = async () => {
    setRecapBusy(true);
    setActionError(null);
    try {
      const res = await generateWeeklyRecap(preferredLanguage);
      if (mountedRef.current) {
        setRecap({ text: res.recap, source: res.source, model: res.model });
      }
    } catch (e) {
      if (mountedRef.current) {
        setActionError(e instanceof Error ? e.message : "Could not generate weekly recap.");
      }
    } finally {
      if (mountedRef.current) setRecapBusy(false);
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
      if (!mountedRef.current || reqId !== ttsReqIdRef.current) return;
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
      };
      await audio.play();
    } catch (e) {
      if (mountedRef.current && reqId === ttsReqIdRef.current) {
        setActionError(e instanceof Error ? e.message : "Could not play recap audio.");
      }
    } finally {
      if (mountedRef.current && reqId === ttsReqIdRef.current) {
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
    return (
      <div className="space-y-5" role="status" aria-label="Loading weekly progress">
        <div className="space-y-2">
          <div className="h-9 w-56 animate-pulse rounded-lg bg-surface" />
          <div className="h-4 w-72 animate-pulse rounded bg-surface" />
        </div>
        <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="ripple-card h-28 animate-pulse rounded-xl p-4 sm:p-5">
              <div className="h-4 w-4 rounded bg-surface-inner" />
              <div className="mt-3 h-3 w-24 rounded bg-surface-inner" />
              <div className="mt-2 h-8 w-16 rounded bg-surface-inner" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  const maxLogged = Math.max(1, ...data.day_completeness.map((d) => d.logged_item_count));

  return (
    <div className="space-y-5 pb-28">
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
        <h1 className="font-display text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          {t(uiLang, "heading.weeklyProgress")}
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          {(() => {
            const pDays = (data.daily_protein_per_inr ?? []).filter(
              (d) => typeof d.protein_g === "number" && d.protein_g > 0 && d.cost_inr > 0
            );
            const avgRupeesPerG =
              pDays.length > 0
                ? pDays.reduce((s, d) => s + d.cost_inr / d.protein_g!, 0) / pDays.length
                : null;
            if (avgRupeesPerG !== null) {
              return `${data.complete_food_days} of ${data.window_days} days logged · averaging ₹${avgRupeesPerG.toFixed(2)} per gram of protein.`;
            }
            if (data.complete_food_days > 0) {
              return `You showed up on ${data.complete_food_days} of the last ${data.window_days} days.`;
            }
            return "No meals logged yet this week — your totals stay blank until you add one.";
          })()}
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="ripple-card-sage rounded-xl p-4 sm:p-5">
          <Calendar className="mb-2 h-4 w-4 text-sage" />
          <p className="text-xs text-ink-muted">Complete Food Days</p>
          <p className="mt-1 font-display text-3xl font-bold text-ink tabular-nums sm:text-4xl">
            {data.complete_food_days} <span className="text-xl font-medium text-ink-muted">/ {data.window_days}</span>
          </p>
        </div>
        <div className="ripple-card rounded-xl p-4 sm:p-5">
          <Activity className="mb-2 h-4 w-4 text-ink" />
          <p className="text-xs text-ink-muted">Sets Logged</p>
          <p className="mt-1 font-display text-3xl font-bold text-ink tabular-nums sm:text-4xl">
            {data.sets_logged}
          </p>
        </div>
        <div className="ripple-card rounded-xl p-4 sm:p-5">
          <Layers className="mb-2 h-4 w-4 text-ink" />
          <p className="text-xs text-ink-muted">Plans Generated</p>
          <p className="mt-1 font-display text-3xl font-bold text-ink tabular-nums sm:text-4xl">
            {data.plans_generated}
          </p>
        </div>
        <div className="ripple-card-ember rounded-xl p-4 sm:p-5">
          <ThumbsUp className="mb-2 h-4 w-4 text-ember" />
          <p className="text-xs text-ink-muted">Plan Feedback</p>
          <p className="mt-1 font-display text-3xl font-bold text-ink tabular-nums sm:text-4xl">
            <span className="text-sage">↑{data.feedback_summary.accept}</span>{" "}
            <span className="text-ink-muted">/</span>{" "}
            <span className="text-ember">↓{data.feedback_summary.reject}</span>
          </p>
        </div>
      </div>

      <div className="ripple-card flex flex-col gap-3 rounded-xl p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-semibold text-ink">
              Weekly summary
            </p>
            <p className="text-xs text-ink-muted">
              Based strictly on your logged week, available in {preferredLanguageLabel}.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={recapBusy}
              onClick={handleGenerateRecap}
              className="min-h-[38px] rounded-lg bg-ember px-4 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-45"
            >
              {recapBusy ? "Generating…" : recap ? "Regenerate summary" : "Generate summary"}
            </button>
            {recap && sarvamMode === "live" && (
              <button
                type="button"
                disabled={ttsBusy}
                onClick={handleSpeakRecap}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-surface-inner px-3.5 text-xs font-semibold text-ink hover:bg-canvas disabled:opacity-45"
              >
                <Volume2 className="h-3.5 w-3.5 text-ember" />
                {ttsBusy ? "Speaking…" : `Listen (${preferredLanguageLabel})`}
              </button>
            )}
          </div>
        </div>
        {recap && (
          <div className="rounded-lg bg-surface-inner px-4 py-3 text-sm leading-relaxed text-ink">
            <p>{recap.text}</p>
            {xrayMode && (
              <p className="mt-2 font-mono text-[10px] text-ink-muted">
                source: {recap.source} · model: {recap.model}
              </p>
            )}
          </div>
        )}
      </div>

      {memoryError && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-ember/35 bg-surface px-4 py-2.5 text-xs text-ink-muted">
          <span>{memoryError}</span>
          <button
            type="button"
            onClick={() => void loadMemory()}
            className="shrink-0 rounded-md bg-surface-inner px-2.5 py-1 text-xs font-semibold text-ember hover:bg-canvas"
          >
            Retry
          </button>
        </div>
      )}

      <MemoryPanel
        memory={memory}
        busy={memoryBusy}
        onPromote={async (promo: ConstraintPromotion, action: "accept" | "dismiss") => {
          setMemoryBusy(true);
          setActionError(null);
          try {
            const res = await respondConstraintPromotion({
              type: promo.type,
              value: promo.value,
              action,
            });
            if (res.plan_bundle) onPlanUpdated?.(res.plan_bundle);
            const mem = await fetchMemory();
            setMemory(mem);
            onNotify?.(
              action === "accept"
                ? `Saved ${promo.label} as your default.`
                : `Dismissed suggestion for ${promo.label}.`
            );
          } catch (e) {
            setActionError(e instanceof Error ? e.message : "Could not update preference.");
          } finally {
            setMemoryBusy(false);
          }
        }}
        onClear={async (kind, key) => {
          setMemoryBusy(true);
          setActionError(null);
          try {
            const res = await clearMemoryPreference({ kind, key });
            setMemory(res.memory);
            onPlanUpdated?.(res.plan_bundle);
            onNotify?.("Memory preference updated.");
          } catch (e) {
            setActionError(e instanceof Error ? e.message : "Could not clear preference.");
          } finally {
            setMemoryBusy(false);
          }
        }}
        onSeedDemo={async () => {
          setMemoryBusy(true);
          setActionError(null);
          try {
            const res = await seedFiveDaySampleLog();
            setMemory(res.memory);
            onPlanUpdated?.(res.plan_bundle);
            const nextWeek = await fetchProgressWeek();
            setData(nextWeek);
            onNotify?.(res.note);
          } catch (e) {
            setActionError(e instanceof Error ? e.message : "Could not load sample log.");
          } finally {
            setMemoryBusy(false);
          }
        }}
      />

      <div className="ripple-card flex flex-col gap-4 rounded-2xl p-4 sm:flex-row sm:items-center sm:p-5">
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
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-sage text-[#140E05]">
                  <Check className="h-3.5 w-3.5 stroke-[3]" />
                </span>
              ) : (
                <span className="h-6 w-6 rounded-full border-2 border-[rgba(250,247,242,0.22)]" />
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
          <h2 className="text-sm font-semibold text-ink">{t(uiLang, "progress.foodItems7d")}</h2>
          <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-muted">
            <span className="h-2.5 w-2.5 rounded-sm bg-sage" />
            Complete
            <span className="ml-2 h-2.5 w-2.5 rounded-sm bg-ember/70" />
            Incomplete
          </span>
        </div>
        <svg viewBox="0 0 560 130" className="h-36 w-full" role="img" aria-label="Logged food items per day">
          <line x1="20" y1="102" x2="540" y2="102" stroke="rgba(250,247,242,0.14)" strokeWidth="1" />
          {data.day_completeness.map((d, idx) => {
            const x = 44 + idx * 72;
            const ratio = d.logged_item_count / maxLogged;
            const barH = d.logged_item_count === 0 ? 4 : Math.max(12, Math.round(ratio * 76));
            const y = 102 - barH;
            const fill =
              d.logged_item_count === 0
                ? "rgba(250,247,242,0.10)"
                : d.is_complete
                ? "#84BA6E"
                : "#E89A3C";
            return (
              <g key={d.date}>
                <rect x={x} y={y} width="36" height={barH} rx="6" fill={fill} />
                <text
                  x={x + 18}
                  y={y - 6}
                  textAnchor="middle"
                  fontSize="10"
                  fill="#F2F0EC"
                  opacity={d.logged_item_count > 0 ? 1 : 0.4}
                >
                  {d.logged_item_count}
                </text>
                <text x={x + 18} y="120" textAnchor="middle" fontSize="11" fill="#A8A59C">
                  {d.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Honest 7-day Protein Value (g / ₹1) chart — skips NULL days */}
      {data.daily_protein_per_inr && (
        <div className="ripple-card rounded-md p-4 sm:p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-ink">{t(uiLang, "progress.proteinPerRupee")}</h2>
              <p className="text-xs text-ink-muted">
                {t(uiLang, "progress.noZeroNote")}
              </p>
            </div>
            <span className="text-[11px] font-medium text-ink-muted">g protein / ₹1</span>
          </div>
          {(() => {
            const rows = data.daily_protein_per_inr;
            const maxRatio = Math.max(0.5, ...rows.map((r) => r.g_per_inr ?? 0));
            return (
              <svg viewBox="0 0 560 130" className="h-36 w-full" role="img" aria-label="Protein value per rupee per day">
                <line x1="20" y1="102" x2="540" y2="102" stroke="rgba(250,247,242,0.12)" strokeWidth="1" />
                {rows.map((r, idx) => {
                  const x = 44 + idx * 72;
                  const val = r.g_per_inr;
                  const barH = val === null ? 3 : Math.max(12, Math.round((val / maxRatio) * 76));
                  const y = 102 - barH;
                  return (
                    <g key={r.date}>
                      <rect
                        x={x}
                        y={y}
                        width="36"
                        height={barH}
                        rx="4"
                        fill={val === null ? "rgba(250,247,242,0.08)" : "#E89A3C"}
                      />
                      <text
                        x={x + 18}
                        y={y - 6}
                        textAnchor="middle"
                        fontSize="10"
                        fill="#FAF7F2"
                        opacity={val !== null ? 1 : 0.35}
                      >
                        {val !== null ? val.toFixed(2) : "—"}
                      </text>
                      <text x={x + 18} y="120" textAnchor="middle" fontSize="11" fill="#A8A59C">
                        {r.label}
                      </text>
                    </g>
                  );
                })}
              </svg>
            );
          })()}
        </div>
      )}
    </div>
  );
};
