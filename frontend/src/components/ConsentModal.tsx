import React, { useState } from "react";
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="ripple-card-ember w-full max-w-md rounded-2xl p-6 shadow-2xl">
        <div className="mb-3 flex items-center gap-2.5 text-ember">
          <ShieldCheck className="h-5 w-5 shrink-0" />
          <h2 className="font-display text-2xl font-semibold italic text-champagne">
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
            rel="noreferrer"
            className="text-ember underline"
          >
            Sarvam AI Privacy Policy
          </a>
        </p>

        <label className="mb-4 flex cursor-pointer items-start gap-2.5 rounded-xl border border-hairline bg-surface-inner p-3 text-sm text-ink">
          <input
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
