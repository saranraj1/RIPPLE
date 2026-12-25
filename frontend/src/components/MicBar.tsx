import React, { useEffect, useRef, useState } from "react";
import { ArrowUp, MessageSquare, Mic, Moon, Square, UserRound } from "lucide-react";
import { transcribeAudioBlob } from "../services/api";

const SAMPLE_CHIPS = [
  { icon: MessageSquare, text: "நேத்து chest, 30 min, ₹70 dinner" },
  { icon: Moon, text: "5h sleep, legs sore" },
  { icon: UserRound, text: "Right shoulder hurts" },
];

interface Props {
  transcript: string;
  onTranscriptChange: (value: string) => void;
  onParse: () => void;
  parsing: boolean;
  disabled?: boolean;
  showChips?: boolean;
  ensureConsent: () => boolean;
}

export const MicBar: React.FC<Props> = ({
  transcript,
  onTranscriptChange,
  onParse,
  parsing,
  disabled,
  showChips = true,
  ensureConsent,
}) => {
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [micLevel, setMicLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const mountedRef = useRef(true);
  const startingRef = useRef(false);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const meterTimerRef = useRef<number | null>(null);
  const peakLevelRef = useRef<number>(0);
  const sampledRef = useRef<boolean>(false);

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
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      startingRef.current = false;
      setError("Microphone API unavailable in this browser. Type or tap a sample chip.");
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
        setError("Microphone permission denied. Type your update or tap a sample chip.");
      }
      return;
    }

    if (!mountedRef.current) {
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
        // Fallback if Web Audio API is unavailable
        peakLevelRef.current = 1;
      }

      if (!mountedRef.current) {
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
          setError(
            "No voice detected from your microphone (muted or wrong input device). Check mic settings and try again, or type below."
          );
          setSeconds(0);
          return;
        }
        const type = recorder.mimeType || mimeType || "audio/webm";
        const ext = type.includes("mp4") ? "mp4" : "webm";
        const blob = new Blob(chunksRef.current, { type });
        if (blob.size < 200) {
          setError("Recording was too short. Please try again or type.");
          setSeconds(0);
          return;
        }
        setTranscribing(true);
        try {
          const res = await transcribeAudioBlob(blob, `ripple.${ext}`);
          if (mountedRef.current) {
            onTranscriptChange(res.transcript);
          }
        } catch (e) {
          if (mountedRef.current) {
            setError(e instanceof Error ? e.message : "Transcription failed. You can type instead.");
          }
        } finally {
          if (mountedRef.current) {
            setTranscribing(false);
            setSeconds(0);
          }
        }
      };

      // 250ms timeslice flushes Opus frames reliably across Chromium / embedded browsers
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
        setError("Could not start audio recorder in this browser. Please type your update or tap a sample chip.");
        setRecording(false);
      }
    }
  };

  return (
    <div className="space-y-2.5">
      {showChips && (
        <div className="no-scrollbar flex items-center gap-2 overflow-x-auto pb-0.5 sm:flex-wrap sm:overflow-visible">
          {SAMPLE_CHIPS.map(({ icon: Icon, text }) => (
            <button
              key={text}
              type="button"
              disabled={disabled}
              onClick={() => onTranscriptChange(text)}
              className="inline-flex min-h-[34px] shrink-0 flex-nowrap items-center gap-2 rounded-md bg-surface-inner px-3 py-1.5 text-xs leading-normal text-ink transition hover:bg-surface disabled:opacity-40"
            >
              <Icon className="h-3.5 w-3.5 shrink-0 text-ink-muted" />
              <span className="whitespace-nowrap">{text}</span>
            </button>
          ))}
        </div>
      )}

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={recording ? stopRecording : startRecording}
          disabled={disabled || transcribing || parsing}
          aria-label={recording ? "Stop recording" : "Start push-to-talk recording"}
          aria-pressed={recording}
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full font-semibold transition ${
            recording
              ? "bg-danger text-[#140A09]"
              : "bg-surface-inner text-ember hover:bg-ember hover:text-[#140E05] disabled:opacity-40"
          }`}
        >
          {recording ? <Square className="h-4 w-4" /> : <Mic className="h-5 w-5" />}
        </button>

        <div className="flex min-h-[46px] flex-1 items-center gap-2 rounded-full bg-surface-inner pl-4 pr-1.5 focus-within:ring-1 focus-within:ring-ember">
          <input
            type="text"
            value={transcript}
            onChange={(e) => onTranscriptChange(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !disabled &&
                transcript.trim() &&
                !parsing &&
                !recording &&
                !transcribing
              ) {
                if (!ensureConsent()) return;
                onParse();
              }
            }}
            disabled={disabled}
            placeholder={
              disabled
                ? "Manual mode active"
                : recording
                ? micLevel > 0.08
                  ? `Listening… ${seconds}s / 29s`
                  : `Recording (${seconds}s) — speak closer`
                : transcribing
                ? "Transcribing…"
                : "Sleep, pain, time, or budget…"
            }
            aria-live="polite"
            className="min-w-0 flex-1 bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
          />

          <button
            type="button"
            onClick={() => {
              if (!ensureConsent()) return;
              onParse();
            }}
            disabled={disabled || !transcript.trim() || parsing || recording || transcribing}
            className="inline-flex min-h-[36px] shrink-0 items-center gap-1 rounded-full bg-ember px-4 py-1.5 text-xs font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:opacity-40 sm:px-5 sm:text-sm"
          >
            <span>{parsing ? "Updating…" : "Update"}</span>
            {!parsing && <ArrowUp className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {error && <p className="text-xs text-danger">{error}</p>}
    </div>
  );
};
