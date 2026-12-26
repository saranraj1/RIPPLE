import React, { useEffect, useRef, useState } from "react";
import { Check, Copy, Loader2, MessageSquare, Send } from "lucide-react";
import { askNutritionAgent } from "../services/api";
import { SimpleMarkdown } from "./SimpleMarkdown";

const QUICK_PROMPTS = [
  "Compare dal, paneer, and soya chunks for a ₹65 lunch by protein per ₹1.",
  "My food log shows 0.4 mcg B12 today. Am I deficient?",
];

export const NutritionAgentCard: React.FC = () => {
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<string | null>(null);
  const [meta, setMeta] = useState<{ latencyMs: number; mode: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const copyTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

  const submit = async (raw: string) => {
    const cleaned = raw.trim();
    if (cleaned.length < 3 || busy) return;
    setQuestion(cleaned);
    setBusy(true);
    setError(null);
    setReply(null);
    setMeta(null);
    setCopied(false);
    try {
      const res = await askNutritionAgent(cleaned);
      if (res.ok && res.reply) {
        setReply(res.reply);
        setMeta({ latencyMs: res.latency_ms, mode: res.mode });
      } else {
        setError(res.error || "Research agent is unavailable right now.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reach research agent.");
    } finally {
      setBusy(false);
    }
  };

  const handleCopy = async () => {
    if (!reply) return;
    try {
      await navigator.clipboard.writeText(reply);
      setCopied(true);
      if (copyTimerRef.current) window.clearTimeout(copyTimerRef.current);
      copyTimerRef.current = window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <section className="rounded-xl bg-surface p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-ink">Ask Nutrition &amp; Safety Agent</h2>
          <p className="text-xs text-ink-muted">
            Read-only Sarvam Managed Agent — enforces NULL ≠ 0, ₹180/day budget, and no medical diagnoses.
          </p>
        </div>
        <span className="rounded-md bg-surface-inner px-2 py-0.5 text-[10px] font-medium text-ink-muted">
          Read-only · Zero DB writes
        </span>
      </div>

      <div className="mb-3 flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((preset) => (
          <button
            key={preset}
            type="button"
            disabled={busy}
            onClick={() => void submit(preset)}
            className="rounded-md bg-surface-inner px-2.5 py-1.5 text-left text-[11px] text-ink-muted transition hover:text-ink disabled:opacity-50"
          >
            {preset}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void submit(question);
        }}
        className="flex items-center gap-2"
      >
        <input
          type="text"
          aria-label="Ask nutrition and safety agent"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
          placeholder="Ask about protein/₹, diet swaps, or nutrient limits…"
          className="flex-1 rounded-md border border-hairline bg-surface-inner px-3 py-2 text-xs text-ink placeholder:text-ink-muted/60 focus:border-ember/50 focus:outline-none disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={busy || question.trim().length < 3}
          aria-label="Ask research agent"
          className="inline-flex h-9 items-center gap-1.5 rounded-md bg-ember px-3 text-xs font-semibold text-[#140E05] hover:bg-ember/90 disabled:opacity-45"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
          Ask
        </button>
      </form>

      {busy && (
        <p className="mt-3 flex items-center gap-2 rounded-lg bg-surface-inner px-3 py-2 text-xs text-ink-muted">
          <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-ember" />
          <span>Thinking… usually takes 4–7 seconds.</span>
        </p>
      )}

      {error && (
        <p className="mt-3 rounded-lg bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p>
      )}

      {reply && (
        <div className="mt-4 rounded-xl border border-hairline bg-surface-inner/80 p-4 sm:p-5">
          <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-2.5 text-[11px] text-ink-muted">
            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
              <MessageSquare className="h-3.5 w-3.5 text-sage" />
              ripple-nutrition-safety
            </span>
            <div className="flex items-center gap-2.5">
              {meta && (
                <span className="tabular-nums text-ink-muted">
                  {(meta.latencyMs / 1000).toFixed(1)}s
                </span>
              )}
              <button
                type="button"
                onClick={handleCopy}
                aria-label="Copy agent reply"
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[10px] font-medium transition ${
                  copied
                    ? "bg-sage-soft text-sage"
                    : "bg-surface text-ink-muted hover:text-ink"
                }`}
              >
                {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>
            </div>
          </div>

          <SimpleMarkdown content={reply} />

          <p className="mt-4 border-t border-hairline pt-2.5 text-[10px] text-ink-muted">
            Estimates only · Verify local prices &amp; food labels before logging.
          </p>
        </div>
      )}
    </section>
  );
};
