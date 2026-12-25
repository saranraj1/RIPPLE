import React, { useEffect, useRef, useState } from "react";
import { Mic, Send, Square } from "lucide-react";
import { transcribeAudioBlob } from "../services/api";

const SAMPLE_CHIPS = [
  "Morning moonu idli sambar, dinner-க்கு 70 rupees தான்.",
  "Slept only 5 hours, legs romba sore. Today 30 minutes தான் இருக்கு.",
  "My right shoulder hurts when I press overhead.",
];

interface Props {
  transcript: string;
  onTranscriptChange: (value: string) => void;
  onParse: () => void;
  parsing: boolean;
  disabled?: boolean;
  ensureConsent: () => boolean;
}

export const MicBar: React.FC<Props> = ({
  transcript,
  onTranscriptChange,
  onParse,
  parsing,
  disabled,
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
      setError("Microphone API unavailable in this browser. Type or tap a sample chip below.");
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
    <div className="rounded-2xl border border-border bg-surface p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap gap-2">
        {SAMPLE_CHIPS.map((chip) => (
          <button
            key={chip}
            type="button"
            onClick={() => onTranscriptChange(chip)}
            className="rounded-full border border-border bg-surface-muted px-3 py-1.5 text-left text-xs text-ink hover:border-accent hover:bg-accent-soft"
          >
            {chip}
          </button>
        ))}
      </div>

      <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <button
          type="button"
          onClick={recording ? stopRecording : startRecording}
          disabled={disabled || transcribing || parsing}
          aria-label={recording ? "Stop recording" : "Start push-to-talk recording"}
          className={`flex min-h-[44px] items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition sm:w-auto ${
            recording
              ? "bg-red-600 text-white hover:bg-red-700"
              : "bg-accent text-white hover:opacity-95 disabled:opacity-40"
          }`}
        >
          {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          <span>
            {recording ? `Stop (${seconds}s)` : transcribing ? "Transcribing..." : "Speak"}
          </span>
        </button>

        <textarea
          rows={2}
          value={transcript}
          onChange={(e) => onTranscriptChange(e.target.value)}
          placeholder="Speak Tamil/English or type here (e.g. Morning moonu idli sambar, dinner 70 rupees)..."
          aria-live="polite"
          className="min-h-[44px] flex-1 resize-none rounded-xl border border-border bg-canvas px-3 py-2 text-sm text-ink outline-none focus:border-accent"
        />

        <button
          type="button"
          onClick={() => {
            if (!ensureConsent()) return;
            onParse();
          }}
          disabled={!transcript.trim() || parsing || recording || transcribing}
          className="flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-ink px-4 py-2.5 text-sm font-medium text-white transition disabled:opacity-40"
        >
          <Send className="h-4 w-4" />
          <span>{parsing ? "Parsing..." : "Parse"}</span>
        </button>
      </div>

      {error && <p className="mt-2 text-xs text-red-700">{error}</p>}
    </div>
  );
};
