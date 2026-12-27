import React, { useEffect, useRef, useState } from "react";
import { Mic, ShieldAlert, Square, Volume2 } from "lucide-react";
import { dictateVoice, synthesizeTts, triageWithPrism } from "../services/api";

interface Props {
  preferredLanguage: string;
  preferredLanguageLabel: string;
  hasConsent: boolean;
  sarvamMode: "live" | "degraded_manual";
  xrayMode?: boolean;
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
  xrayMode = false,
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
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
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
        ? "Pain risk detected. Stop this exercise, swap to a safer option, or clear the pain flag when recovered."
        : "Got it. Tap 'Send to Planner' below to review and update today's plan.";
      setCoachReply(reply);
      if (hasConsent && sarvamMode === "live") {
        try {
          const tts = await synthesizeTts(reply, {
            languageCode: preferredLanguage,
            translate: preferredLanguage !== "en-IN",
          });
          if (!mountedRef.current || reqId !== reqIdRef.current) return;
          if (audioRef.current) {
            audioRef.current.onended = null;
            audioRef.current.onerror = null;
            audioRef.current.pause();
            audioRef.current = null;
          }
          const audio = new Audio(`data:audio/${tts.codec || "wav"};base64,${tts.audio_base64}`);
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
        } catch {
          // non-blocking audio playback
        }
      }
    } catch (e) {
      if (mountedRef.current && reqId === reqIdRef.current) {
        setError(e instanceof Error ? e.message : "Could not check this note.");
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
    <div className="ripple-card rounded-xl p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="flex items-center gap-1.5 text-sm font-semibold text-ink">
            <Volume2 className="h-4 w-4 text-ember" />
            Voice check-in
          </p>
          <p className="text-xs text-ink-muted">
            Say what feels tight or finished in English or {preferredLanguageLabel}.
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          aria-pressed={recording}
          onClick={toggleDictate}
          className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 text-xs font-semibold transition ${
            recording
              ? "bg-danger text-[#140A09]"
              : "bg-ember text-[#140E05] hover:bg-ember-hover disabled:opacity-45"
          }`}
        >
          {recording ? <Square className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
          {recording ? "Stop" : busy ? "Working…" : "Speak check-in"}
        </button>
      </div>

      <div className="mt-3 flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          aria-label="Workout check-in note"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder='e.g. "Set 2 done, right shoulder feels tight"'
          className="min-h-[40px] flex-1 rounded-lg bg-surface-inner px-3 text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-ember"
        />
        <button
          type="button"
          disabled={busy || !text.trim()}
          onClick={() => runTriage(text.trim())}
          className="min-h-[40px] rounded-lg bg-surface-inner px-4 text-xs font-semibold text-ink transition hover:bg-canvas disabled:cursor-not-allowed disabled:text-ink-muted"
        >
          Check note
        </button>
        {text.trim() && onCoachText && (
          <button
            type="button"
            onClick={() => {
              onCoachText(text.trim());
              onNotify?.("Sent check-in to Living Plan parser.");
            }}
            className="min-h-[40px] rounded-lg bg-sage-soft px-3.5 text-xs font-semibold text-sage"
          >
            Send to Planner
          </button>
        )}
      </div>

      {triage && (
        <div
          className={`mt-3 flex flex-wrap items-center gap-2 rounded-lg px-3 py-2 text-xs ${
            triage.pain_risk
              ? "bg-danger/15 text-danger"
              : "bg-sage-soft text-sage"
          }`}
        >
          {triage.pain_risk && <ShieldAlert className="h-3.5 w-3.5 shrink-0" />}
          <span className="font-semibold">
            {triage.pain_risk ? "Pain risk flagged" : "Routine check-in"}
          </span>
          {xrayMode && (
            <span className="font-mono text-[10px] opacity-80">
              {triage.intent_domain} / {triage.urgency} / {triage.source}
            </span>
          )}
          {coachReply && <p className="w-full text-ink-muted">{coachReply}</p>}
        </div>
      )}
      {error && <p className="mt-2 text-xs text-danger">{error}</p>}
    </div>
  );
};
