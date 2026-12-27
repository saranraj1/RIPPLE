import React, { useEffect, useMemo, useState } from "react";
import { CheckCircle2, ShieldAlert, Trash2, Wifi, WifiOff } from "lucide-react";
import {
  clearSafetyFlag,
  fetchMyProfile,
  updateProfile,
  type ProfileDetailsResponse,
  type ProfileUpdatePayload,
} from "../services/api";
import type { LanguageOption, PlanBundle } from "../types/api";
import { t } from "../i18n/uiStrings";

interface Props {
  userLabel: string;
  preferredLanguage: string;
  uiLang?: string;
  uiLangMode?: "en" | "native";
  onUiLangModeChange?: (mode: "en" | "native") => void;
  languages: LanguageOption[];
  consentAt: string | null;
  sarvamMode: "live" | "degraded_manual";
  painRegions: string[];
  onOpenKitchen?: () => void;
  onProfileSaved: (data: { label: string; preferredLanguage: string; planBundle: PlanBundle }) => void;
  onPainCleared: (planBundle: PlanBundle) => void;
  onLanguageChange: (code: string) => void;
  onReviewConsent: () => void;
  onRevokeConsent: () => void;
  onSwitchAccount: () => void;
  onDeleteAll: () => void;
}

const ALLERGEN_OPTIONS = ["nuts", "dairy", "gluten", "soy", "egg", "shellfish"] as const;
const EQUIPMENT_OPTIONS: Array<{ value: "bodyweight" | "dumbbells" | "gym_full"; label: string }> = [
  { value: "bodyweight", label: "Bodyweight" },
  { value: "dumbbells", label: "Dumbbells" },
  { value: "gym_full", label: "Full gym" },
];

interface Draft {
  label: string;
  age: string;
  height_cm: string;
  weight_kg: string;
  goal: "muscle_gain" | "fat_loss" | "maintenance" | "general_fitness";
  experience_level: "beginner" | "intermediate";
  diet_type: "vegetarian" | "vegan" | "eggetarian" | "non_veg";
  allergens: string[];
  dinner_budget_inr: string;
  time_min: string;
  gym_ok: boolean;
  equipment: Array<"bodyweight" | "dumbbells" | "gym_full">;
  preferred_language: string;
}

function toDraft(p: ProfileDetailsResponse): Draft {
  const sc = p.standing_constraints ?? {};
  const rawDiet = (p.diet_type as string) === "veg" ? "vegetarian" : p.diet_type;
  const diet = (["vegetarian", "vegan", "eggetarian", "non_veg"].includes(rawDiet)
    ? rawDiet
    : "eggetarian") as Draft["diet_type"];
  return {
    label: p.label || "",
    age: p.age !== null && p.age !== undefined ? String(p.age) : "",
    height_cm: p.height_cm !== null && p.height_cm !== undefined ? String(p.height_cm) : "",
    weight_kg: p.weight_kg !== null && p.weight_kg !== undefined ? String(p.weight_kg) : "",
    goal: p.goal || "muscle_gain",
    experience_level: p.experience_level || "beginner",
    diet_type: diet,
    allergens: Array.isArray(p.allergens) ? [...p.allergens].map((a) => a.toLowerCase()).sort() : [],
    dinner_budget_inr:
      typeof sc.dinner_budget_inr === "number" ? String(Math.round(sc.dinner_budget_inr)) : "70",
    time_min: typeof sc.time_min === "number" ? String(sc.time_min) : "40",
    gym_ok: typeof sc.gym_ok === "boolean" ? sc.gym_ok : true,
    equipment:
      Array.isArray(sc.equipment) && sc.equipment.length > 0
        ? ([...sc.equipment] as Draft["equipment"])
        : ["gym_full"],
    preferred_language: p.preferred_language || "ta-IN",
  };
}

function normalizeDraftForCompare(d: Draft) {
  const normNum = (raw: string): number | string => {
    const trimmed = raw.trim();
    if (trimmed === "") return "";
    const n = Number(trimmed);
    return Number.isFinite(n) ? n : trimmed;
  };
  return {
    label: d.label.trim(),
    age: normNum(d.age),
    height_cm: normNum(d.height_cm),
    weight_kg: normNum(d.weight_kg),
    goal: d.goal,
    experience_level: d.experience_level,
    diet_type: d.diet_type,
    allergens: [...d.allergens].map((a) => a.toLowerCase()).sort(),
    dinner_budget_inr: normNum(d.dinner_budget_inr),
    time_min: normNum(d.time_min),
    gym_ok: d.gym_ok,
    equipment: [...d.equipment].sort(),
    preferred_language: d.preferred_language,
  };
}

export const ProfileView: React.FC<Props> = ({
  userLabel,
  preferredLanguage,
  uiLang = "en-IN",
  uiLangMode = "en",
  onUiLangModeChange,
  languages,
  consentAt,
  sarvamMode,
  painRegions,
  onOpenKitchen,
  onProfileSaved,
  onPainCleared,
  onLanguageChange,
  onReviewConsent,
  onRevokeConsent,
  onSwitchAccount,
  onDeleteAll,
}) => {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [clearingPain, setClearingPain] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [initial, setInitial] = useState<Draft | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [kitchenSummary, setKitchenSummary] = useState<{ kitchenMode: string; noFridge: boolean }>({
    kitchenMode: "full",
    noFridge: false,
  });
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchMyProfile()
      .then((p) => {
        if (cancelled) return;
        const d = toDraft(p);
        setInitial(d);
        setDraft(d);
        const sc = p.standing_constraints ?? {};
        setKitchenSummary({
          kitchenMode: String(sc.kitchen_mode ?? "full"),
          noFridge: Boolean(sc.no_fridge),
        });
      })
      .catch((e) => {
        if (!cancelled) {
          setErrorMsg(e instanceof Error ? e.message : "Could not load your profile.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    setDraft((prev) => (prev ? { ...prev, preferred_language: preferredLanguage } : prev));
    setInitial((prev) => (prev ? { ...prev, preferred_language: preferredLanguage } : prev));
  }, [preferredLanguage]);

  const isDirty = useMemo(() => {
    if (!initial || !draft) return false;
    return (
      JSON.stringify(normalizeDraftForCompare(initial)) !==
      JSON.stringify(normalizeDraftForCompare(draft))
    );
  }, [initial, draft]);

  const handleSave = async () => {
    if (!draft || !isDirty) return;
    setErrorMsg(null);
    setSavedMsg(null);
    const trimmedName = draft.label.trim();
    if (!trimmedName) {
      setErrorMsg("Please enter your name.");
      return;
    }

    const ageVal = draft.age.trim() === "" ? null : Number(draft.age);
    if (ageVal !== null && (!Number.isFinite(ageVal) || ageVal < 14 || ageVal > 100)) {
      setErrorMsg("Age must be between 14 and 100.");
      return;
    }
    const heightVal = draft.height_cm.trim() === "" ? null : Number(draft.height_cm);
    if (heightVal !== null && (!Number.isFinite(heightVal) || heightVal < 100 || heightVal > 250)) {
      setErrorMsg("Height must be between 100 and 250 cm.");
      return;
    }
    const weightVal = draft.weight_kg.trim() === "" ? null : Number(draft.weight_kg);
    if (weightVal !== null && (!Number.isFinite(weightVal) || weightVal < 30 || weightVal > 250)) {
      setErrorMsg("Weight must be between 30 and 250 kg.");
      return;
    }
    const budgetVal = draft.dinner_budget_inr.trim() === "" ? 70 : Number(draft.dinner_budget_inr);
    if (!Number.isFinite(budgetVal) || budgetVal < 0 || budgetVal > 5000) {
      setErrorMsg("Dinner budget must be between ₹0 and ₹5,000.");
      return;
    }
    const timeVal = draft.time_min.trim() === "" ? 40 : Math.round(Number(draft.time_min));
    if (!Number.isFinite(timeVal) || timeVal < 10 || timeVal > 120) {
      setErrorMsg("Workout time must be between 10 and 120 minutes.");
      return;
    }

    const payload: ProfileUpdatePayload = {
      label: trimmedName,
      age: ageVal,
      height_cm: heightVal,
      weight_kg: weightVal,
      goal: draft.goal,
      experience_level: draft.experience_level,
      diet_type: draft.diet_type,
      allergens: draft.allergens,
      dinner_budget_inr: budgetVal,
      time_min: timeVal,
      gym_ok: draft.gym_ok,
      equipment: draft.equipment,
      preferred_language: draft.preferred_language,
    };

    setSaving(true);
    try {
      const res = await updateProfile(payload);
      const nextDraft = toDraft(res.profile);
      setInitial(nextDraft);
      setDraft(nextDraft);
      const nextSc = res.profile.standing_constraints ?? {};
      setKitchenSummary({
        kitchenMode: String(nextSc.kitchen_mode ?? "full"),
        noFridge: Boolean(nextSc.no_fridge),
      });
      setSavedMsg("Saved. Today's workout and meals are updated for you.");
      onProfileSaved({
        label: res.profile.label,
        preferredLanguage: res.profile.preferred_language,
        planBundle: res.plan_bundle,
      });
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not save profile changes.");
    } finally {
      setSaving(false);
    }
  };

  const handleClearPain = async () => {
    setClearingPain(true);
    setErrorMsg(null);
    setSavedMsg(null);
    try {
      const updated = await clearSafetyFlag();
      setSavedMsg("Pain flag cleared. Your workout plan is updated.");
      onPainCleared(updated);
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not clear pain flag.");
    } finally {
      setClearingPain(false);
    }
  };

  const toggleAllergen = (item: string) => {
    if (!draft) return;
    const exists = draft.allergens.includes(item);
    const next = exists
      ? draft.allergens.filter((a) => a !== item)
      : [...draft.allergens, item].sort();
    setDraft({ ...draft, allergens: next });
  };

  const toggleEquipment = (item: "bodyweight" | "dumbbells" | "gym_full") => {
    if (!draft) return;
    const exists = draft.equipment.includes(item);
    if (exists && draft.equipment.length <= 1) {
      setErrorMsg("Keep at least one equipment option selected.");
      return;
    }
    const next = exists
      ? draft.equipment.filter((eq) => eq !== item)
      : [...draft.equipment, item];
    setErrorMsg(null);
    setDraft({ ...draft, equipment: next });
  };

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5 pb-20">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight text-ink">{t(uiLang, "heading.profile")}</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Your preferences, food limits, and training setup in one calm place.
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
            sarvamMode === "live"
              ? "border-sage/45 bg-sage-soft text-sage"
              : "border-ember/45 bg-[#1D160B] text-ember"
          }`}
        >
          {sarvamMode === "live" ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {sarvamMode === "live" ? "Voice AI ready" : "Manual mode"}
        </span>
      </div>

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-danger/35 bg-danger/10 px-4 py-2.5 text-xs text-danger">
          {errorMsg}
        </div>
      )}

      {savedMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-sage/35 bg-sage-soft px-4 py-2.5 text-xs font-medium text-sage">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{savedMsg}</span>
        </div>
      )}

      {loading || !draft ? (
        <div className="ripple-card rounded-xl p-6 text-sm text-ink-muted">Loading profile…</div>
      ) : (
        <>
          {/* 1. About you */}
          <section className="ripple-card space-y-4 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-ink">{t(uiLang, "heading.aboutYou")}</h2>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <label className="sm:col-span-2">
                <span className="text-xs text-ink-muted">Name</span>
                <input
                  type="text"
                  maxLength={80}
                  value={draft.label}
                  onChange={(e) => setDraft({ ...draft, label: e.target.value })}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink focus:border-ember focus:outline-none"
                />
              </label>
              <label>
                <span className="text-xs text-ink-muted">Age (optional)</span>
                <input
                  type="number"
                  min={14}
                  max={100}
                  placeholder="—"
                  value={draft.age}
                  onChange={(e) => setDraft({ ...draft, age: e.target.value })}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink tabular-nums focus:border-ember focus:outline-none"
                />
              </label>
              <label>
                <span className="text-xs text-ink-muted">Height in cm (optional)</span>
                <input
                  type="number"
                  min={100}
                  max={250}
                  placeholder="—"
                  value={draft.height_cm}
                  onChange={(e) => setDraft({ ...draft, height_cm: e.target.value })}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink tabular-nums focus:border-ember focus:outline-none"
                />
              </label>
              <label>
                <span className="text-xs text-ink-muted">Weight in kg (optional)</span>
                <input
                  type="number"
                  min={30}
                  max={250}
                  step="0.5"
                  placeholder="—"
                  value={draft.weight_kg}
                  onChange={(e) => setDraft({ ...draft, weight_kg: e.target.value })}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink tabular-nums focus:border-ember focus:outline-none"
                />
              </label>
              <label>
                <span className="text-xs text-ink-muted">Goal</span>
                <select
                  value={draft.goal}
                  onChange={(e) => setDraft({ ...draft, goal: e.target.value as Draft["goal"] })}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink focus:border-ember focus:outline-none"
                >
                  <option value="muscle_gain">Build strength &amp; muscle</option>
                  <option value="fat_loss">Lean out steadily</option>
                  <option value="maintenance">Maintenance</option>
                  <option value="general_fitness">General fitness</option>
                </select>
              </label>
              <label>
                <span className="text-xs text-ink-muted">Experience level</span>
                <select
                  value={draft.experience_level}
                  onChange={(e) =>
                    setDraft({ ...draft, experience_level: e.target.value as Draft["experience_level"] })
                  }
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink focus:border-ember focus:outline-none"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                </select>
              </label>
            </div>
          </section>

          {/* 2. Food & budget */}
          <section className="ripple-card space-y-4 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-ink">{t(uiLang, "heading.foodBudget")}</h2>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <label>
                <span className="text-xs text-ink-muted">Diet preference</span>
                <select
                  value={draft.diet_type}
                  onChange={(e) =>
                    setDraft({ ...draft, diet_type: e.target.value as Draft["diet_type"] })
                  }
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink focus:border-ember focus:outline-none"
                >
                  <option value="vegetarian">Vegetarian</option>
                  <option value="eggetarian">Eggetarian</option>
                  <option value="vegan">Vegan</option>
                  <option value="non_veg">Non-veg</option>
                </select>
              </label>
              <label>
                <span className="text-xs text-ink-muted">Usual dinner budget (₹)</span>
                <input
                  type="number"
                  min={0}
                  max={5000}
                  value={draft.dinner_budget_inr}
                  onChange={(e) => setDraft({ ...draft, dinner_budget_inr: e.target.value })}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-hairline bg-surface-inner px-3 text-sm text-ink tabular-nums focus:border-ember focus:outline-none"
                />
              </label>
            </div>
            <div>
              <span className="text-xs text-ink-muted">Allergens to avoid</span>
              <div className="mt-2 flex flex-wrap gap-2">
                {ALLERGEN_OPTIONS.map((al) => {
                  const active = draft.allergens.includes(al);
                  return (
                    <button
                      key={al}
                      type="button"
                      aria-pressed={active}
                      onClick={() => toggleAllergen(al)}
                      className={`rounded-full px-3 py-1.5 text-xs font-medium capitalize transition ${
                        active
                          ? "bg-ember text-[#140E05]"
                          : "bg-surface-inner text-ink-muted hover:text-ink"
                      }`}
                    >
                      {al}
                    </button>
                  );
                })}
              </div>
            </div>
            {(() => {
              const kmRaw = kitchenSummary.kitchenMode;
              const kmLabel =
                kmRaw === "none" ? "No cooking" : kmRaw === "kettle" ? "Kettle only" : "Full kitchen";
              const nfLabel = kitchenSummary.noFridge ? "No fridge" : "Fridge";
              return (
                <div className="flex items-center justify-between gap-2 rounded-lg bg-surface-inner px-3 py-2.5 text-xs">
                  <span className="text-ink-muted">
                    Hostel setup:{" "}
                    <span className="font-medium text-ink">
                      {kmLabel} · {nfLabel}
                    </span>
                  </span>
                  {onOpenKitchen && (
                    <button
                      type="button"
                      onClick={onOpenKitchen}
                      className="font-semibold text-ember transition hover:text-ember-hover"
                    >
                      Edit
                    </button>
                  )}
                </div>
              );
            })()}
          </section>

          {/* 3. Training & safety */}
          <section className="ripple-card space-y-4 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-ink">{t(uiLang, "heading.trainingSafety")}</h2>
            <div className="space-y-2">
              <span className="text-xs text-ink-muted">Usual workout time (minutes)</span>
              <div className="flex flex-wrap items-center gap-2">
                {[30, 40, 60].map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setDraft({ ...draft, time_min: String(m) })}
                    className={`rounded-full px-3.5 py-1.5 text-xs font-semibold tabular-nums transition ${
                      Number(draft.time_min) === m
                        ? "bg-ember text-[#140E05]"
                        : "bg-surface-inner text-ink-muted hover:text-ink"
                    }`}
                  >
                    {m} min
                  </button>
                ))}
                <input
                  type="number"
                  min={10}
                  max={120}
                  aria-label="Custom usual workout time in minutes"
                  value={draft.time_min}
                  onChange={(e) => setDraft({ ...draft, time_min: e.target.value })}
                  className="min-h-[34px] w-24 rounded-lg border border-hairline bg-surface-inner px-2.5 text-xs text-ink tabular-nums focus:border-ember focus:outline-none"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-inner px-3.5 py-2.5">
              <span className="text-xs font-medium text-ink">Training space</span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => setDraft({ ...draft, gym_ok: true })}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    draft.gym_ok ? "bg-surface text-ink" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  Gym open
                </button>
                <button
                  type="button"
                  onClick={() => setDraft({ ...draft, gym_ok: false })}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    !draft.gym_ok ? "bg-surface text-ink" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  Home only
                </button>
              </div>
            </div>

            <div>
              <span className="text-xs text-ink-muted">Equipment available</span>
              <div className="mt-2 flex flex-wrap gap-2">
                {EQUIPMENT_OPTIONS.map((opt) => {
                  const active = draft.equipment.includes(opt.value);
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      aria-pressed={active}
                      onClick={() => toggleEquipment(opt.value)}
                      className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                        active
                          ? "bg-sage-soft text-sage"
                          : "bg-surface-inner text-ink-muted hover:text-ink"
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {painRegions.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-danger/35 bg-danger/10 px-3.5 py-3 text-xs">
                <div className="flex items-center gap-2 text-danger">
                  <ShieldAlert className="h-4 w-4 shrink-0" />
                  <span>
                    Active pain flag: <strong>{painRegions.join(", ")}</strong>
                  </span>
                </div>
                <button
                  type="button"
                  disabled={clearingPain}
                  onClick={handleClearPain}
                  className="min-h-[34px] rounded-full bg-danger/20 px-3.5 font-semibold text-danger transition hover:bg-danger/30 disabled:opacity-50"
                >
                  {clearingPain ? "Clearing…" : "I feel better · Clear"}
                </button>
              </div>
            )}
          </section>

          {/* 4. Language, privacy & account */}
          <section className="ripple-card space-y-4 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-ink">{t(uiLang, "heading.langPrivacy")}</h2>

            <div className="flex flex-col gap-2 rounded-lg bg-surface-inner p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="font-medium text-ink">Preferred language</p>
                <p className="text-ink-muted">Used for explanations and voice playback.</p>
              </div>
              <select
                aria-label="Preferred interaction language"
                value={draft.preferred_language}
                onChange={(e) => {
                  const code = e.target.value;
                  setDraft({ ...draft, preferred_language: code });
                  onLanguageChange(code);
                }}
                className="min-h-[38px] w-full rounded-lg border border-hairline bg-canvas px-3 text-xs text-ink focus:border-ember focus:outline-none sm:w-auto"
              >
                {languages.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.native} — {l.label}
                  </option>
                ))}
              </select>
            </div>

            {draft.preferred_language !== "en-IN" && (
            <div className="flex flex-col gap-2 rounded-lg bg-surface-inner p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="font-medium text-ink">App display language</p>
                <p className="text-ink-muted">
                  {uiLangMode === "native"
                    ? `UI + voice both in ${languages.find((l) => l.code === draft.preferred_language)?.native || draft.preferred_language}.`
                    : `UI in English, voice & audio in ${languages.find((l) => l.code === draft.preferred_language)?.native || draft.preferred_language}.`}
                </p>
              </div>
              <div className="grid shrink-0 grid-cols-2 gap-1 rounded-lg bg-canvas p-1">
                <button
                  type="button"
                  aria-pressed={uiLangMode === "en"}
                  onClick={() => onUiLangModeChange?.("en")}
                  className={`min-h-[34px] rounded-md px-3 text-xs font-semibold transition ${
                    uiLangMode === "en"
                      ? "bg-surface-elevated text-ember"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  English
                </button>
                <button
                  type="button"
                  aria-pressed={uiLangMode === "native"}
                  onClick={() => onUiLangModeChange?.("native")}
                  className={`min-h-[34px] whitespace-nowrap rounded-md px-3 text-xs font-semibold transition ${
                    uiLangMode === "native"
                      ? "bg-surface-elevated text-ember"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {languages.find((l) => l.code === draft.preferred_language)?.native || "Native"}
                </button>
              </div>
            </div>
            )}

            <div className="flex flex-col gap-2 rounded-lg bg-surface-inner p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="font-medium text-ink">Voice &amp; AI consent</p>
                <p className="text-ink-muted">
                  {consentAt ? "Enabled for voice and text parsing." : "Off (manual mode only)."}
                </p>
              </div>
              {consentAt ? (
                <button
                  type="button"
                  onClick={onRevokeConsent}
                  className="min-h-[36px] rounded-full bg-surface px-4 text-xs font-medium text-ink hover:bg-canvas"
                >
                  Revoke consent
                </button>
              ) : (
                <button
                  type="button"
                  onClick={onReviewConsent}
                  className="min-h-[36px] rounded-full bg-ember px-4 text-xs font-semibold text-[#140E05] hover:bg-ember-hover"
                >
                  Review consent
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hairline pt-4 text-xs">
              <span className="text-ink-muted">
                Signed in as <strong className="text-ink">{userLabel || "Guest"}</strong>
              </span>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={onSwitchAccount}
                  className="min-h-[36px] rounded-full bg-surface-inner px-4 font-medium text-ink hover:bg-canvas"
                >
                  {t(uiLang, "cta.switchAccount")}
                </button>
                {confirmDeleteOpen ? (
                  <div className="inline-flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        setConfirmDeleteOpen(false);
                        onDeleteAll();
                      }}
                      className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full bg-danger px-4 font-semibold text-[#140A09] hover:opacity-90"
                    >
                      Confirm delete
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteOpen(false)}
                      className="min-h-[36px] rounded-full bg-surface-inner px-3 font-medium text-ink-muted hover:text-ink"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDeleteOpen(true)}
                    className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-danger/40 bg-danger/10 px-4 font-medium text-danger hover:bg-danger/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    {t(uiLang, "cta.deleteData")}
                  </button>
                )}
              </div>
            </div>
          </section>

          {/* Sticky bottom Save changes bar */}
          <div className="sticky bottom-[60px] z-20 flex items-center justify-between gap-3 rounded-xl border border-hairline bg-surface/95 px-4 py-3 backdrop-blur sm:bottom-4">
            <span className="text-xs text-ink-muted">
              {isDirty ? t(uiLang, "status.unsavedChanges") : t(uiLang, "status.allSaved")}
            </span>
            <button
              type="button"
              disabled={!isDirty || saving}
              onClick={handleSave}
              className="min-h-[40px] rounded-lg bg-ember px-6 text-xs font-semibold text-[#140E05] transition hover:bg-ember-hover disabled:cursor-not-allowed disabled:opacity-40"
            >
              {saving ? "Saving…" : t(uiLang, "cta.saveChanges")}
            </button>
          </div>
        </>
      )}
    </div>
  );
};
