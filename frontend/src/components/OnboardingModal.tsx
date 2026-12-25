import React, { useRef, useState } from "react";
import { ArrowRight, Globe2, LogIn, Mic, Sparkles, Square, UserPlus, X } from "lucide-react";
import { dictateVoice, loginAccount, parseOnboardingText, registerAccount } from "../services/api";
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

export const OnboardingModal: React.FC<Props> = ({
  open,
  languages,
  sarvamMode,
  onAuthenticated,
  onTryDemo,
  onClose,
}) => {
  const [mode, setMode] = useState<"welcome" | "signup" | "login">("welcome");
  const [busy, setBusy] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [welcomeNote, setWelcomeNote] = useState<string | null>(null);

  // 1-sentence Sarvam 105B onboarding input
  const [introText, setIntroText] = useState("");
  const [dictating, setDictating] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);

  const handleToggleDictate = async () => {
    if (dictating) {
      recorderRef.current?.stop();
      setDictating(false);
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size < 100) return;
        setParsing(true);
        try {
          const res = await dictateVoice(
            blob,
            preferredLanguage,
            "First-time fitness onboarding intro: age, height, weight, diet, dinner budget, gym access, injuries."
          );
          if (res.text) setIntroText((prev) => (prev ? `${prev} ${res.text}` : res.text));
        } catch (err) {
          setError(err instanceof Error ? err.message : "Voice dictation failed.");
        } finally {
          setParsing(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setDictating(true);
    } catch {
      setError("Microphone permission denied or unavailable.");
    }
  };

  // Auth fields
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  // Profile fields
  const [label, setLabel] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState("ta-IN");
  const [goal, setGoal] = useState<"muscle_gain" | "fat_loss" | "general_fitness">("muscle_gain");
  const [experienceLevel, setExperienceLevel] = useState<"beginner" | "intermediate">("beginner");
  const [dietType, setDietType] = useState<"veg" | "vegan" | "eggetarian" | "non_veg">("eggetarian");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [age, setAge] = useState<string>("");
  const [heightCm, setHeightCm] = useState<string>("");
  const [weightKg, setWeightKg] = useState<string>("");
  const [dinnerBudget, setDinnerBudget] = useState<string>("90");
  const [timeMin, setTimeMin] = useState<string>("40");
  const [gymOk, setGymOk] = useState(true);
  const [painInput, setPainInput] = useState("");
  const [consentSarvam, setConsentSarvam] = useState(true);

  if (!open) return null;

  const handleMagicParse = async () => {
    if (!introText.trim()) return;
    setParsing(true);
    setError(null);
    setWelcomeNote(null);
    try {
      const res = await parseOnboardingText(introText.trim(), preferredLanguage);
      if (!res.ok || !res.proposal) {
        setError(res.error || "Could not parse your intro. Fill in the fields below manually.");
        return;
      }
      const p = res.proposal;
      if (p.label) setLabel(p.label);
      if (p.preferred_language) setPreferredLanguage(p.preferred_language);
      if (p.goal) setGoal(p.goal);
      if (p.experience_level) setExperienceLevel(p.experience_level);
      if (p.diet_type) setDietType(p.diet_type);
      if (p.allergens?.length) setAllergens(p.allergens);
      if (p.age != null) setAge(String(p.age));
      if (p.height_cm != null) setHeightCm(String(p.height_cm));
      if (p.weight_kg != null) setWeightKg(String(p.weight_kg));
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
        age: age ? Number(age) : null,
        height_cm: heightCm ? Number(heightCm) : null,
        weight_kg: weightKg ? Number(weightKg) : null,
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
      onAuthenticated(session);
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#040806]/88 p-4 backdrop-blur-md">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="onboarding-title"
        className="ripple-card max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-3xl border-hairline p-6 sm:p-7"
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <p className="mb-1 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.22em] text-ink-muted">
              <span className="h-0.5 w-4 rounded-full bg-ember" aria-hidden="true" />
              Adaptive Fitness Intelligence
            </p>
            <h2 id="onboarding-title" className="font-display text-3xl font-semibold italic text-champagne sm:text-4xl">
              {mode === "welcome" ? "Welcome to RIPPLE" : mode === "signup" ? "Create Your Plan" : "Sign In"}
            </h2>
          </div>
          {onClose && (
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

        {mode === "welcome" && (
          <div className="space-y-4">
            <p className="text-sm leading-relaxed text-ink-muted">
              Your day changes. Your fitness plan adapts. Create your own private plan in 30 seconds using one sentence with <span className="text-champagne">Sarvam 105B</span>, or jump straight into the live demo.
            </p>

            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setError(null);
                setMode("signup");
              }}
              className="ember-glow flex min-h-[48px] w-full items-center justify-center gap-2 rounded-full bg-ember px-5 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover"
            >
              <UserPlus className="h-4 w-4" />
              Start My Plan (1-Sentence AI Onboarding)
              <ArrowRight className="h-4 w-4" />
            </button>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <button
                type="button"
                disabled={busy}
                onClick={handleDemoClick}
                className="flex min-h-[44px] items-center justify-center gap-2 rounded-full border border-sage/45 bg-sage-soft px-4 text-xs font-semibold text-sage transition hover:bg-sage/20"
              >
                <Sparkles className="h-4 w-4" />
                {busy ? "Loading…" : "Try Live Demo (Arun)"}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setError(null);
                  setMode("login");
                }}
                className="flex min-h-[44px] items-center justify-center gap-2 rounded-full border border-hairline bg-surface-inner px-4 text-xs font-semibold text-champagne transition hover:border-ember/50"
              >
                <LogIn className="h-4 w-4" />
                Sign In
              </button>
            </div>
          </div>
        )}

        {mode === "login" && (
          <form onSubmit={handleLogin} className="space-y-3.5">
            <div>
              <label className="mb-1 block text-xs text-ink-muted">Username or Email</label>
              <input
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
              <label className="mb-1 block text-xs text-ink-muted">Passcode</label>
              <input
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
              <button type="button" onClick={() => setMode("welcome")} className="hover:text-champagne">
                ← Back
              </button>
              <button type="button" onClick={() => setMode("signup")} className="text-ember hover:underline">
                Need an account? Start My Plan
              </button>
            </div>
          </form>
        )}

        {mode === "signup" && (
          <form onSubmit={handleRegister} className="space-y-4">
            {/* 1-Sentence Sarvam 105B Quick Fill */}
            <div className="rounded-2xl border border-ember/35 bg-[#19140C] p-3.5">
              <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ember">
                <Sparkles className="h-3.5 w-3.5" />
                1-Sentence AI Onboarding (Sarvam 105B)
              </p>
              <textarea
                rows={2}
                value={introText}
                onChange={(e) => setIntroText(e.target.value)}
                placeholder='e.g. "I am Karthik, 21, 68kg, hostel veg, 30 min evenings, ₹70 dinner budget, right knee hurts when squatting"'
                className="w-full rounded-xl border border-hairline bg-[#0B120E] px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:border-ember focus:outline-none"
              />
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] text-ink-muted">
                  {sarvamMode === "live"
                    ? "Auto-fills the form below — you confirm before saving."
                    : "Manual mode active — fill in the quick form below."}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={parsing || sarvamMode !== "live"}
                    onClick={handleToggleDictate}
                    title="Dictate your intro with Sarvam Dictate"
                    className={`inline-flex shrink-0 items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold transition ${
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
                    className="shrink-0 rounded-full bg-ember px-3.5 py-1.5 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-45"
                  >
                    {parsing ? "Parsing…" : "Auto-fill"}
                  </button>
                </div>
              </div>
              {welcomeNote && (
                <p className="mt-2 rounded-lg border border-sage/30 bg-sage-soft px-2.5 py-1.5 text-[11px] text-sage">
                  {welcomeNote}
                </p>
              )}
            </div>

            {/* Preferred Interaction Language */}
            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-medium text-champagne">
                <Globe2 className="h-3.5 w-3.5 text-ember" />
                Preferred Interaction Language (Voice & Explanations)
              </label>
              <select
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value)}
                className="min-h-[40px] w-full rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink focus:border-ember focus:outline-none"
              >
                {languages.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.native} — {l.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Account Credentials */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <input
                type="text"
                required
                minLength={3}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username or email*"
                title="Letters, numbers, _, ., -, or @ (no spaces)"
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
              <input
                type="text"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="Display name"
                aria-label="Display name"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink focus:border-ember focus:outline-none"
              />
            </div>

            {/* Goal / Experience / Diet */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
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
                value={experienceLevel}
                onChange={(e) => setExperienceLevel(e.target.value as typeof experienceLevel)}
                aria-label="Experience level"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
              </select>
              <select
                value={dietType}
                onChange={(e) => setDietType(e.target.value as typeof dietType)}
                aria-label="Diet type"
                className="min-h-[40px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              >
                <option value="veg">Vegetarian</option>
                <option value="vegan">Vegan</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="non_veg">Non-Veg</option>
              </select>
            </div>

            {/* Optional body stats */}
            <div className="grid grid-cols-3 gap-2.5">
              <input
                type="number"
                min={13}
                max={100}
                value={age}
                onChange={(e) => setAge(e.target.value)}
                placeholder="Age (opt)"
                className="min-h-[38px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              />
              <input
                type="number"
                min={100}
                max={250}
                value={heightCm}
                onChange={(e) => setHeightCm(e.target.value)}
                placeholder="Height cm (opt)"
                className="min-h-[38px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              />
              <input
                type="number"
                min={25}
                max={300}
                value={weightKg}
                onChange={(e) => setWeightKg(e.target.value)}
                placeholder="Weight kg (opt)"
                className="min-h-[38px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              />
            </div>

            {/* Standing defaults */}
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              <input
                type="number"
                min={20}
                max={5000}
                value={dinnerBudget}
                onChange={(e) => setDinnerBudget(e.target.value)}
                placeholder="Dinner budget ₹"
                aria-label="Dinner budget INR"
                className="min-h-[38px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              />
              <input
                type="number"
                min={10}
                max={180}
                value={timeMin}
                onChange={(e) => setTimeMin(e.target.value)}
                placeholder="Workout min"
                aria-label="Workout duration minutes"
                className="min-h-[38px] rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
              />
              <button
                type="button"
                onClick={() => setGymOk((v) => !v)}
                className={`min-h-[38px] rounded-xl border px-3 text-xs font-medium ${
                  gymOk
                    ? "border-sage/45 bg-sage-soft text-sage"
                    : "border-ember/45 bg-[#1D160B] text-ember"
                }`}
              >
                {gymOk ? "Gym access: Yes" : "Home / Bodyweight"}
              </button>
            </div>

            {/* Allergens & Pain */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-[11px] text-ink-muted">Allergens:</span>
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
              placeholder="Existing pain/injuries? e.g. right shoulder, knee (comma-separated, optional)"
              className="min-h-[38px] w-full rounded-xl border border-hairline bg-surface-inner px-3 text-xs text-ink"
            />

            <label className="flex items-start gap-2 text-[11px] text-ink-muted">
              <input
                type="checkbox"
                checked={consentSarvam}
                onChange={(e) => setConsentSarvam(e.target.checked)}
                className="mt-0.5 accent-[#E6A44C]"
              />
              <span>Allow Sarvam AI (India data residency) to process my voice/text &amp; spoken cues.</span>
            </label>

            <button
              type="submit"
              disabled={busy}
              className="flex min-h-[44px] w-full items-center justify-center rounded-full bg-ember text-sm font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-50"
            >
              {busy ? "Building your Day 1 plan…" : "Create Account & Build Day 1 Plan"}
            </button>

            <div className="flex items-center justify-between text-xs text-ink-muted">
              <button type="button" onClick={() => setMode("welcome")} className="hover:text-champagne">
                ← Back
              </button>
              <button type="button" onClick={handleDemoClick} className="text-sage hover:underline">
                Or Try Live Demo (Arun)
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
