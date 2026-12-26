import React, { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Dumbbell,
  Globe2,
  LogIn,
  Mic,
  ShieldCheck,
  Square,
  Utensils,
  X,
} from "lucide-react";
import { dictateVoice, getSavedSessionToken, loginAccount, parseOnboardingText, registerAccount } from "../services/api";
import type { DemoSessionResponse, LanguageOption } from "../types/api";

interface Props {
  open: boolean;
  languages: LanguageOption[];
  sarvamMode: "live" | "degraded_manual";
  onAuthenticated: (session: DemoSessionResponse) => void;
  onTryDemo: () => Promise<void>;
  onClose?: () => void;
}

const ALLERGEN_OPTIONS = ["dairy", "egg", "nuts", "soy", "gluten"];
const QUICK_LANGS = ["ta-IN", "hi-IN", "te-IN", "en-IN"];

export const OnboardingModal: React.FC<Props> = ({
  open,
  languages,
  sarvamMode,
  onAuthenticated,
  onTryDemo,
  onClose,
}) => {
  const [step, setStep] = useState<"welcome" | "step1" | "step2" | "reveal" | "login">("welcome");
  const [busy, setBusy] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [welcomeNote, setWelcomeNote] = useState<string | null>(null);
  const [createdSession, setCreatedSession] = useState<DemoSessionResponse | null>(null);

  // 1-sentence Sarvam 105B onboarding input
  const [introText, setIntroText] = useState("");
  const [dictating, setDictating] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);

  // Auth fields
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  // Profile fields
  const [label, setLabel] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState("ta-IN");
  const [goal, setGoal] = useState<"muscle_gain" | "fat_loss" | "general_fitness">("muscle_gain");
  const [experienceLevel, setExperienceLevel] = useState<"beginner" | "intermediate">("beginner");
  const [dietType, setDietType] = useState<"vegetarian" | "vegan" | "eggetarian" | "non_veg">("eggetarian");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [dinnerBudget, setDinnerBudget] = useState<string>("90");
  const [timeMin, setTimeMin] = useState<string>("40");
  const [gymOk, setGymOk] = useState(true);
  const [painInput, setPainInput] = useState("");
  const [consentSarvam, setConsentSarvam] = useState(true);

  const startingRef = useRef(false);
  const mountedRef = useRef(true);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  const stopDictation = () => {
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
    setDictating(false);
  };

  useEffect(() => {
    if (!open) {
      stopDictation();
      return;
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && onCloseRef.current) {
        onCloseRef.current();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      stopDictation();
    };
  }, []);

  if (!open) return null;

  const handleToggleDictate = async () => {
    if (dictating) {
      recorderRef.current?.stop();
      setDictating(false);
      return;
    }
    if (!consentSarvam || !getSavedSessionToken()) {
      setError(
        "Voice dictation uses Sarvam AI and requires an active account with consent. Type your intro below or finish setup first, then use voice inside the app."
      );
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
        setParsing(true);
        try {
          const res = await dictateVoice(
            blob,
            preferredLanguage,
            "First-time fitness onboarding intro: name, diet, dinner budget, workout time, gym access, injuries."
          );
          if (mountedRef.current && res.text) {
            setIntroText((prev) => (prev ? `${prev} ${res.text}` : res.text));
          }
        } catch (err) {
          if (mountedRef.current) {
            setError(err instanceof Error ? err.message : "Voice dictation failed.");
          }
        } finally {
          if (mountedRef.current) setParsing(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setDictating(true);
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

  const handleMagicParse = async () => {
    if (!introText.trim()) return;
    setParsing(true);
    setError(null);
    setWelcomeNote(null);
    try {
      const res = await parseOnboardingText(introText.trim(), preferredLanguage);
      if (!res.ok || !res.proposal) {
        setError(res.error || "Could not parse your intro. Pick your preferences below.");
        return;
      }
      const p = res.proposal;
      if (p.label) setLabel(p.label);
      if (p.preferred_language) setPreferredLanguage(p.preferred_language);
      if (p.goal) setGoal(p.goal);
      if (p.experience_level) setExperienceLevel(p.experience_level);
      if (p.diet_type) {
        setDietType(p.diet_type === "veg" ? "vegetarian" : p.diet_type);
      }
      if (p.allergens?.length) setAllergens(p.allergens);
      if (p.dinner_budget_inr != null) setDinnerBudget(String(Math.round(p.dinner_budget_inr)));
      if (p.time_min != null) setTimeMin(String(p.time_min));
      if (p.gym_ok != null) setGymOk(p.gym_ok);
      if (p.pain_regions?.length) setPainInput(p.pain_regions.join(", "));
      if (p.welcome_note) setWelcomeNote(p.welcome_note);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reach Sarvam 105B right now.");
    } finally {
      setParsing(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const session = await registerAccount({
        username: username.trim().toLowerCase(),
        password,
        label: label.trim() || username.trim(),
        preferred_language: preferredLanguage,
        goal,
        experience_level: experienceLevel,
        age: null,
        height_cm: null,
        weight_kg: null,
        diet_type: dietType,
        allergens,
        dinner_budget_inr: Number(dinnerBudget) || 90,
        gym_ok: gymOk,
        equipment: gymOk ? ["gym_full"] : ["bodyweight"],
        time_min: Number(timeMin) || 40,
        pain_regions: painInput
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        consent_sarvam: consentSarvam,
      });
      setCreatedSession(session);
      setStep("reveal");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create your account.");
    } finally {
      setBusy(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const session = await loginAccount(username.trim().toLowerCase(), password);
      onAuthenticated(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid username or passcode.");
    } finally {
      setBusy(false);
    }
  };

  const handleDemoClick = async () => {
    setBusy(true);
    setError(null);
    try {
      await onTryDemo();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start demo session.");
    } finally {
      setBusy(false);
    }
  };

  const toggleAllergen = (item: string) => {
    setAllergens((prev) => (prev.includes(item) ? prev.filter((x) => x !== item) : [...prev, item]));
  };

  const displayName = (createdSession?.label || label || username || "friend").split(" ")[0];
  const day1Plan = createdSession?.plan_bundle?.plan;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="onboarding-title"
        className="ripple-card max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-2xl p-6 sm:p-8"
      >
        {/* Minimal step dots for guided flow */}
        {(step === "step1" || step === "step2" || step === "reveal") && (
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-1.5">
              {["step1", "step2", "reveal"].map((s, idx) => {
                const active = step === s;
                const done =
                  (step === "step2" && idx === 0) ||
                  (step === "reveal" && idx < 2);
                return (
                  <span
                    key={s}
                    className={`h-1.5 rounded-full transition-all ${
                      active ? "w-7 bg-ember" : done ? "w-3 bg-sage" : "w-3 bg-white/15"
                    }`}
                  />
                );
              })}
            </div>
            <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-ink-muted">
              {step === "step1" ? "Step 1 of 3" : step === "step2" ? "Step 2 of 3" : "Your Day 1"}
            </span>
          </div>
        )}

        <div className="mb-5 flex items-start justify-between gap-3">
          <div>
            <h2
              id="onboarding-title"
              className="font-display text-3xl font-bold leading-tight text-ink sm:text-4xl"
            >
              {step === "welcome" && "Your plan should bend with your day."}
              {step === "step1" && "First, what should I call you?"}
              {step === "step2" && `Tell me your rhythm, ${label.trim().split(" ")[0] || "friend"}.`}
              {step === "reveal" && `Ready, ${displayName}.`}
              {step === "login" && "Welcome back."}
            </h2>
          </div>
          {onClose && step !== "reveal" && (
            <button
              type="button"
              aria-label="Close"
              onClick={onClose}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-hairline bg-surface-inner text-ink-muted hover:text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-xs text-danger">
            {error}
          </div>
        )}

        {/* WELCOME */}
        {step === "welcome" && (
          <div className="space-y-4">
            <p className="text-sm leading-relaxed text-ink-muted">
              Slept 5 hours? Only 20 minutes? ₹60 for dinner? RIPPLE adapts <span className="text-champagne">both</span> your workout and hostel meal together — in your Indian language.
            </p>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setError(null);
                setStep("step1");
              }}
              className="ember-glow flex min-h-[48px] w-full items-center justify-center gap-2 rounded-full bg-ember px-5 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover"
            >
              Build My Plan
              <ArrowRight className="h-4 w-4" />
            </button>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <button
                type="button"
                disabled={busy}
                onClick={handleDemoClick}
                className="flex min-h-[42px] items-center justify-center gap-2 rounded-lg bg-sage-soft px-4 text-xs font-semibold text-sage transition hover:bg-sage/20"
              >
                {busy ? "Loading…" : "Try Arun's Demo"}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setError(null);
                  setStep("login");
                }}
                className="flex min-h-[42px] items-center justify-center gap-2 rounded-full border border-hairline bg-surface-inner px-4 text-xs font-semibold text-champagne transition hover:border-ember/50"
              >
                <LogIn className="h-4 w-4" />
                Sign In
              </button>
            </div>
          </div>
        )}

        {/* STEP 1: Name & Language */}
        {step === "step1" && (
          <div className="space-y-5">
            <div>
              <label htmlFor="onboarding-name" className="mb-1.5 block text-xs font-medium text-champagne">Your Name</label>
              <input
                id="onboarding-name"
                type="text"
                autoFocus
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="e.g. Saran, Karthik, Priya"
                className="min-h-[46px] w-full rounded-2xl border border-hairline bg-surface-inner px-4 text-sm text-ink placeholder:text-ink-muted focus:border-ember focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="onboarding-language" className="mb-2 flex items-center gap-1.5 text-xs font-medium text-champagne">
                <Globe2 className="h-3.5 w-3.5 text-ember" />
                Voice &amp; Explanation Language
              </label>
              <div className="mb-2.5 grid grid-cols-2 gap-2 sm:grid-cols-4">
                {QUICK_LANGS.map((code) => {
                  const meta = languages.find((l) => l.code === code);
                  if (!meta) return null;
                  const active = preferredLanguage === code;
                  return (
                    <button
                      key={code}
                      type="button"
                      onClick={() => setPreferredLanguage(code)}
                      className={`min-h-[42px] rounded-xl border px-2 text-xs font-semibold transition ${
                        active
                          ? "border-ember bg-ember text-[#140E05]"
                          : "border-hairline bg-surface-inner text-champagne hover:border-ember/50"
                      }`}
                    >
                      {meta.native}
                    </button>
                  );
                })}
              </div>
              <select
                id="onboarding-language"
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value)}
                aria-label="All supported languages"
                className="min-h-[38px] w-full rounded-xl border border-hairline bg-canvas px-3 text-xs text-ink-muted focus:border-ember focus:outline-none"
              >
                {languages.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.native} — {l.label}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={() => {
                setError(null);
                if (!username && label.trim()) {
                  setUsername(
                    label
                      .trim()
                      .toLowerCase()
                      .replace(/[^a-z0-9_.-]+/g, "_")
                      .replace(/^_+|_+$/g, "")
                      .slice(0, 24)
                  );
                }
                setStep("step2");
              }}
              className="ember-glow flex min-h-[46px] w-full items-center justify-center gap-2 rounded-full bg-ember text-sm font-semibold text-[#140E05] hover:bg-ember-hover"
            >
              Continue
              <ArrowRight className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => setStep("welcome")}
              className="flex items-center gap-1 text-xs text-ink-muted hover:text-champagne"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back
            </button>
          </div>
        )}

        {/* STEP 2: AI Sentence / Dictate OR Quick Visual Taps */}
        {step === "step2" && (
          <form onSubmit={handleRegister} className="space-y-4">
            <div className="rounded-xl bg-surface-inner p-3.5">
              <p className="mb-1.5 text-xs font-semibold text-ink">
                Speak or type one sentence (optional)
              </p>
              <textarea
                rows={2}
                value={introText}
                onChange={(e) => setIntroText(e.target.value)}
                placeholder='"Hostel veg, 30 min evenings, ₹70 dinner, right knee hurts"'
                className="w-full rounded-lg bg-canvas px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-ember"
              />
              <div className="mt-2 flex items-center justify-end gap-1.5">
                <button
                  type="button"
                  disabled={parsing || sarvamMode !== "live" || !consentSarvam || !getSavedSessionToken()}
                  onClick={handleToggleDictate}
                  title={
                    !getSavedSessionToken()
                      ? "Finish account setup first to use Sarvam AI voice dictation"
                      : !consentSarvam
                      ? "Check Sarvam AI consent below to enable voice dictation"
                      : undefined
                  }
                  className={`inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                    dictating
                      ? "bg-danger text-white"
                      : "border border-ember/45 bg-[#1D160B] text-champagne hover:border-ember disabled:opacity-45"
                  }`}
                >
                  {dictating ? <Square className="h-3 w-3" /> : <Mic className="h-3 w-3 text-ember" />}
                  {dictating ? "Stop" : "Dictate"}
                </button>
                <button
                  type="button"
                  disabled={parsing || !introText.trim() || sarvamMode !== "live"}
                  onClick={handleMagicParse}
                  className="rounded-full bg-ember px-3.5 py-1.5 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-45"
                >
                  {parsing ? "Filling…" : "Auto-fill"}
                </button>
              </div>
              {welcomeNote && (
                <p className="mt-2 rounded-lg border border-sage/30 bg-sage-soft px-2.5 py-1.5 text-[11px] text-sage">
                  {welcomeNote}
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <select
                value={goal}
                onChange={(e) => setGoal(e.target.value as typeof goal)}
                aria-label="Goal"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              >
                <option value="muscle_gain">Muscle Gain</option>
                <option value="fat_loss">Fat Loss</option>
                <option value="general_fitness">General Fitness</option>
              </select>
              <select
                value={dietType}
                onChange={(e) => setDietType(e.target.value as typeof dietType)}
                aria-label="Diet type"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              >
                <option value="vegetarian">Vegetarian</option>
                <option value="vegan">Vegan</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="non_veg">Non-Veg</option>
              </select>
              <button
                type="button"
                onClick={() => setGymOk((v) => !v)}
                className={`min-h-[40px] rounded-xl border px-3 text-xs font-semibold ${
                  gymOk
                    ? "border-sage/45 bg-sage-soft text-sage"
                    : "border-ember/45 bg-[#1D160B] text-ember"
                }`}
              >
                {gymOk ? "Gym access" : "Home / No gym"}
              </button>
              <div className="flex items-center gap-1.5">
                <input
                  type="number"
                  min={20}
                  max={5000}
                  value={dinnerBudget}
                  onChange={(e) => setDinnerBudget(e.target.value)}
                  aria-label="Dinner budget INR"
                  className="min-h-[40px] w-1/2 rounded-xl border border-hairline bg-surface-inner px-2.5 text-xs text-ink"
                  title="Dinner budget (₹)"
                />
                <input
                  type="number"
                  min={10}
                  max={180}
                  value={timeMin}
                  onChange={(e) => setTimeMin(e.target.value)}
                  aria-label="Workout minutes"
                  className="min-h-[40px] w-1/2 rounded-xl border border-hairline bg-surface-inner px-2.5 text-xs text-ink"
                  title="Workout time (min)"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-[11px] text-ink-muted">Avoid:</span>
              {ALLERGEN_OPTIONS.map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => toggleAllergen(a)}
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] capitalize ${
                    allergens.includes(a)
                      ? "border-ember bg-ember text-[#140E05]"
                      : "border-hairline bg-surface-inner text-ink-muted"
                  }`}
                >
                  {a}
                </button>
              ))}
            </div>

            <input
              type="text"
              value={painInput}
              onChange={(e) => setPainInput(e.target.value)}
              placeholder="Any pain/injury to protect? (e.g. right shoulder, knee — optional)"
              className="min-h-[38px] w-full rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
            />

            <div className="grid grid-cols-1 gap-2.5 border-t border-hairline pt-3 sm:grid-cols-2">
              <input
                type="text"
                required
                minLength={3}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username or email*"
                aria-label="Username"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink focus:border-ember focus:outline-none"
              />
              <input
                type="password"
                required
                minLength={4}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Passcode (4+)*"
                aria-label="Passcode"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink focus:border-ember focus:outline-none"
              />
            </div>

            <label className="flex items-start gap-2 text-[11px] text-ink-muted">
              <input
                type="checkbox"
                checked={consentSarvam}
                onChange={(e) => setConsentSarvam(e.target.checked)}
                className="mt-0.5 accent-[#E6A44C]"
              />
              <span>Allow Sarvam AI (India data residency) for voice, translation &amp; parsing.</span>
            </label>

            <button
              type="submit"
              disabled={busy}
              className="ember-glow flex min-h-[46px] w-full items-center justify-center gap-2 rounded-full bg-ember text-sm font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-50"
            >
              {busy ? "Crafting your Day 1…" : "Build My Day 1 Plan"}
              <ArrowRight className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => setStep("step1")}
              className="flex items-center gap-1 text-xs text-ink-muted hover:text-champagne"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back
            </button>
          </form>
        )}

        {/* STEP 3: Calm Personal Day 1 Reveal (not a dashboard dump!) */}
        {step === "reveal" && createdSession && day1Plan && (
          <div className="space-y-4">
            <p className="text-sm text-ink-muted">
              Built around your real day — {day1Plan.constraints.gym_ok ? "gym" : "home"}, {dietType}, ≈₹{Math.round(day1Plan.constraints.budget_inr)} dinner budget.
            </p>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border border-hairline bg-surface-inner p-4">
                <p className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-champagne">
                  <Dumbbell className="h-3.5 w-3.5 text-ember" />
                  Today&apos;s Session
                </p>
                <p className="font-display text-3xl font-semibold italic text-champagne tabular-nums">
                  {Math.round(day1Plan.workout.estimated_min)} min
                </p>
                <p className="mt-1 text-xs text-ink-muted">
                  {day1Plan.workout.items.slice(0, 2).map((i) => i.name).join(" · ")}
                </p>
              </div>

              <div className="rounded-2xl border border-hairline bg-surface-inner p-4">
                <p className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-champagne">
                  <Utensils className="h-3.5 w-3.5 text-ember" />
                  Mess / Home Dinner
                </p>
                <p className="font-display text-3xl font-semibold italic text-champagne tabular-nums">
                  ≈₹{Math.round(day1Plan.dinner.approx_price_inr)}
                </p>
                <p className="mt-1 text-xs text-ink-muted">
                  {day1Plan.dinner.items.slice(0, 2).map((i) => i.name).join(" + ")}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 rounded-xl border border-sage/30 bg-sage-soft px-3.5 py-2.5 text-xs text-sage">
              <ShieldCheck className="h-4 w-4 shrink-0" />
              <span>Kept safe: {day1Plan.preserved.join(" · ")}</span>
            </div>

            <button
              type="button"
              onClick={() => onAuthenticated(createdSession)}
              className="ember-glow flex min-h-[48px] w-full items-center justify-center gap-2 rounded-full bg-ember text-sm font-semibold text-[#140E05] hover:bg-ember-hover"
            >
              <CheckCircle2 className="h-4 w-4" />
              Enter My Living Plan
            </button>
          </div>
        )}

        {/* LOGIN */}
        {step === "login" && (
          <form onSubmit={handleLogin} className="space-y-3.5">
            <div>
              <label htmlFor="onboarding-login-username" className="mb-1 block text-xs text-ink-muted">Username or Email</label>
              <input
                id="onboarding-login-username"
                type="text"
                required
                minLength={3}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. saran_fit or you@email.com"
                className="min-h-[42px] w-full rounded-xl border border-hairline bg-surface-inner px-3 text-sm text-ink focus:border-ember focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="onboarding-login-password" className="mb-1 block text-xs text-ink-muted">Passcode</label>
              <input
                id="onboarding-login-password"
                type="password"
                required
                minLength={4}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="4+ characters"
                className="min-h-[42px] w-full rounded-xl border border-hairline bg-surface-inner px-3 text-sm text-ink focus:border-ember focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={busy}
              className="flex min-h-[44px] w-full items-center justify-center rounded-full bg-ember text-sm font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-50"
            >
              {busy ? "Signing in…" : "Sign In"}
            </button>
            <div className="flex items-center justify-between pt-1 text-xs text-ink-muted">
              <button type="button" onClick={() => setStep("welcome")} className="hover:text-champagne">
                ← Back
              </button>
              <button type="button" onClick={() => setStep("step1")} className="text-ember hover:underline">
                New here? Build My Plan
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
