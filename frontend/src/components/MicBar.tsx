import React, { useEffect, useRef, useState } from "react";
import { MessageSquare, Mic, Moon, Sparkles, Square, UserRound } from "lucide-react";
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
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
    };
  }, []);

  const stopRecording = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setRecording(false);
  };

  const startRecording = async () => {
    if (!ensureConsent()) return;
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Microphone API unavailable in this browser. Type or tap a sample chip.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
      const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported?.(t)) || "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorderRef.current = recorder;

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const type = recorder.mimeType || mimeType || "audio/webm";
        const ext = type.includes("mp4") ? "mp4" : "webm";
        const blob = new Blob(chunksRef.current, { type });
        if (blob.size < 200) {
          setError("Recording was too short. Please try again or type.");
          return;
        }
        setTranscribing(true);
        try {
          const res = await transcribeAudioBlob(blob, `ripple.${ext}`);
          onTranscriptChange(res.transcript);
        } catch (e) {
          setError(e instanceof Error ? e.message : "Transcription failed. You can type instead.");
        } finally {
          setTranscribing(false);
          setSeconds(0);
        }
      };

      recorder.start();
      setRecording(true);
      setSeconds(0);
      let elapsed = 0;
      timerRef.current = window.setInterval(() => {
        elapsed += 1;
        if (elapsed >= 29) {
          stopRecording();
          setSeconds(29);
          return;
        }
        setSeconds(elapsed);
      }, 1000);
    } catch {
      setError("Microphone permission denied. Type your update or tap a sample chip.");
    }
  };

  return (
    <div className="space-y-3">
      {showChips && (
        <div className="flex flex-wrap items-center justify-center gap-2.5 sm:justify-start">
          {SAMPLE_CHIPS.map(({ icon: Icon, text }) => (
            <button
              key={text}
              type="button"
              onClick={() => onTranscriptChange(text)}
              className="inline-flex min-h-[36px] items-center gap-2 rounded-full border border-white/10 bg-[#111917] px-3.5 py-1.5 text-xs text-ink transition hover:border-volt/50 hover:bg-[#16221E]"
            >
              <Icon className="h-3.5 w-3.5 text-volt" />
              <span>{text}</span>
            </button>
          ))}
        </div>
      )}

      <div className="flex items-center gap-2.5">
        <button
          type="button"
          onClick={recording ? stopRecording : startRecording}
          disabled={disabled || transcribing || parsing}
          aria-label={recording ? "Stop recording" : "Start push-to-talk recording"}
          className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-full font-semibold transition ${
            recording
              ? "bg-red-500 text-white shadow-[0_0_20px_rgba(239,68,68,0.5)]"
              : "volt-glow bg-volt text-[#0A0F0D] hover:bg-volt-hover disabled:opacity-40"
          }`}
        >
          {recording ? <Square className="h-4 w-4" /> : <Mic className="h-5 w-5" />}
        </button>

        <div className="flex min-h-[52px] flex-1 items-center gap-2 rounded-full border border-white/10 bg-[#0D1312] pl-4 pr-1.5 focus-within:border-volt/50">
          <input
            type="text"
            value={transcript}
            onChange={(e) => onTranscriptChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && transcript.trim() && !parsing && !recording && !transcribing) {
                if (!ensureConsent()) return;
                onParse();
              }
            }}
            placeholder={
              recording
                ? `Recording… ${seconds}s / 29s`
                : transcribing
                ? "Transcribing Tanglish via Saaras v4…"
                : "Tell me what changed today..."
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
            disabled={!transcript.trim() || parsing || recording || transcribing}
            className="inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-full bg-volt px-5 py-2 text-sm font-semibold text-[#0A0F0D] transition hover:bg-volt-hover disabled:opacity-40"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>{parsing ? "Parsing..." : "Parse"}</span>
          </button>
        </div>
      </div>

      {error && <p className="text-xs text-danger">{error}</p>}
    </div>
  );
};
