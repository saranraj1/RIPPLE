import React, { useEffect, useRef, useState } from "react";
import { Mic, ShieldAlert, Square, Volume2 } from "lucide-react";
import { dictateVoice, synthesizeTts, triageWithPrism } from "../services/api";

interface Props {
  preferredLanguage: string;
  preferredLanguageLabel: string;
  hasConsent: boolean;
  sarvamMode: "live" | "degraded_manual";
  onRequireConsent?: () => void;
  onCoachText?: (text: string) => void;
  onNotify?: (msg: string) => void;
}

/**
 * Hands-free turn-by-turn Mid-Workout Coach loop built on:
 * Sarvam Dictate (clean Tanglish speech) -> Sarvam Prism (structured safety triage)
 * -> User-confirmed replan -> Bulbul v3 spoken cue.
 */
export const WorkoutCoachPanel: React.FC<Props> = ({
  preferredLanguage,
  preferredLanguageLabel,
  hasConsent,
  sarvamMode,
  onRequireConsent,
  onCoachText,
  onNotify,
}) => {
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const [triage, setTriage] = useState<{
    pain_risk: boolean;
    intent_domain: string;
    urgency: string;
    source: string;
  } | null>(null);
  const [coachReply, setCoachReply] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const mountedRef = useRef(true);
  const startingRef = useRef(false);
  const reqIdRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      reqIdRef.current += 1;
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.onstop = null;
        try {
          recorderRef.current.stop();
        } catch {
          // ignore
        }
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
    };
  }, []);

  const runTriage = async (utterance: string) => {
    const reqId = ++reqIdRef.current;
    setBusy(true);
    setError(null);
    try {
      const res = await triageWithPrism(utterance);
      if (!mountedRef.current || reqId !== reqIdRef.current) return;
      setTriage(res);
      const reply = res.pain_risk
        ? "Safety flag detected by Prism triage. Stop the current exercise, switch to a safer alternative, or clear pain in Train."
        : `Logged as ${res.intent_domain} check-in (urgency: ${res.urgency}). Tap 'Send to Planner' to review & confirm.`;
      setCoachReply(reply);
      if (hasConsent && sarvamMode === "live") {
        try {
          const tts = await synthesizeTts(reply, {
            languageCode: preferredLanguage,
            translate: preferredLanguage !== "en-IN",
          });
          if (!mountedRef.current || reqId !== reqIdRef.current) return;
          if (audioRef.current) audioRef.current.pause();
          const audio = new Audio(`data:audio/${tts.codec || "wav"};base64,${tts.audio_base64}`);
          audioRef.current = audio;
          await audio.play();
        } catch {
          // non-blocking audio playback
        }
      }
    } catch (e) {
      if (mountedRef.current && reqId === reqIdRef.current) {
        setError(e instanceof Error ? e.message : "Could not run Prism triage.");
      }
    } finally {
      if (mountedRef.current && reqId === reqIdRef.current) {
        setBusy(false);
      }
    }
  };

  const toggleDictate = async () => {
    if (recording) {
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    if (!hasConsent) {
      onRequireConsent?.();
      return;
    }
    if (sarvamMode === "degraded_manual") {
      setError("Voice dictation is unavailable in Manual Fallback mode.");
      return;
    }
    if (startingRef.current) return;
    startingRef.current = true;
    setError(null);
    let stream: MediaStream | null = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mountedRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      streamRef.current = stream;
      const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
      const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported?.(t)) || "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        stream?.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        if (!mountedRef.current) return;
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size < 100) return;
        setBusy(true);
        try {
          const d = await dictateVoice(
            blob,
            preferredLanguage,
            "Mid-workout check-in: completed set, fatigue, pain, or gym equipment swap."
          );
          if (!mountedRef.current) return;
          setText(d.text);
          if (d.text) await runTriage(d.text);
        } catch (err) {
          if (mountedRef.current) {
            setError(err instanceof Error ? err.message : "Dictation failed.");
          }
        } finally {
          if (mountedRef.current) setBusy(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (mountedRef.current) {
        setError("Microphone permission denied or unavailable.");
      }
    } finally {
      startingRef.current = false;
    }
  };

  return (
    <div className="ripple-card rounded-2xl p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="flex items-center gap-1.5 text-xs font-semibold text-champagne">
            <Volume2 className="h-3.5 w-3.5 text-ember" />
            Mid-Workout Voice Coach (Dictate + Prism + Bulbul v3)
          </p>
          <p className="text-[11px] text-ink-muted">
            Report fatigue, pain, or sets in {preferredLanguageLabel} — triaged safely before any plan change.
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          aria-pressed={recording}
          onClick={toggleDictate}
          className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-full px-3.5 text-xs font-semibold transition ${
            recording
              ? "bg-danger text-white"
              : "bg-ember text-[#140E05] hover:bg-ember-hover disabled:opacity-45"
          }`}
        >
          {recording ? <Square className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
          {recording ? "Stop" : busy ? "Working…" : "Speak check-in"}
        </button>
      </div>

      <div className="mt-2.5 flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder='e.g. "Set 2 done, right shoulder feels tight"'
          className="min-h-[36px] flex-1 rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink focus:border-ember focus:outline-none"
        />
        <button
          type="button"
          disabled={busy || !text.trim()}
          onClick={() => runTriage(text.trim())}
          className="min-h-[36px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs font-medium text-champagne hover:border-ember/50 disabled:opacity-40"
        >
          Triage
        </button>
        {text.trim() && onCoachText && (
          <button
            type="button"
            onClick={() => {
              onCoachText(text.trim());
              onNotify?.("Sent check-in to Living Plan parser.");
            }}
            className="min-h-[36px] rounded-xl border border-sage/40 bg-sage-soft px-3 text-xs font-semibold text-sage"
          >
            Send to Planner
          </button>
        )}
      </div>

      {triage && (
        <div
          className={`mt-2.5 flex flex-wrap items-center gap-2 rounded-xl border px-3 py-2 text-[11px] ${
            triage.pain_risk
              ? "border-danger/40 bg-danger/10 text-danger"
              : "border-sage/35 bg-sage-soft text-sage"
          }`}
        >
          {triage.pain_risk && <ShieldAlert className="h-3.5 w-3.5 shrink-0" />}
          <span className="font-semibold">
            {triage.pain_risk ? "Pain risk flagged" : "Routine check-in"}
          </span>
          <span className="opacity-80">
            · domain: {triage.intent_domain} · urgency: {triage.urgency} · {triage.source}
          </span>
          {coachReply && <p className="w-full text-ink-muted">{coachReply}</p>}
        </div>
      )}
      {error && <p className="mt-2 text-[11px] text-danger">{error}</p>}
    </div>
  );
};
