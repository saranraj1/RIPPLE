import React, { useEffect, useRef, useState } from "react";
import { ShieldCheck } from "lucide-react";

interface Props {
  open: boolean;
  onAccept: () => Promise<void>;
  onManualOnly: () => void;
}

export const ConsentModal: React.FC<Props> = ({ open, onAccept, onManualOnly }) => {
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const checkboxRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open) {
      setError(null);
      return;
    }
    checkboxRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onManualOnly();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusable = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onManualOnly]);

  if (!open) return null;

  const handleAccept = async () => {
    if (!checked) return;
    setBusy(true);
    setError(null);
    try {
      await onAccept();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not record consent.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="consent-modal-title"
    >
      <div ref={dialogRef} className="ripple-card-ember w-full max-w-md rounded-2xl p-6 shadow-2xl">
        <div className="mb-3 flex items-center gap-2.5 text-ember">
          <ShieldCheck className="h-5 w-5 shrink-0" />
          <h2 id="consent-modal-title" className="font-display text-2xl font-semibold italic text-champagne">
            Voice &amp; AI Processing Consent
          </h2>
        </div>
        <p className="mb-3 text-sm leading-relaxed text-ink-muted">
          Audio clips and meal/workout text you submit are sent from RIPPLE&apos;s server to{" "}
          <strong className="text-ink">Sarvam AI</strong> (India data residency) for speech transcription and
          structured parsing. Your API key stays strictly server-side, and RIPPLE never updates your plan until you
          confirm.
        </p>
        <p className="mb-4 text-xs text-ink-muted">
          Avoid sharing sensitive personal identifiers or medical records.{" "}
          <a
            href="https://www.sarvam.ai/privacy-policy"
            target="_blank"
            rel="noopener noreferrer"
            className="text-ember underline"
          >
            Sarvam AI Privacy Policy
          </a>
        </p>

        <label className="mb-4 flex cursor-pointer items-start gap-2.5 rounded-xl border border-hairline bg-surface-inner p-3 text-sm text-ink">
          <input
            ref={checkboxRef}
            type="checkbox"
            checked={checked}
            onChange={(e) => setChecked(e.target.checked)}
            className="mt-0.5 h-4 w-4 accent-[#E6A44C]"
          />
          <span>I consent to sending my voice/text inputs to Sarvam AI for processing.</span>
        </label>

        {error && <p className="mb-3 text-xs text-danger">{error}</p>}

        <div className="flex flex-col gap-2 sm:flex-row-reverse">
          <button
            type="button"
            disabled={!checked || busy}
            onClick={handleAccept}
            className="min-h-[44px] flex-1 rounded-full bg-ember px-4 py-2.5 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-40"
          >
            {busy ? "Saving..." : "Accept & Continue"}
          </button>
          <button
            type="button"
            onClick={onManualOnly}
            className="min-h-[44px] rounded-full border border-hairline bg-surface-inner px-4 py-2.5 text-sm font-medium text-ink-muted hover:text-ink"
          >
            Manual Only
          </button>
        </div>
      </div>
    </div>
  );
};
