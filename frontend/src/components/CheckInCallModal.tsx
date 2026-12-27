import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Mic,
  PhoneCall,
  PhoneOff,
  Send,
  Square,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import {
  checkinComplete,
  checkinTurn,
  fetchVoiceAgentStatus,
  synthesizeTts,
  transcribeAudioBlob,
  type CheckInStep,
  type VoiceAgentStatus,
} from "../services/api";
import type { InterpretResponse } from "../types/api";

interface CallMessage {
  role: "agent" | "user";
  text: string;
  painRisk?: boolean;
}

interface CheckInCallModalProps {
  open: boolean;
  preferredLanguage: string;
  preferredLanguageLabel: string;
  hasConsent: boolean;
  sarvamMode: "live" | "degraded_manual";
  onRequireConsent: () => void;
  onComplete: (res: InterpretResponse) => void;
  onClose: () => void;
}

const STEP_META: { id: CheckInStep; label: string }[] = [
  { id: "readiness", label: "Readiness" },
  { id: "safety", label: "Safety" },
  { id: "constraints", label: "Plan Limits" },
];

function formatTimer(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export const CheckInCallModal: React.FC<CheckInCallModalProps> = ({
  open,
  preferredLanguage,
  preferredLanguageLabel,
  hasConsent,
  sarvamMode,
  onRequireConsent,
  onComplete,
  onClose,
}) => {
  const [step, setStep] = useState<CheckInStep>("readiness");
  const [messages, setMessages] = useState<CallMessage[]>([]);
  const [userTurns, setUserTurns] = useState<string[]>([]);
  const [draft, setDraft] = useState("");
  const [callSec, setCallSec] = useState(0);
  const [muted, setMuted] = useState(false);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [heardHint, setHeardHint] = useState<string | null>(null);
  const [painFlagged, setPainFlagged] = useState(false);
  const [agentStatus, setAgentStatus] = useState<VoiceAgentStatus | null>(null);

  const mountedRef = useRef(true);
  const startingRef = useRef(false);
  const reqIdRef = useRef(0);
  const recAttemptRef = useRef(0);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const meterTimerRef = useRef<number | null>(null);
  const peakLevelRef = useRef(0);
  const sampledRef = useRef(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const mutedRef = useRef(muted);
  mutedRef.current = muted;
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const stepRef = useRef(step);
  stepRef.current = step;
  const busyRef = useRef(busy);
  busyRef.current = busy;

  const cleanupMeter = useCallback(() => {
    if (meterTimerRef.current !== null) {
      window.clearInterval(meterTimerRef.current);
      meterTimerRef.current = null;
    }
    if (audioCtxRef.current) {
      try {
        void audioCtxRef.current.close();
      } catch {
        // ignore
      }
      audioCtxRef.current = null;
    }
  }, []);

  const stopMediaAndAudio = useCallback(() => {
    reqIdRef.current += 1;
    recAttemptRef.current += 1;
    cleanupMeter();
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.onstop = null;
      try {
        recorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    recorderRef.current = null;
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
    setRecording(false);
    setSpeaking(false);
  }, [cleanupMeter]);

  const speakAgent = useCallback(
    async (text: string, langCode: string, reqId: number) => {
      if (mutedRef.current || !hasConsent || sarvamMode !== "live") return;
      try {
        setSpeaking(true);
        const tts = await synthesizeTts(text, {
          languageCode: langCode,
          translate: false,
        });
        if (!mountedRef.current || reqId !== reqIdRef.current || mutedRef.current) return;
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
          if (mountedRef.current && reqId === reqIdRef.current) setSpeaking(false);
        };
        audio.onerror = () => {
          if (audioRef.current === audio) {
            audio.onended = null;
            audio.onerror = null;
            audioRef.current = null;
          }
          if (mountedRef.current && reqId === reqIdRef.current) setSpeaking(false);
        };
        await audio.play();
      } catch {
        if (mountedRef.current && reqId === reqIdRef.current) setSpeaking(false);
      }
    },
    [hasConsent, sarvamMode]
  );

  // Start call session & timer when opened
  useEffect(() => {
    if (!open) {
      stopMediaAndAudio();
      return;
    }
    mountedRef.current = true;
    setStep("readiness");
    setMessages([]);
    setUserTurns([]);
    setDraft("");
    setCallSec(0);
    setError(null);
    setPainFlagged(false);
    setCompleting(false);

    const timer = window.setInterval(() => {
      setCallSec((s) => s + 1);
    }, 1000);

    const reqId = ++reqIdRef.current;
    setBusy(true);
    fetchVoiceAgentStatus()
      .then((st) => {
        if (mountedRef.current) setAgentStatus(st);
      })
      .catch(() => {
        if (mountedRef.current) setAgentStatus(null);
      });
    checkinTurn({ step: "readiness", language_code: preferredLanguage })
      .then((res) => {
        if (!mountedRef.current || reqId !== reqIdRef.current) return;
        setMessages([{ role: "agent", text: res.agent_reply }]);
        void speakAgent(res.agent_reply, res.language_code, reqId);
      })
      .catch((e) => {
        if (mountedRef.current && reqId === reqIdRef.current) {
          setError(e instanceof Error ? e.message : "Could not start check-in call.");
        }
      })
      .finally(() => {
        if (mountedRef.current && reqId === reqIdRef.current) setBusy(false);
      });

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        stopMediaAndAudio();
        onCloseRef.current();
      }
    };
    window.addEventListener("keydown", onKeyDown);

    return () => {
      mountedRef.current = false;
      window.clearInterval(timer);
      window.removeEventListener("keydown", onKeyDown);
      stopMediaAndAudio();
    };
  }, [open, preferredLanguage, speakAgent, stopMediaAndAudio]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, busy]);

  if (!open) return null;

  const submitUserTurn = async (rawText: string, bypassBusyCheck = false) => {
    const cleaned = rawText.trim();
    const currentStep = stepRef.current;
    if (!cleaned || (!bypassBusyCheck && busyRef.current) || completing || currentStep === "done") return;
    const reqId = ++reqIdRef.current;
    setDraft("");
    setError(null);
    setMessages((prev) => [...prev, { role: "user", text: cleaned }]);
    setUserTurns((prev) => [...prev, cleaned]);
    busyRef.current = true;
    setBusy(true);
    try {
      const res = await checkinTurn({
        step: currentStep,
        user_text: cleaned,
        language_code: preferredLanguage,
      });
      if (!mountedRef.current || reqId !== reqIdRef.current) return;
      const isPain = Boolean(res.triage?.pain_risk);
      if (isPain) setPainFlagged(true);
      setMessages((prev) => [
        ...prev,
        { role: "agent", text: res.agent_reply, painRisk: isPain },
      ]);
      stepRef.current = res.next_step;
      setStep(res.next_step);
      void speakAgent(res.agent_reply, res.language_code, reqId);
    } catch (e) {
      if (mountedRef.current && reqId === reqIdRef.current) {
        setError(e instanceof Error ? e.message : "Could not process check-in turn.");
      }
    } finally {
      if (mountedRef.current && reqId === reqIdRef.current) {
        busyRef.current = false;
        setBusy(false);
      }
    }
  };

  const toggleMic = async () => {
    if (recording) {
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    if (!hasConsent) {
      onRequireConsent();
      return;
    }
    if (sarvamMode !== "live") {
      setError("Voice input is unavailable in Manual Fallback mode. Type your reply below.");
      return;
    }
    if (startingRef.current || busy || completing || step === "done") return;
    startingRef.current = true;
    const attemptId = ++recAttemptRef.current;
    setError(null);
    setHeardHint(null);
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
      setSpeaking(false);
    }
    let stream: MediaStream | null = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      if (!mountedRef.current || attemptId !== recAttemptRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      streamRef.current = stream;

      // Mirror MicBar RMS silence detection so fan hum / silence never gets uploaded
      peakLevelRef.current = 0;
      sampledRef.current = false;
      try {
        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new AudioCtx();
        audioCtxRef.current = ctx;
        if (ctx.state === "suspended") await ctx.resume();
        if (!mountedRef.current || attemptId !== recAttemptRef.current) {
          cleanupMeter();
          stream.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
          return;
        }
        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        const buf = new Uint8Array(analyser.fftSize);
        meterTimerRef.current = window.setInterval(() => {
          sampledRef.current = true;
          analyser.getByteTimeDomainData(buf);
          let sumSq = 0;
          for (let i = 0; i < buf.length; i++) {
            const v = (buf[i] - 128) / 128;
            sumSq += v * v;
          }
          const rms = Math.sqrt(sumSq / buf.length);
          if (rms > peakLevelRef.current) peakLevelRef.current = rms;
        }, 100);
      } catch {
        peakLevelRef.current = 1;
      }

      if (!mountedRef.current || attemptId !== recAttemptRef.current) {
        cleanupMeter();
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        return;
      }

      const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
      const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported?.(t)) || "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        cleanupMeter();
        stream?.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        if (!mountedRef.current) return;
        if (sampledRef.current && peakLevelRef.current < 0.015) {
          setError("No voice detected. Speak closer to the mic or type your reply below.");
          return;
        }
        const actualMime = (recorder.mimeType || "audio/webm").split(";")[0];
        const ext = actualMime.includes("mp4") ? "mp4" : "webm";
        const blob = new Blob(chunksRef.current, { type: actualMime });
        if (blob.size < 1500) {
          setError("Recording was too short or silent. Speak clearly for 2+ seconds or type your reply.");
          return;
        }
        const reqId = reqIdRef.current;
        busyRef.current = true;
        setBusy(true);
        try {
          // Use live-verified Saaras v4 codemix STT with the user's selected language
          const res = await transcribeAudioBlob(blob, `checkin.${ext}`, preferredLanguage || "unknown");
          if (!mountedRef.current || reqId !== reqIdRef.current) return;
          busyRef.current = false;
          setBusy(false);
          const transcriptText = (res.transcript || "").trim();
          if (transcriptText) {
            setDraft(transcriptText);
            setHeardHint(transcriptText);
          } else {
            setError("Didn't catch clear speech — try speaking closer or typing your reply.");
          }
        } catch (err) {
          if (mountedRef.current && reqId === reqIdRef.current) {
            busyRef.current = false;
            setBusy(false);
            setError(err instanceof Error ? err.message : "Voice transcription failed.");
          }
        }
      };
      recorderRef.current = recorder;
      recorder.start(250);
      setRecording(true);
    } catch {
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (mountedRef.current) setError("Microphone unavailable. You can type your reply below.");
    } finally {
      startingRef.current = false;
    }
  };

  const handleFinishAndReview = async () => {
    if (userTurns.length === 0) {
      stopMediaAndAudio();
      onClose();
      return;
    }
    if (!hasConsent) {
      onRequireConsent();
      return;
    }
    stopMediaAndAudio();
    const reqId = ++reqIdRef.current;
    setCompleting(true);
    setError(null);
    try {
      const res = await checkinComplete(userTurns);
      if (!mountedRef.current || reqId !== reqIdRef.current) return;
      if (res.status === "pending" && res.proposal) {
        onComplete(res);
        onClose();
      } else {
        setError(res.error || "Could not extract structured updates from the call. Try adding details manually.");
      }
    } catch (e) {
      if (!mountedRef.current || reqId !== reqIdRef.current) return;
      setError(e instanceof Error ? e.message : "Could not finalize check-in call.");
    } finally {
      if (mountedRef.current && reqId === reqIdRef.current) setCompleting(false);
    }
  };

  const activeIdx = step === "done" ? 3 : STEP_META.findIndex((s) => s.id === step);
  const orbState = recording ? "Listening…" : speaking ? "Speaking…" : busy ? "Thinking…" : step === "done" ? "Ready to Review" : "Your turn";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="RIPPLE Check-In Call Voice Agent"
    >
      <div className="relative flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl bg-surface">
        {/* Top Call Header */}
        <div className="flex items-center justify-between border-b border-hairline px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-2 w-2 rounded-full bg-sage" />
            <span className="text-xs font-semibold tracking-wide text-ink">
              Check-In Call · {preferredLanguageLabel}
            </span>
            <span className="rounded bg-surface-inner px-2 py-0.5 text-[11px] font-medium text-ink-muted tabular-nums">
              {formatTimer(callSec)}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => {
                setMuted((m) => {
                  const next = !m;
                  if (next && audioRef.current) {
                    audioRef.current.onended = null;
                    audioRef.current.onerror = null;
                    audioRef.current.pause();
                    audioRef.current = null;
                    setSpeaking(false);
                  }
                  return next;
                });
              }}
              aria-label={muted ? "Unmute agent voice" : "Mute agent voice"}
              className="rounded-full border border-hairline p-1.5 text-ink-muted hover:text-champagne"
            >
              {muted ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => {
                stopMediaAndAudio();
                onClose();
              }}
              aria-label="Close check-in call"
              className="rounded-full border border-hairline p-1.5 text-ink-muted hover:text-champagne"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Voice Orb + Step Progress */}
        <div className="flex flex-col items-center gap-2 border-b border-hairline bg-rail px-5 py-4">
          <div
            className={`flex h-16 w-16 items-center justify-center rounded-full border-2 transition-colors duration-200 ${
              recording
                ? "border-danger bg-danger/15"
                : speaking
                ? "border-ember bg-ember/15"
                : step === "done"
                ? "border-sage bg-sage/15"
                : "border-ember/40 bg-surface-inner"
            }`}
          >
            {recording ? (
              <Mic className="h-7 w-7 text-danger" />
            ) : busy || completing ? (
              <Loader2 className="h-7 w-7 text-ember animate-spin" />
            ) : step === "done" ? (
              <CheckCircle2 className="h-7 w-7 text-sage" />
            ) : (
              <PhoneCall className="h-6 w-6 text-ink" />
            )}
          </div>
          <p className="text-[11px] font-medium text-ink-muted">{orbState}</p>

          <div className="mt-1 flex flex-wrap items-center justify-center gap-2 text-[10px] font-semibold uppercase tracking-wider">
            {STEP_META.map((s, idx) => (
              <span
                key={s.id}
                className={`rounded-full px-2.5 py-0.5 ${
                  idx < activeIdx
                    ? "bg-sage/15 text-sage"
                    : idx === activeIdx
                    ? "border border-ember/50 bg-ember/15 text-champagne"
                    : "bg-surface-inner text-ink-muted/60"
                }`}
              >
                {idx + 1}. {s.label}
              </span>
            ))}
          </div>

          {painFlagged && (
            <div className="mt-1 inline-flex items-center gap-1.5 rounded bg-danger/15 px-3 py-0.5 text-[11px] font-semibold text-danger">
              <AlertTriangle className="h-3 w-3" />
              Pain signal flagged — awaits your confirmation
            </div>
          )}
          {agentStatus?.mode === "live" && agentStatus.phone_number && (
            <div className="mt-1 flex flex-wrap items-center justify-center gap-2 rounded-md bg-surface-inner px-3 py-1.5 text-[11px] text-ink-muted">
              <span className="inline-flex h-1.5 w-1.5 rounded-full bg-sage" />
              <span>Samvaad live line</span>
              <a
                href={`tel:${agentStatus.phone_number.replace(/[^+0-9()-]/g, "")}`}
                className="font-semibold text-ink tabular-nums hover:text-ember"
              >
                {agentStatus.phone_number}
              </a>
              <span className="text-ink-muted/60">· EN / தமிழ் / हि</span>
            </div>
          )}
        </div>

        {/* Live Transcript */}
        <div ref={scrollRef} className="flex-1 space-y-2.5 overflow-y-auto px-5 py-4">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                  m.role === "user"
                    ? "bg-ember/20 text-champagne border border-ember/30"
                    : "bg-surface-inner text-ink border border-hairline"
                }`}
              >
                <p className="mb-0.5 text-[9px] font-semibold uppercase tracking-wider text-ink-muted">
                  {m.role === "user" ? "You" : "RIPPLE Agent"}
                </p>
                {m.text}
              </div>
            </div>
          ))}
          {error && (
            <div className="rounded-xl border border-danger/40 bg-danger/10 px-3 py-2 text-[11px] text-danger">
              {error}
            </div>
          )}
        </div>

        {/* Call Controls */}
        <div className="border-t border-hairline bg-rail px-5 py-3.5">
          {step !== "done" ? (
            <div className="space-y-2.5">
              {heardHint && (
                <p className="rounded-lg bg-surface-inner px-3 py-1.5 text-[11px] text-ink-muted">
                  Heard: <span className="text-ink">&ldquo;{heardHint}&rdquo;</span> — tap Send or edit below.
                </p>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setHeardHint(null);
                  void submitUserTurn(draft);
                }}
                className="flex items-center gap-2"
              >
                <input
                  type="text"
                  aria-label="Reply to check-in agent"
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  disabled={busy || recording || completing}
                  placeholder="Speak with mic or type your reply…"
                  className="flex-1 rounded-full border border-hairline bg-surface-inner px-4 py-2 text-xs text-ink placeholder:text-ink-muted/60 focus:border-ember/50 focus:outline-none disabled:opacity-50"
                />
                <button
                  type="submit"
                  disabled={!draft.trim() || busy || recording || completing}
                  aria-label="Send reply"
                  className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-ember/40 bg-ember/15 text-champagne hover:bg-ember/25 disabled:opacity-40"
                >
                  <Send className="h-3.5 w-3.5" />
                </button>
              </form>

              <div className="flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => void toggleMic()}
                  disabled={busy || completing}
                  className={`inline-flex flex-1 items-center justify-center gap-2 rounded-full px-4 py-2.5 text-xs font-semibold transition ${
                    recording
                      ? "bg-danger text-[#140A09]"
                      : "bg-ember text-[#140E05] hover:bg-ember/90"
                  } disabled:opacity-45`}
                >
                  {recording ? <Square className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                  {recording ? "Stop recording" : "Speak Reply"}
                </button>
                <button
                  type="button"
                  onClick={() => void handleFinishAndReview()}
                  disabled={completing}
                  className="inline-flex items-center justify-center gap-1.5 rounded-full border border-danger/45 bg-danger/10 px-4 py-2.5 text-xs font-semibold text-danger hover:bg-danger/20 disabled:opacity-45"
                >
                  <PhoneOff className="h-3.5 w-3.5" />
                  {userTurns.length > 0 ? "Finish" : "End"}
                </button>
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void handleFinishAndReview()}
                disabled={completing}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-sage px-4 py-2.5 text-xs font-semibold text-[#140E05] hover:bg-sage/90 disabled:opacity-50"
              >
                {completing ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                )}
                {completing ? "Preparing Confirmation Card…" : "Review & Confirm Updates"}
              </button>
              <button
                type="button"
                onClick={() => {
                  stopMediaAndAudio();
                  onClose();
                }}
                aria-label="Discard call"
                className="rounded-full border border-hairline px-4 py-2.5 text-xs text-ink-muted hover:text-champagne"
              >
                Cancel
              </button>
            </div>
          )}
          <p className="mt-2 text-center text-[11px] text-ink-muted">
            Nothing changes until you review and confirm.
          </p>
        </div>
      </div>
    </div>
  );
};
