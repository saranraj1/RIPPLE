import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowUp,
  Clock,
  Home,
  Keyboard,
  Mic,
  Moon,
  PhoneCall,
  Square,
  Wallet,
} from "lucide-react";
import { transcribeAudioBlob } from "../services/api";
import { t } from "../i18n/uiStrings";

interface Props {
  transcript: string;
  onTranscriptChange: (value: string) => void;
  onParse: () => void;
  onQuickRipple?: (
    body: { gym_ok?: boolean; time_min?: number; budget_inr?: number },
    labelText: string
  ) => void;
  onOpenCheckInCall?: () => void;
  expandTextSignal?: number;
  parsing: boolean;
  disabled?: boolean;
  showChips?: boolean;
  languageCode?: string;
  uiLang?: string;
  ensureConsent: () => boolean;
}

export const MicBar: React.FC<Props> = ({
  transcript,
  onTranscriptChange,
  onParse,
  onQuickRipple,
  onOpenCheckInCall,
  expandTextSignal = 0,
  parsing,
  disabled,
  showChips = true,
  languageCode = "unknown",
  uiLang = "en-IN",
  ensureConsent,
}) => {
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [micLevel, setMicLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [textOpen, setTextOpen] = useState(false);
  const textInputRef = useRef<HTMLTextAreaElement | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const mountedRef = useRef(true);
  const startingRef = useRef(false);
  const recordingAttemptRef = useRef(0);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const meterTimerRef = useRef<number | null>(null);
  const peakLevelRef = useRef<number>(0);
  const sampledRef = useRef<boolean>(false);

  const showTextArea = textOpen || Boolean(transcript.trim()) || Boolean(error);

  useEffect(() => {
    if (expandTextSignal > 0) {
      setTextOpen(true);
      window.setTimeout(() => {
        textInputRef.current?.focus();
      }, 30);
    }
  }, [expandTextSignal]);

  const stopStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((tr) => tr.stop());
      streamRef.current = null;
    }
  };

  const cleanupMeter = () => {
    if (meterTimerRef.current) {
      window.clearInterval(meterTimerRef.current);
      meterTimerRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (mountedRef.current) {
      setMicLevel(0);
    }
  };

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      recordingAttemptRef.current += 1;
      if (timerRef.current) window.clearInterval(timerRef.current);
      cleanupMeter();
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        try {
          recorderRef.current.stop();
        } catch {
          // ignore already-stopped recorder
        }
      }
      stopStream();
    };
  }, []);

  const stopRecording = () => {
    recordingAttemptRef.current += 1;
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    cleanupMeter();
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      try {
        recorderRef.current.stop();
      } catch {
        stopStream();
      }
    } else {
      stopStream();
    }
    if (mountedRef.current) {
      setRecording(false);
    }
  };

  const startRecording = async () => {
    if (!ensureConsent()) return;
    if (startingRef.current || recording) return;
    startingRef.current = true;
    const attemptId = ++recordingAttemptRef.current;
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      startingRef.current = false;
      setError("Microphone API unavailable in this browser. Type your update below.");
      setTextOpen(true);
      return;
    }

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
    } catch {
      startingRef.current = false;
      if (mountedRef.current) {
        setError("Microphone permission denied. Type your update or tap a quick button.");
        setTextOpen(true);
      }
      return;
    }

    if (!mountedRef.current || attemptId !== recordingAttemptRef.current) {
      startingRef.current = false;
      stream.getTracks().forEach((tr) => tr.stop());
      return;
    }

    streamRef.current = stream;
    try {
      const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
      const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported?.(t)) || "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorderRef.current = recorder;
      peakLevelRef.current = 0;
      sampledRef.current = false;

      // Live RMS mic meter to detect muted/silent input before sending to Sarvam STT
      try {
        const ctx = new AudioContext();
        audioCtxRef.current = ctx;
        if (ctx.state === "suspended") {
          await ctx.resume();
        }
        if (!mountedRef.current || attemptId !== recordingAttemptRef.current) {
          startingRef.current = false;
          cleanupMeter();
          stopStream();
          return;
        }
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 512;
        src.connect(analyser);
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
          if (mountedRef.current) {
            setMicLevel(Math.min(1, rms * 5));
          }
        }, 100);
      } catch {
        peakLevelRef.current = 1;
      }

      if (!mountedRef.current || attemptId !== recordingAttemptRef.current) {
        startingRef.current = false;
        cleanupMeter();
        stopStream();
        return;
      }

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = async () => {
        cleanupMeter();
        stopStream();
        if (!mountedRef.current) return;
        if (sampledRef.current && peakLevelRef.current < 0.015) {
          setError("No voice detected from your microphone. Check mic settings or type below.");
          setTextOpen(true);
          setSeconds(0);
          return;
        }
        const type = recorder.mimeType || mimeType || "audio/webm";
        const ext = type.includes("mp4") ? "mp4" : "webm";
        const blob = new Blob(chunksRef.current, { type });
        if (blob.size < 200) {
          setError("Recording was too short. Please try again or type below.");
          setTextOpen(true);
          setSeconds(0);
          return;
        }
        setTranscribing(true);
        try {
          const res = await transcribeAudioBlob(blob, `ripple.${ext}`, languageCode || "unknown");
          if (mountedRef.current) {
            onTranscriptChange(res.transcript);
            setTextOpen(true);
          }
        } catch (e) {
          if (mountedRef.current) {
            setError(e instanceof Error ? e.message : "Transcription failed. You can type instead.");
            setTextOpen(true);
          }
        } finally {
          if (mountedRef.current) {
            setTranscribing(false);
            setSeconds(0);
          }
        }
      };

      recorder.start(250);
      startingRef.current = false;
      setRecording(true);
      setSeconds(0);
      let elapsed = 0;
      timerRef.current = window.setInterval(() => {
        elapsed += 1;
        if (elapsed >= 29) {
          stopRecording();
          if (mountedRef.current) setSeconds(29);
          return;
        }
        if (mountedRef.current) setSeconds(elapsed);
      }, 1000);
    } catch {
      startingRef.current = false;
      cleanupMeter();
      stopStream();
      if (mountedRef.current) {
        setError("Could not start audio recorder in this browser. Type your update below.");
        setTextOpen(true);
        setRecording(false);
      }
    }
  };

  const openTextWithSeed = (seed: string) => {
    onTranscriptChange(seed);
    setTextOpen(true);
    window.setTimeout(() => {
      textInputRef.current?.focus();
    }, 30);
  };

  return (
    <div className="space-y-2.5">
      {/* 1. Primary 1-Tap Quick Check-In Chips (horizontal scroll on mobile, zero overflow) */}
      {showChips && (
        <div className="no-scrollbar flex items-center gap-2 overflow-x-auto pb-0.5 sm:flex-wrap sm:overflow-visible">
          <button
            type="button"
            disabled={disabled || parsing}
            onClick={() => onQuickRipple?.({ time_min: 30 }, "30 min workout")}
            className="inline-flex min-h-[34px] shrink-0 items-center gap-1.5 rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface disabled:opacity-40"
          >
            <Clock className="h-3.5 w-3.5 shrink-0 text-ember" />
            <span className="whitespace-nowrap">{t(uiLang, "chip.30min")}</span>
          </button>
          <button
            type="button"
            disabled={disabled || parsing}
            onClick={() => onQuickRipple?.({ budget_inr: 70 }, "₹70 dinner budget")}
            className="inline-flex min-h-[34px] shrink-0 items-center gap-1.5 rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface disabled:opacity-40"
          >
            <Wallet className="h-3.5 w-3.5 shrink-0 text-ember" />
            <span className="whitespace-nowrap">{t(uiLang, "chip.70dinner")}</span>
          </button>
          <button
            type="button"
            disabled={disabled || parsing}
            onClick={() => onQuickRipple?.({ gym_ok: false }, "Home workout today")}
            className="inline-flex min-h-[34px] shrink-0 items-center gap-1.5 rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface disabled:opacity-40"
          >
            <Home className="h-3.5 w-3.5 shrink-0 text-ink-muted" />
            <span className="whitespace-nowrap">{t(uiLang, "chip.noGym")}</span>
          </button>
          <button
            type="button"
            disabled={disabled || parsing}
            onClick={() => openTextWithSeed("5h sleep, legs sore")}
            className="inline-flex min-h-[34px] shrink-0 items-center gap-1.5 rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface disabled:opacity-40"
          >
            <Moon className="h-3.5 w-3.5 shrink-0 text-ink-muted" />
            <span className="whitespace-nowrap">{t(uiLang, "chip.soreLegs")}</span>
          </button>
          <button
            type="button"
            disabled={disabled || parsing}
            onClick={() => openTextWithSeed("My shoulder hurts today")}
            className="inline-flex min-h-[34px] shrink-0 items-center gap-1.5 rounded-full bg-surface-inner px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-surface disabled:opacity-40"
          >
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-danger" />
            <span className="whitespace-nowrap">{t(uiLang, "chip.hurts")}</span>
          </button>
        </div>
      )}

      {/* 2. Compact Primary Voice Action Bar */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={recording ? stopRecording : startRecording}
          disabled={disabled || transcribing || parsing}
          aria-label={recording ? "Stop recording" : "Speak daily update"}
          aria-pressed={recording}
          className={`inline-flex min-h-[42px] flex-1 items-center justify-center gap-2 rounded-full px-4 text-xs font-semibold transition sm:flex-initial sm:px-5 sm:text-sm ${
            recording
              ? "bg-danger text-[#140A09]"
              : "bg-ember text-[#140E05] hover:bg-ember-hover disabled:opacity-40"
          }`}
        >
          {recording ? (
            <>
              <Square className="h-3.5 w-3.5 fill-current" />
              <span className="tabular-nums">
                Stop · {seconds}s / 29s
              </span>
              <span
                className="ml-1 inline-block h-1.5 w-10 overflow-hidden rounded-full bg-black/25"
                aria-hidden="true"
              >
                <span
                  className="block h-full rounded-full bg-[#140A09] transition-all duration-100"
                  style={{ width: `${Math.max(8, Math.round(micLevel * 100))}%` }}
                />
              </span>
            </>
          ) : (
            <>
              <Mic className="h-4 w-4 shrink-0" />
              <span>{transcribing ? "Transcribing…" : t(uiLang, "cta.speakUpdate")}</span>
            </>
          )}
        </button>

        {onOpenCheckInCall && (
          <button
            type="button"
            disabled={disabled || recording || transcribing}
            onClick={() => {
              if (!ensureConsent()) return;
              onOpenCheckInCall();
            }}
            className="inline-flex min-h-[42px] shrink-0 items-center gap-1.5 rounded-full bg-surface-inner px-3.5 text-xs font-medium text-ink transition hover:bg-surface disabled:opacity-40"
          >
            <PhoneCall className="h-3.5 w-3.5 text-ink-muted" />
            <span>{t(uiLang, "cta.checkInCall")}</span>
          </button>
        )}

        <button
          type="button"
          aria-expanded={showTextArea}
          onClick={() => {
            const next = !textOpen;
            setTextOpen(next);
            if (next) {
              window.setTimeout(() => textInputRef.current?.focus(), 30);
            }
          }}
          className="inline-flex min-h-[42px] shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-medium text-ink-muted transition hover:bg-surface-inner hover:text-ink"
        >
          <Keyboard className="h-3.5 w-3.5" />
          <span>{showTextArea ? t(uiLang, "cta.hideText") : t(uiLang, "cta.typeInstead")}</span>
        </button>
      </div>

      {/* 3. Quiet Collapsed Text Fallback (auto-expands on transcript, error, or Type instead) */}
      {showTextArea && (
        <div className="flex items-end gap-2 rounded-xl bg-surface-inner px-3 py-2 focus-within:ring-1 focus-within:ring-ember">
          <textarea
            ref={textInputRef}
            rows={1}
            value={transcript}
            onChange={(e) => onTranscriptChange(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !disabled &&
                transcript.trim() &&
                !parsing &&
                !recording &&
                !transcribing
              ) {
                e.preventDefault();
                if (!ensureConsent()) return;
                onParse();
              }
            }}
            disabled={disabled}
            placeholder={
              disabled
                ? "Manual mode active"
                : "Sleep, pain, time, budget — or 'Switch to Hindi'…"
            }
            aria-label="Type your daily update"
            aria-live="polite"
            className="max-h-24 min-h-[30px] min-w-0 flex-1 resize-none bg-transparent py-1 text-sm text-ink placeholder:text-ink-muted focus:outline-none"
          />
          <button
            type="button"
            onClick={() => {
              if (!ensureConsent()) return;
              onParse();
            }}
            disabled={disabled || !transcript.trim() || parsing || recording || transcribing}
            className="inline-flex min-h-[34px] shrink-0 items-center gap-1 rounded-lg bg-ember px-3.5 py-1 text-xs font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-40"
          >
            <span>{parsing ? "Checking…" : "Update"}</span>
            {!parsing && <ArrowUp className="h-3.5 w-3.5" />}
          </button>
        </div>
      )}

      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}
    </div>
  );
};
