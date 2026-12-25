import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, X } from "lucide-react";
import type { RippleExtractionProposal } from "../types/api";

interface Props {
  proposal: RippleExtractionProposal;
  rawText: string;
  latencyMs: number;
  onConfirm: (edited: RippleExtractionProposal) => Promise<void>;
  onCancel: () => void;
}

export const ConfirmCard: React.FC<Props> = ({
  proposal,
  rawText,
  latencyMs,
  onConfirm,
  onCancel,
}) => {
  const [edited, setEdited] = useState<RippleExtractionProposal>(proposal);
  const [busy, setBusy] = useState(false);

  const handleConfirm = async () => {
    setBusy(true);
    try {
      await onConfirm(edited);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rounded-2xl border-2 border-accent bg-surface p-5 shadow-md">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-ink">Confirm Extracted Proposal</h3>
          <p className="text-xs text-ink-muted">
            Parsed in <span className="tabular-nums">{latencyMs} ms</span> · Nothing is saved until you confirm.
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          aria-label="Cancel proposal"
          className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <p className="mb-3 rounded-xl bg-surface-muted px-3 py-2 text-xs text-ink-muted">
        &ldquo;{rawText}&rdquo;
      </p>

      {edited.needs_clarification.length > 0 && (
        <div className="mb-3 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            {edited.needs_clarification.map((q, i) => (
              <p key={i}>{q}</p>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-3 text-sm">
        {edited.meal_items.length > 0 && (
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Meals</p>
            <div className="space-y-1.5">
              {edited.meal_items.map((item, idx) => (
                <div
                  key={idx}
                  className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-canvas px-3 py-2"
                >
                  <input
                    type="text"
                    value={item.name_as_said}
                    onChange={(e) => {
                      const next = [...edited.meal_items];
                      next[idx] = { ...item, name_as_said: e.target.value };
                      setEdited({ ...edited, meal_items: next });
                    }}
                    className="flex-1 rounded border border-border bg-white px-2 py-1 text-sm"
                  />
                  <input
                    type="number"
                    placeholder="qty"
                    value={item.qty ?? ""}
                    onChange={(e) => {
                      const next = [...edited.meal_items];
                      next[idx] = { ...item, qty: e.target.value === "" ? null : Number(e.target.value) };
                      setEdited({ ...edited, meal_items: next });
                    }}
                    className="w-20 rounded border border-border bg-white px-2 py-1 text-sm tabular-nums"
                  />
                  <span className="rounded-full bg-accent-soft px-2 py-0.5 text-xs text-accent">
                    {item.slot || "unspecified"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {edited.constraints.length > 0 && (
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Constraints</p>
            <div className="flex flex-wrap gap-2">
              {edited.constraints.map((c, idx) => (
                <span
                  key={idx}
                  className="rounded-full border border-border bg-accent-soft px-3 py-1 text-xs font-medium text-accent tabular-nums"
                >
                  {c.type}: {String(c.value)} ({c.scope}
                  {c.applies_to ? ` · ${c.applies_to}` : ""})
                </span>
              ))}
            </div>
          </div>
        )}

        {(edited.readiness.sleep_hours !== null ||
          edited.readiness.soreness.length > 0 ||
          edited.readiness.pain.length > 0) && (
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Readiness &amp; Safety</p>
            <div className="flex flex-wrap gap-2 text-xs">
              {edited.readiness.sleep_hours !== null && (
                <span className="rounded-full bg-amber-100 px-3 py-1 text-amber-900 tabular-nums">
                  Sleep: {edited.readiness.sleep_hours}h
                </span>
              )}
              {edited.readiness.soreness.map((s, i) => (
                <span key={i} className="rounded-full bg-amber-100 px-3 py-1 text-amber-900">
                  Soreness: {s.region} ({s.level}/10)
                </span>
              ))}
              {edited.readiness.pain.map((p, i) => (
                <span key={i} className="rounded-full bg-red-100 px-3 py-1 font-medium text-red-800">
                  Pain Flag: {p.region}
                </span>
              ))}
            </div>
          </div>
        )}

        {(edited.workout_reference.muscle || edited.workout_reference.when) && (
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-muted">Workout Reference</p>
            <span className="rounded-full bg-surface-muted px-3 py-1 text-xs text-ink">
              {edited.workout_reference.muscle || "workout"} · {edited.workout_reference.when || "unspecified"}
            </span>
          </div>
        )}
      </div>

      <div className="mt-4 flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          onClick={handleConfirm}
          disabled={busy}
          className="flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-xl bg-accent px-4 py-2.5 text-sm font-medium text-white disabled:opacity-40"
        >
          <CheckCircle2 className="h-4 w-4" />
          <span>{busy ? "Saving..." : "Confirm & Save Events"}</span>
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="min-h-[44px] rounded-xl border border-border px-4 py-2.5 text-sm font-medium text-ink-muted hover:bg-surface-muted"
        >
          Cancel
        </button>
      </div>
    </div>
  );
};
