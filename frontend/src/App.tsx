import React, { useEffect, useState } from "react";
import { Database, Trash2, Wifi, WifiOff } from "lucide-react";
import { ConfirmCard } from "./components/ConfirmCard";
import { ConsentModal } from "./components/ConsentModal";
import { MicBar } from "./components/MicBar";
import {
  acceptConsent,
  confirmInterpretation,
  deleteAllData,
  fetchHealth,
  interpretText,
  startDemoSession,
} from "./services/api";
import type { InterpretResponse, RippleExtractionProposal, StoredEvent } from "./types/api";

export default function App() {
  const [sarvamMode, setSarvamMode] = useState<"live" | "degraded_manual">("live");
  const [userLabel, setUserLabel] = useState<string | null>(null);
  const [consentAt, setConsentAt] = useState<string | null>(null);
  const [consentOpen, setConsentOpen] = useState(false);
  const [snapshotHash, setSnapshotHash] = useState<string>("");
  const [events, setEvents] = useState<StoredEvent[]>([]);
  const [transcript, setTranscript] = useState("");
  const [parsing, setParsing] = useState(false);
  const [pending, setPending] = useState<InterpretResponse | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadSession = async () => {
    setErrorMsg(null);
    const [h, s] = await Promise.all([fetchHealth(), startDemoSession()]);
    setSarvamMode(h.sarvam_mode);
    setUserLabel(s.label);
    setConsentAt(s.profile.consent_sarvam_at);
    setSnapshotHash(s.snapshot_hash);
    setEvents(s.events);
  };

  useEffect(() => {
    loadSession().catch((e) => setErrorMsg(e instanceof Error ? e.message : "Failed to connect to API."));
  }, []);

  const ensureConsent = () => {
    if (!consentAt) {
      setConsentOpen(true);
      return false;
    }
    return true;
  };

  const handleAcceptConsent = async () => {
    const res = await acceptConsent();
    setConsentAt(res.consent_sarvam_at);
    setConsentOpen(false);
    setStatusMsg("Consent recorded. Voice and Tanglish parsing enabled.");
  };

  const handleParse = async () => {
    setParsing(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await interpretText(transcript.trim());
      if (res.status === "failed" || !res.proposal) {
        setErrorMsg("Could not extract valid JSON after retry. Please edit and try again.");
        return;
      }
      setPending(res);
    } catch (e) {
      const err = e as Error & { status?: number };
      if (err.status === 403) {
        setConsentOpen(true);
      } else {
        setErrorMsg(err.message);
      }
    } finally {
      setParsing(false);
    }
  };

  const handleConfirm = async (edited: RippleExtractionProposal) => {
    if (!pending) return;
    setErrorMsg(null);
    const res = await confirmInterpretation(pending.interpretation_id, edited);
    setSnapshotHash(res.snapshot_hash);
    setEvents(res.events);
    setPending(null);
    setTranscript("");
    setStatusMsg(`Saved ${res.events_created.length} event(s). Snapshot updated.`);
  };

  const handleDeleteAll = async () => {
    setErrorMsg(null);
    await deleteAllData();
    setEvents([]);
    setPending(null);
    setConsentAt(null);
    setSnapshotHash("");
    await loadSession();
    setStatusMsg("All user data deleted and fresh demo session initialized.");
  };

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <div className="mx-auto flex max-w-4xl flex-col gap-5 px-4 py-6 sm:px-6">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold tracking-tight text-accent">RIPPLE</h1>
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900">
                Synthetic Demo
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  sarvamMode === "live" ? "bg-emerald-100 text-emerald-800" : "bg-surface-muted text-ink-muted"
                }`}
              >
                {sarvamMode === "live" ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
                {sarvamMode === "live" ? "Sarvam Live" : "Manual Mode"}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-ink-muted">Your day changes. Your fitness plan adapts.</p>
          </div>

          <button
            type="button"
            onClick={handleDeleteAll}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-border bg-surface px-3 py-1.5 text-xs font-medium text-ink-muted hover:border-red-300 hover:text-red-700"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete My Data
          </button>
        </header>

        <section className="rounded-2xl border border-border bg-surface p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs text-ink-muted">Active Persona</p>
              <p className="text-sm font-semibold text-ink">{userLabel || "Connecting..."}</p>
            </div>
            <div className="flex items-center gap-2 text-xs text-ink-muted">
              <Database className="h-3.5 w-3.5 text-accent" />
              <span className="font-mono tabular-nums">
                snapshot: {snapshotHash ? `${snapshotHash.slice(0, 12)}…` : "—"}
              </span>
            </div>
          </div>
        </section>

        {statusMsg && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900">
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-medium text-red-800">
            {errorMsg}
          </div>
        )}

        <MicBar
          transcript={transcript}
          onTranscriptChange={setTranscript}
          onParse={handleParse}
          parsing={parsing}
          ensureConsent={ensureConsent}
        />

        {pending?.proposal && (
          <ConfirmCard
            key={pending.interpretation_id}
            proposal={pending.proposal}
            rawText={pending.raw_text}
            latencyMs={pending.latency_ms}
            onConfirm={handleConfirm}
            onCancel={() => setPending(null)}
          />
        )}

        <section className="rounded-2xl border border-border bg-surface p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">
              Saved Context Events <span className="tabular-nums text-ink-muted">({events.length})</span>
            </h2>
            <span className="text-xs text-ink-muted">Day 1 Vertical Slice</span>
          </div>
          {events.length === 0 ? (
            <p className="rounded-xl bg-surface-muted p-4 text-center text-xs text-ink-muted">
              No events yet. Speak or tap a Tanglish chip above, review the Confirmation Card, and save.
            </p>
          ) : (
            <ul className="space-y-2">
              {events.map((ev) => (
                <li
                  key={ev.id}
                  className="rounded-xl border border-border bg-canvas px-3 py-2.5 text-xs"
                >
                  <div className="mb-1 flex items-center justify-between">
                    <span className="rounded-full bg-accent-soft px-2 py-0.5 font-medium text-accent">
                      {ev.event_type}
                    </span>
                    <span className="text-ink-muted">{ev.provenance}</span>
                  </div>
                  <pre className="overflow-x-auto font-mono text-[11px] text-ink-muted">
                    {JSON.stringify(ev.payload)}
                  </pre>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <ConsentModal
        open={consentOpen}
        onAccept={handleAcceptConsent}
        onManualOnly={() => {
          setConsentOpen(false);
          setStatusMsg("Manual-only mode active. External Sarvam AI calls are blocked.");
        }}
      />
    </div>
  );
}
