import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  BarChart3,
  Calendar,
  Check,
  CheckCircle2,
  CookingPot,
  Copy,
  Database,
  Dumbbell,
  FlaskConical,
  Home,
  Info,
  Mic,
  MinusCircle,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  PhoneCall,
  Play,
  Settings,
  ShieldCheck,
  Square,
  Timer,
  Trash2,
  User,
  Utensils,
  Wallet,
  Wifi,
  WifiOff,
  Zap,
} from "lucide-react";
import { CheckInCallModal } from "./components/CheckInCallModal";
import { ConfirmCard } from "./components/ConfirmCard";
import { ConsentModal } from "./components/ConsentModal";
import { HostelKitchenModal } from "./components/HostelKitchenModal";
import { MicBar } from "./components/MicBar";
import { MuscleMap } from "./components/MuscleMap";
import { NutritionView } from "./components/NutritionView";
import { OnboardingModal } from "./components/OnboardingModal";
import { ProfileView } from "./components/ProfileView";
import { ProgressView } from "./components/ProgressView";
import { RippleSimulatorDrawer } from "./components/RippleSimulatorDrawer";
import { RippleWaves } from "./components/RippleWaves";
import { TrainView } from "./components/TrainView";
import { WelcomeScreen } from "./components/WelcomeScreen";
import { t, type UiKey } from "./i18n/uiStrings";
import { pickClosingLine } from "./utils/tone";
import {
  acceptConsent,
  clearSafetyFlag,
  confirmInterpretation,
  deleteAllData,
  fetchConstraintPromotions,
  fetchCurrentSession,
  fetchHealth,
  fetchLanguages,
  fetchMuscleState,
  fetchPlanToday,
  interpretText,
  logMealsBatch,
  logoutAccount,
  rejectInterpretation,
  replanToday,
  respondConstraintPromotion,
  revokeConsent,
  setUnauthorizedHandler,
  startDemoSession,
  synthesizeTts,
  updatePreferredLanguage,
} from "./services/api";
import type {
  ConstraintPromotion,
  DemoSessionResponse,
  InterpretResponse,
  KitchenMode,
  LanguageOption,
  MuscleStateResponse,
  PlanBundle,
  ResolvedMealItem,
  RippleExtractionProposal,
  StoredEvent,
} from "./types/api";

type TabKey = "living" | "nutrition" | "kitchen" | "train" | "progress" | "settings";

const DAILY_NAV_ITEMS: { key: Exclude<TabKey, "settings">; labelKey: UiKey; shortLabelKey: UiKey; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: "living", labelKey: "nav.living", shortLabelKey: "nav.living.short", icon: Home },
  { key: "nutrition", labelKey: "nav.nutrition", shortLabelKey: "nav.nutrition.short", icon: Utensils },
  { key: "kitchen", labelKey: "nav.kitchen", shortLabelKey: "nav.kitchen.short", icon: CookingPot },
  { key: "train", labelKey: "nav.train", shortLabelKey: "nav.train.short", icon: Dumbbell },
  { key: "progress", labelKey: "nav.progress", shortLabelKey: "nav.progress.short", icon: BarChart3 },
];

const WaveLogo: React.FC = () => (
  <svg width="24" height="16" viewBox="0 0 26 18" fill="none" aria-hidden="true">
    <path
      d="M2 12C5.5 12 6.5 4 10.5 4C14.5 4 15.5 14 19.5 14C22 14 23 9.5 24.5 8"
      stroke="#E89A3C"
      strokeWidth="2.8"
      strokeLinecap="round"
    />
  </svg>
);

export default function App() {
  const [tab, setTab] = useState<TabKey>("living");
  const [mealTab, setMealTab] = useState<"breakfast" | "lunch" | "dinner">(() => {
    const hr = new Date().getHours();
    return hr < 11 ? "breakfast" : hr < 16 ? "lunch" : "dinner";
  });
  const [checkinOpen, setCheckinOpen] = useState(false);
  const [sarvamMode, setSarvamMode] = useState<"live" | "degraded_manual">("live");
  const [userLabel, setUserLabel] = useState<string | null>(null);
  const [consentAt, setConsentAt] = useState<string | null>(null);
  const [consentOpen, setConsentOpen] = useState(false);
  const pendingParseAfterConsentRef = useRef(false);
  const [snapshotHash, setSnapshotHash] = useState<string>("");
  const [events, setEvents] = useState<StoredEvent[]>([]);
  const [transcript, setTranscript] = useState("");
  const [parsing, setParsing] = useState(false);
  const [pending, setPending] = useState<InterpretResponse | null>(null);
  const hasPending = Boolean(pending && (pending.proposal || pending.nutrition_label?.proposal));
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [planBundle, setPlanBundle] = useState<PlanBundle | null>(null);
  const [muscleState, setMuscleState] = useState<MuscleStateResponse | null>(null);
  const [loggedSlots, setLoggedSlots] = useState<Record<string, boolean>>({});
  const [loggingSlot, setLoggingSlot] = useState(false);
  const [swaps, setSwaps] = useState<Record<string, number>>({});
  const [preferredExercises, setPreferredExercises] = useState<string[]>([]);
  const [promotions, setPromotions] = useState<ConstraintPromotion[]>([]);
  const [replanning, setReplanning] = useState(false);
  const [simulatorOpen, setSimulatorOpen] = useState(false);
  const [kitchenMode, setKitchenMode] = useState<KitchenMode>("full");
  const [noFridge, setNoFridge] = useState(false);
  const [stripEditor, setStripEditor] = useState<"time" | "budget" | "daily_budget" | null>(null);
  const [stripDraft, setStripDraft] = useState("");
  const [showRawEvents, setShowRawEvents] = useState(false);
  const [showAllRules, setShowAllRules] = useState(false);
  const [showFullDay, setShowFullDay] = useState(false);
  const [showWhyPlan, setShowWhyPlan] = useState(false);
  const [railCollapsed, setRailCollapsed] = useState(() => {
    if (typeof window === "undefined") return false;
    try {
      return localStorage.getItem("ripple_rail_collapsed") === "1";
    } catch {
      return false;
    }
  });
  const [expandTextSignal, setExpandTextSignal] = useState(0);
  const [micExpandedOnSubtab, setMicExpandedOnSubtab] = useState(false);
  const [xrayMode, setXrayMode] = useState(false);
  const [ripplePulseKey, setRipplePulseKey] = useState(0);
  const [ttsBusy, setTtsBusy] = useState(false);
  const [ttsPlaying, setTtsPlaying] = useState(false);
  const [ttsLabel, setTtsLabel] = useState("Listen · தமிழ்");
  const [ttsSpeed, setTtsSpeed] = useState<1 | 1.25 | 1.5>(1);
  const [languages, setLanguages] = useState<LanguageOption[]>([
    { code: "ta-IN", label: "Tamil", native: "தமிழ்" },
    { code: "hi-IN", label: "Hindi", native: "हिन्दी" },
    { code: "te-IN", label: "Telugu", native: "తెలుగు" },
    { code: "kn-IN", label: "Kannada", native: "ಕನ್ನಡ" },
    { code: "ml-IN", label: "Malayalam", native: "മലയാളം" },
    { code: "bn-IN", label: "Bengali", native: "বাংলা" },
    { code: "mr-IN", label: "Marathi", native: "मराठी" },
    { code: "gu-IN", label: "Gujarati", native: "ગુજરાતી" },
    { code: "pa-IN", label: "Punjabi", native: "ਪੰਜਾਬੀ" },
    { code: "od-IN", label: "Odia", native: "ଓଡ଼ିଆ" },
    { code: "en-IN", label: "English (India)", native: "English" },
  ]);
  const [preferredLanguage, setPreferredLanguage] = useState("ta-IN");
  const [uiLangMode, setUiLangMode] = useState<"en" | "native">(() => {
    try {
      return localStorage.getItem("ripple_ui_lang_mode_v1") === "native" ? "native" : "en";
    } catch {
      return "en";
    }
  });
  const handleUiLangModeChange = useCallback((mode: "en" | "native") => {
    setUiLangMode(mode);
    try {
      localStorage.setItem("ripple_ui_lang_mode_v1", mode);
    } catch {
      // ignore storage quota errors
    }
  }, []);
  const uiLang = uiLangMode === "native" ? preferredLanguage : "en-IN";
  const [welcomeOpen, setWelcomeOpen] = useState(() => {
    if (typeof window === "undefined") return false;
    try {
      return localStorage.getItem("ripple_welcome_seen") !== "1";
    } catch {
      return false;
    }
  });
  const [welcomeReopened, setWelcomeReopened] = useState(false);
  const [onboardingOpen, setOnboardingOpen] = useState(() => {
    if (typeof window === "undefined") return false;
    try {
      return (
        localStorage.getItem("ripple_welcome_seen") === "1" &&
        localStorage.getItem("ripple_onboarded") !== "1"
      );
    } catch {
      return false;
    }
  });
  const [copyPlanState, setCopyPlanState] = useState<"idle" | "copied" | "error">("idle");
  const copyPlanTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copyPlanTimerRef.current) window.clearTimeout(copyPlanTimerRef.current);
    };
  }, []);

  const handleCopyPlan = async () => {
    const p = planBundle?.plan;
    if (!p) return;
    const tone =
      p.readiness.level === "red"
        ? "Recovery day"
        : p.readiness.level === "amber"
        ? "Easy evening"
        : "Normal day";
    const lines: string[] = [
      `RIPPLE Plan — ${tone}`,
      "",
      `Workout: ${p.workout.focus} (${Math.round(p.workout.estimated_min)} min)`,
    ];
    for (const ex of p.workout.items) {
      lines.push(`• ${ex.name} — ${ex.sets} × ${ex.reps}`);
    }
    if (p.workout.pain_regions && p.workout.pain_regions.length > 0) {
      lines.push(`Protecting: ${p.workout.pain_regions.join(", ")} — aggravating moves skipped.`);
    }
    const mealItems = p.dinner.items ?? [];
    lines.push("");
    if (p.workout.rotation?.label) {
      lines.push(`Rotation: ${p.workout.rotation.label}${p.workout.rotation.missed_day ? " (no make-up sets)" : ""}`);
    }
    lines.push(`Tonight's dinner (approx ₹${Math.round(p.dinner.approx_price_inr)}):`);
    if (mealItems.length > 0) {
      for (const item of mealItems) {
        lines.push(`• ${item.name} (approx ₹${Math.round(item.approx_price_inr)})`);
      }
    } else {
      lines.push("• No matching items inside current budget.");
    }
    lines.push("");
    lines.push("Made with RIPPLE");

    const text = lines.join("\n");
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        throw new Error("Clipboard unavailable");
      }
      setCopyPlanState("copied");
      setStatusMsg("Copied — paste into WhatsApp or Notes.");
    } catch {
      setCopyPlanState("error");
      setStatusMsg("Could not copy automatically — clipboard permission blocked.");
    }
    if (copyPlanTimerRef.current) window.clearTimeout(copyPlanTimerRef.current);
    copyPlanTimerRef.current = window.setTimeout(() => {
      setCopyPlanState("idle");
    }, 2500);
  };

  const dismissWelcome = (mode: "demo" | "onboarding") => {
    try {
      localStorage.setItem("ripple_welcome_seen", "1");
      if (mode === "demo") {
        localStorage.setItem("ripple_onboarded", "1");
      }
    } catch {
      // Ignore storage errors in private/restricted browsers
    }
    setWelcomeOpen(false);
    setWelcomeReopened(false);
    if (mode === "onboarding") {
      setOnboardingOpen(true);
      return;
    }
    setOnboardingOpen(false);
    setTab("living");
  };
  const [sessionState, setSessionState] = useState<"loading" | "ready" | "error" | "unauthenticated">("loading");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const ttsReqIdRef = useRef(0);
  const sessionReqIdRef = useRef(0);
  const languagesRef = useRef<LanguageOption[]>(languages);
  const preferredLanguageRef = useRef(preferredLanguage);

  useEffect(() => {
    languagesRef.current = languages;
  }, [languages]);

  useEffect(() => {
    preferredLanguageRef.current = preferredLanguage;
  }, [preferredLanguage]);

  const activeLangMeta = languages.find((l) => l.code === preferredLanguage) || languages[0];

  const applySessionData = useCallback(async (s: DemoSessionResponse, langList?: LanguageOption[]) => {
    const reqId = ++sessionReqIdRef.current;
    setUserLabel(s.label);
    setConsentAt(s.profile.consent_sarvam_at);
    setSnapshotHash(s.snapshot_hash);
    setEvents(s.events);
    setPreferredExercises(s.profile.standing_constraints?.preferred_exercises || []);
    setKitchenMode(s.profile.standing_constraints?.kitchen_mode || "full");
    setNoFridge(Boolean(s.profile.standing_constraints?.no_fridge));
    setLoggedSlots({});
    const lang = s.profile.preferred_language || "ta-IN";
    setPreferredLanguage(lang);
    const pool = langList && langList.length > 0 ? langList : languagesRef.current;
    const meta = pool.find((l) => l.code === lang);
    setTtsLabel(`Listen · ${meta ? meta.native : "தமிழ்"}`);
    if (s.plan_bundle) {
      setPlanBundle(s.plan_bundle);
      fetchConstraintPromotions()
        .then((pr) => {
          if (reqId === sessionReqIdRef.current) setPromotions(pr.items);
        })
        .catch(() => {});
    } else {
      const [pb, pr] = await Promise.all([fetchPlanToday(), fetchConstraintPromotions()]);
      if (reqId !== sessionReqIdRef.current) return;
      setPlanBundle(pb);
      setPromotions(pr.items);
    }
    setNutritionRefresh((n) => n + 1);
    setSessionState("ready");
  }, []);

  const restoreSessionSafe = async (): Promise<DemoSessionResponse> => {
    try {
      return await fetchCurrentSession();
    } catch (err) {
      const status = (err as { status?: number })?.status;
      // Only fall back to demo on an explicit 401 (no valid session).
      // Never silently overwrite a real user's account cookie on network drops, aborts, or 5xx errors.
      if (status === 401) {
        return await startDemoSession();
      }
      await new Promise((r) => window.setTimeout(r, 450));
      return await fetchCurrentSession();
    }
  };

  const loadSession = useCallback(async () => {
    setErrorMsg(null);
    setSessionState("loading");
    try {
      const [h, langsRes, s] = await Promise.all([
        fetchHealth(),
        fetchLanguages().catch(() => ({ items: [] as LanguageOption[] })),
        restoreSessionSafe(),
      ]);
      if (langsRes.items.length > 0) {
        languagesRef.current = langsRes.items;
        setLanguages(langsRes.items);
      }
      setSarvamMode(h.sarvam_mode);
      await applySessionData(s, langsRes.items);
    } catch (e) {
      setSessionState("error");
      setErrorMsg(e instanceof Error ? e.message : "Failed to connect to API.");
    }
  }, [applySessionData]);

  const refreshSessionMetadata = useCallback(async () => {
    try {
      const s = await fetchCurrentSession();
      setSnapshotHash(s.snapshot_hash);
      setEvents(s.events);
    } catch {
      // non-blocking metadata refresh
    }
  }, []);

  useEffect(() => {
    loadSession();
    return () => {
      ttsReqIdRef.current += 1;
      if (audioRef.current) {
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
        audioRef.current.pause();
        audioRef.current = null;
      }
    };
  }, [loadSession]);

  const handleNotify = useCallback((msg: string) => setStatusMsg(msg), []);

  // Auto-dismiss transient info banners so stale messages never stalk across tabs
  useEffect(() => {
    if (!statusMsg) return;
    const t = window.setTimeout(() => setStatusMsg(null), 4200);
    return () => window.clearTimeout(t);
  }, [statusMsg]);

  // Reset local exercise swaps and keep muscle map synced when plan changes
  useEffect(() => {
    setSwaps({});
    if (!planBundle) return;
    let cancelled = false;
    fetchMuscleState()
      .then((ms) => {
        if (!cancelled) setMuscleState(ms);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [planBundle?.plan_id]);

  // Reset dinner/meal logged pill whenever a new plan_id is persisted
  useEffect(() => {
    setLoggedSlots({});
  }, [planBundle?.plan_id]);

  // Close inline time/budget popovers on Escape
  useEffect(() => {
    if (!stripEditor) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setStripEditor(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [stripEditor]);

  const selectTab = useCallback((next: TabKey) => {
    setTab(next);
    setStatusMsg(null);
  }, []);

  const ensureConsent = () => {
    if (!consentAt) {
      if (transcript.trim()) {
        pendingParseAfterConsentRef.current = true;
      }
      setConsentOpen(true);
      return false;
    }
    return true;
  };

  const handleAcceptConsent = async () => {
    setErrorMsg(null);
    try {
      const res = await acceptConsent();
      setConsentAt(res.consent_sarvam_at);
      setConsentOpen(false);
      setStatusMsg("Consent recorded. Voice and Tanglish parsing enabled.");
      if (pendingParseAfterConsentRef.current && transcript.trim()) {
        pendingParseAfterConsentRef.current = false;
        await handleParse();
      } else {
        pendingParseAfterConsentRef.current = false;
      }
    } catch (e) {
      pendingParseAfterConsentRef.current = false;
      const msg = e instanceof Error ? e.message : "Could not record consent.";
      setErrorMsg(msg);
      throw e;
    }
  };

  const handleRevokeConsent = async () => {
    setErrorMsg(null);
    try {
      await revokeConsent();
      setConsentAt(null);
      setStatusMsg("Consent revoked. External Sarvam AI calls are blocked (manual mode active).");
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not revoke consent.");
    }
  };

  const handleParse = async () => {
    const trimmed = transcript.trim();
    const langMatch = trimmed.match(/^(?:switch|change|set)(?:\s+language)?\s+(?:to\s+)?(.+?)\s*[.!?]?\s*$/i);
    if (langMatch) {
      const target = langMatch[1].trim().toLowerCase();
      const matched = languages.find(
        (l) =>
          l.label.toLowerCase() === target ||
          l.native.toLowerCase() === target ||
          l.code.toLowerCase() === target ||
          l.code.toLowerCase().split("-")[0] === target ||
          (target === "english" && l.code.toLowerCase() === "en-in")
      );
      if (matched) {
        setErrorMsg(null);
        await handleLanguageChange(matched.code);
        setTranscript("");
        setStatusMsg(`Switched language to ${matched.label} (${matched.native}).`);
        return;
      }
    }

    setParsing(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await interpretText(trimmed);
      if (res.status === "failed" || !res.proposal) {
        setErrorMsg(
          res.error
            ? `Could not parse input: ${res.error}. Please edit and try again.`
            : "Could not extract valid JSON after retry. Please edit and try again."
        );
        return;
      }
      setPending(res);
    } catch (e) {
      const err = e as Error & { status?: number };
      if (err.status === 403) {
        pendingParseAfterConsentRef.current = true;
        setConsentOpen(true);
      } else {
        setErrorMsg(err.message);
      }
    } finally {
      setParsing(false);
    }
  };

  const [nutritionRefresh, setNutritionRefresh] = useState(0);

  const handleConfirm = async (
    edited: RippleExtractionProposal,
    syncedResolved?: ResolvedMealItem[],
    editedLabel?: import("./types/api").NutritionLabelProposal | null
  ) => {
    if (!pending) return;
    setErrorMsg(null);
    try {
      const res = await confirmInterpretation(
        pending.interpretation_id,
        edited,
        syncedResolved ?? pending.resolved_meals,
        editedLabel ?? pending.nutrition_label?.proposal ?? null
      );
      setSnapshotHash(res.snapshot_hash);
      setEvents(res.events);
      if (res.plan_bundle) {
        setPlanBundle(res.plan_bundle);
      }
      setPending(null);
      setTranscript("");
      setNutritionRefresh((n) => n + 1);
      fetchConstraintPromotions().then((pr) => setPromotions(pr.items)).catch(() => {});
      setStatusMsg(
        pickClosingLine({
          sleepHours: edited.readiness.sleep_hours,
          readinessLevel: res.plan_bundle?.plan.readiness.level,
          hasPain: edited.readiness.pain.length > 0,
          dinnerBudgetInr: res.plan_bundle?.plan.dinner.budget_inr,
          gymOk: res.plan_bundle?.plan.constraints.gym_ok,
        })
      );
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Could not save confirmation. Please try again.";
      setErrorMsg(msg);
      throw e;
    }
  };

  const triggerQuickRipple = async (
    body: { gym_ok?: boolean; time_min?: number; budget_inr?: number; daily_budget_inr?: number },
    labelText: string,
    unchangedText?: string
  ) => {
    if (!planBundle) return;
    setReplanning(true);
    setErrorMsg(null);
    try {
      const pb = await replanToday(body);
      setPlanBundle(pb);
      setSnapshotHash(pb.snapshot_hash);
      setRipplePulseKey((k) => k + 1);
      fetchConstraintPromotions().then((pr) => setPromotions(pr.items)).catch(() => {});
      const wkChanged =
        Math.round(pb.diff.workout_duration_min.from) !== Math.round(pb.diff.workout_duration_min.to);
      const dnChanged =
        Math.round(pb.diff.dinner_price_inr.from) !== Math.round(pb.diff.dinner_price_inr.to);
      const gymChanged = body.gym_ok !== undefined && body.gym_ok !== planBundle.plan.constraints.gym_ok;
      if (!wkChanged && !dnChanged && !gymChanged && unchangedText) {
        setStatusMsg(unchangedText);
      } else {
        setStatusMsg(`Updated: ${labelText}.`);
      }
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not replan.");
    } finally {
      setReplanning(false);
    }
  };

  const handleToggleGym = async () => {
    if (!planBundle) return;
    const nextGymOk = !planBundle.plan.constraints.gym_ok;
    await triggerQuickRipple(
      { gym_ok: nextGymOk },
      nextGymOk ? "Gym open — gym movements restored" : "Gym closed — swapped to home-suitable exercises"
    );
  };

  const handleLanguageChange = async (code: string) => {
    stopTts();
    const prevCode = preferredLanguageRef.current;
    const prevMeta = languages.find((l) => l.code === prevCode);
    preferredLanguageRef.current = code;
    setPreferredLanguage(code);
    const meta = languages.find((l) => l.code === code);
    setTtsLabel(`Listen · ${meta ? meta.native : code}`);
    try {
      await updatePreferredLanguage(code);
      setStatusMsg(`Interaction language updated to ${meta ? `${meta.native} (${meta.label})` : code}.`);
    } catch (e) {
      preferredLanguageRef.current = prevCode;
      setPreferredLanguage(prevCode);
      setTtsLabel(`Listen · ${prevMeta ? prevMeta.native : prevCode}`);
      setErrorMsg(e instanceof Error ? e.message : "Could not save language preference.");
    }
  };

  const handleTryDemo = async () => {
    const s = await startDemoSession();
    try {
      localStorage.setItem("ripple_onboarded", "1");
    } catch {
      // Ignore storage errors in private/restricted browsers
    }
    await applySessionData(s);
    setOnboardingOpen(false);
    setStatusMsg("Switched to Live Demo (Arun).");
  };

  const clearUserState = useCallback(() => {
    sessionReqIdRef.current += 1;
    ttsReqIdRef.current += 1;
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    setTtsBusy(false);
    setTtsPlaying(false);
    setUserLabel(null);
    setEvents([]);
    setPlanBundle(null);
    setConsentAt(null);
    setPending(null);
    setPromotions([]);
    setPreferredExercises([]);
    setLoggedSlots({});
    setMuscleState(null);
    setSnapshotHash("");
    setTranscript("");
    setSwaps({});
    setStripEditor(null);
    setCopyPlanState("idle");
    setStatusMsg(null);
    setSessionState("unauthenticated");
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearUserState();
      setOnboardingOpen(true);
      setErrorMsg("Your session expired. Please sign in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, [clearUserState]);

  const handleSwitchAccount = async () => {
    await logoutAccount();
    clearUserState();
    setOnboardingOpen(true);
  };

  const stopTts = () => {
    ++ttsReqIdRef.current;
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    setTtsBusy(false);
    setTtsPlaying(false);
    const activeLangNative =
      languagesRef.current.find((l) => l.code === preferredLanguageRef.current)?.native || "தமிழ்";
    setTtsLabel(`Listen · ${activeLangNative}`);
  };

  const handleListenTamil = async () => {
    if (ttsPlaying || ttsBusy || audioRef.current) {
      stopTts();
      return;
    }
    if (!ensureConsent()) return;
    if (!planBundle) return;
    const isTamil = preferredLanguage === "ta-IN";
    const summaryText = isTamil
      ? planBundle.plan.tamil_summary ||
        `இன்னைக்கு readiness ${planBundle.plan.readiness.level}. Workout ${Math.round(planBundle.plan.workout.estimated_min)} minutes. Dinner budget ${Math.round(planBundle.plan.dinner.budget_inr)} rupees.`
      : `Today readiness is ${planBundle.plan.readiness.level}. Workout is ${Math.round(planBundle.plan.workout.estimated_min)} minutes. Dinner budget is ${Math.round(planBundle.plan.dinner.budget_inr)} rupees.`;
    const reqId = ++ttsReqIdRef.current;
    setTtsBusy(true);
    setTtsPlaying(false);
    setTtsLabel("Stop · Synthesizing…");
    setErrorMsg(null);
    try {
      const res = await synthesizeTts(summaryText, {
        languageCode: preferredLanguage,
        translate: !isTamil && preferredLanguage !== "en-IN",
      });
      if (reqId !== ttsReqIdRef.current) return;
      const audio = new Audio(`data:audio/${res.codec};base64,${res.audio_base64}`);
      audio.playbackRate = ttsSpeed;
      audioRef.current = audio;
      const getIdleLabel = () => {
        const native =
          languagesRef.current.find((l) => l.code === preferredLanguageRef.current)?.native || "தமிழ்";
        return `Listen · ${native}`;
      };
      audio.onended = () => {
        if (audioRef.current === audio) {
          audio.onended = null;
          audio.onerror = null;
          audioRef.current = null;
        }
        if (reqId !== ttsReqIdRef.current) return;
        setTtsBusy(false);
        setTtsPlaying(false);
        const idleLabel = getIdleLabel();
        setTtsLabel(res.cached ? `${idleLabel} (cached)` : idleLabel);
      };
      audio.onerror = () => {
        if (audioRef.current === audio) {
          audio.onended = null;
          audio.onerror = null;
          audioRef.current = null;
        }
        if (reqId !== ttsReqIdRef.current) return;
        setTtsBusy(false);
        setTtsPlaying(false);
        setTtsLabel(getIdleLabel());
      };
      setTtsPlaying(true);
      setTtsLabel(res.cached ? "Stop · Playing (cached)…" : "Stop · Playing…");
      await audio.play();
      if (reqId !== ttsReqIdRef.current) return;
      setStatusMsg(res.cached ? "Playing cached audio summary." : "Playing audio summary.");
    } catch (e) {
      if (reqId !== ttsReqIdRef.current) return;
      audioRef.current = null;
      setTtsPlaying(false);
      const activeLangNative =
        languagesRef.current.find((l) => l.code === preferredLanguageRef.current)?.native || "தமிழ்";
      setTtsLabel(`Listen · ${activeLangNative}`);
      setErrorMsg(e instanceof Error ? e.message : "TTS playback unavailable — text explanation remains visible.");
    } finally {
      if (reqId === ttsReqIdRef.current) {
        setTtsBusy(false);
      }
    }
  };

  const handlePromotionAction = async (
    promo: ConstraintPromotion,
    action: "accept" | "dismiss"
  ) => {
    setErrorMsg(null);
    try {
      const res = await respondConstraintPromotion({
        type: promo.type,
        value: promo.value,
        action,
      });
      setPromotions(res.promotions);
      if (res.plan_bundle) {
        setPlanBundle(res.plan_bundle);
        setSnapshotHash(res.plan_bundle.snapshot_hash);
      }
      setStatusMsg(
        action === "accept"
          ? `Promoted ${promo.label} to your standing default.`
          : `Dismissed suggestion for ${promo.label}.`
      );
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not update default constraint.");
    }
  };

  const handleDeleteAll = async () => {
    setErrorMsg(null);
    try {
      await deleteAllData();
      stopTts();
      setEvents([]);
      setPending(null);
      setPromotions([]);
      setPreferredExercises([]);
      setLoggedSlots({});
      setTranscript("");
      setConsentAt(null);
      setSnapshotHash("");
      await loadSession();
      setStatusMsg("All user data deleted and fresh demo session initialized.");
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Could not delete user data.");
    }
  };

  const todayLabel = new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date());

  return (
    <div className="relative min-h-screen bg-canvas text-ink">
      <RippleWaves />

      <div className="relative z-10 flex min-h-screen flex-col lg:flex-row">
        {/* Desktop Sidebar Rail (pinned, collapsible) */}
        <aside
          className={`hidden shrink-0 flex-col border-r border-hairline bg-rail py-5 transition-[width] duration-200 ease-out lg:sticky lg:top-0 lg:flex lg:h-screen ${
            railCollapsed ? "w-[68px] px-2.5" : "w-56 px-3.5"
          }`}
        >
          <div
            className={`mb-7 flex items-center ${
              railCollapsed ? "flex-col gap-3" : "justify-between px-2"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <WaveLogo />
              {!railCollapsed && (
                <span className="font-display text-lg font-extrabold tracking-tight text-ink">
                  RIPPLE
                </span>
              )}
            </div>
            <button
              type="button"
              onClick={() => {
                setRailCollapsed((prev) => {
                  const next = !prev;
                  try {
                    localStorage.setItem("ripple_rail_collapsed", next ? "1" : "0");
                  } catch {
                    // Ignore storage errors in restricted browsers
                  }
                  return next;
                });
              }}
              aria-label={railCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={railCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-muted transition hover:bg-surface hover:text-ink"
            >
              {railCollapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <PanelLeftClose className="h-4 w-4" />
              )}
            </button>
          </div>

          <nav className="space-y-1" aria-label="Primary navigation">
            {DAILY_NAV_ITEMS.map(({ key, labelKey, icon: Icon }) => {
              const active = tab === key;
              const label = t(uiLang, labelKey);
              return (
                <button
                  key={key}
                  type="button"
                  aria-current={active ? "page" : undefined}
                  aria-label={label}
                  title={railCollapsed ? label : undefined}
                  onClick={() => selectTab(key)}
                  className={`flex min-h-[42px] w-full items-center rounded-lg py-2 text-sm font-medium transition ${
                    railCollapsed ? "justify-center px-0" : "gap-3 px-3"
                  } ${
                    active
                      ? "bg-surface-inner font-semibold text-ink"
                      : "text-ink-muted hover:bg-surface hover:text-ink"
                  }`}
                >
                  <Icon className={`h-4 w-4 shrink-0 ${active ? "text-ember" : ""}`} />
                  {!railCollapsed && <span className="truncate">{label}</span>}
                </button>
              );
            })}
          </nav>

          <div className="mt-auto space-y-1.5 border-t border-hairline pt-3">
            <button
              type="button"
              aria-current={tab === "settings" ? "page" : undefined}
              aria-label="Profile & Settings"
              title={railCollapsed ? "Profile & Settings" : undefined}
              onClick={() => selectTab("settings")}
              className={`flex min-h-[42px] w-full items-center rounded-lg py-2 text-sm font-medium transition ${
                railCollapsed ? "justify-center px-0" : "gap-3 px-3"
              } ${
                tab === "settings"
                  ? "bg-surface-inner font-semibold text-ink"
                  : "text-ink-muted hover:bg-surface hover:text-ink"
              }`}
            >
              <Settings
                className={`h-4 w-4 shrink-0 ${tab === "settings" ? "text-ember" : ""}`}
              />
              {!railCollapsed && (
                <span className="truncate">
                  {userLabel && userLabel.trim() && userLabel.trim().toUpperCase() !== "RIPPLE"
                    ? userLabel.trim().split(" ")[0]
                    : "Profile"}
                </span>
              )}
            </button>

            <button
              type="button"
              aria-label="About RIPPLE"
              title={railCollapsed ? "About RIPPLE" : undefined}
              onClick={() => {
                setWelcomeReopened(true);
                setWelcomeOpen(true);
              }}
              className={`flex min-h-[38px] w-full items-center rounded-lg py-2 text-xs font-medium text-ink-muted transition hover:bg-surface hover:text-ink ${
                railCollapsed ? "justify-center px-0" : "gap-2.5 px-3"
              }`}
            >
              <Info className="h-3.5 w-3.5 shrink-0" />
              {!railCollapsed && <span>{t(uiLang, "nav.aboutRipple")}</span>}
            </button>

            {xrayMode && !railCollapsed && (
              <div className="mt-2 rounded-lg bg-surface p-3 text-xs">
                <p className="text-ink-muted">Sarvam Gateway</p>
                <p className="mt-1 flex items-center gap-1.5 font-medium text-ink">
                  {sarvamMode === "live" ? (
                    <Wifi className="h-3.5 w-3.5 text-sage" />
                  ) : (
                    <WifiOff className="h-3.5 w-3.5 text-ember" />
                  )}
                  {sarvamMode === "live" ? "Live API Mode" : "Manual Fallback"}
                </p>
                <p className="mt-1.5 truncate font-mono text-[10px] text-ink-muted tabular-nums">
                  {snapshotHash ? `hash ${snapshotHash.slice(0, 10)}…` : "initializing…"}
                </p>
              </div>
            )}
          </div>
        </aside>

        {/* Main Workspace */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Top Bar */}
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 lg:hidden">
                <WaveLogo />
                <span className="font-display text-base font-extrabold tracking-tight text-ink">
                  RIPPLE
                </span>
              </div>
              <div className="hidden items-center gap-2 text-xs text-ink-muted sm:inline-flex">
                <Calendar className="h-3.5 w-3.5" />
                <span>{todayLabel}</span>
              </div>
            </div>

            <div className="flex items-center gap-3">
              {sessionState === "ready" && sarvamMode === "live" ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted">
                  <span className="h-1.5 w-1.5 rounded-full bg-sage" aria-hidden="true" />
                  Live
                </span>
              ) : (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ${
                    sessionState === "error"
                      ? "bg-danger/15 text-danger"
                      : sarvamMode === "degraded_manual"
                      ? "bg-ember/15 text-ember"
                      : "bg-surface text-ink-muted"
                  }`}
                >
                  <FlaskConical className="h-3.5 w-3.5" />
                  {sessionState === "error"
                    ? "API Offline"
                    : sessionState === "loading"
                    ? "Connecting…"
                    : "Manual mode"}
                </span>
              )}
              <button
                type="button"
                onClick={() => {
                  setWelcomeReopened(true);
                  setWelcomeOpen(true);
                }}
                aria-label="About RIPPLE"
                title="About RIPPLE"
                className="flex h-8 w-8 items-center justify-center rounded-md bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink lg:hidden"
              >
                <Info className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => selectTab("settings")}
                aria-label="Profile & Settings"
                aria-current={tab === "settings" ? "page" : undefined}
                title="Profile & Settings"
                className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold transition ${
                  tab === "settings"
                    ? "bg-ember text-[#140E05] ring-2 ring-ember/30"
                    : "bg-surface-inner text-ink hover:bg-surface"
                }`}
              >
                {(() => {
                  const raw = (userLabel || "").trim();
                  if (!raw || raw.toUpperCase() === "RIPPLE" || raw.toLowerCase() === "demo") {
                    return <User className="h-4 w-4" />;
                  }
                  return raw.charAt(0).toUpperCase();
                })()}
              </button>
            </div>
          </header>

          {/* Content */}
          <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-3.5 px-4 pb-36 pt-3.5 sm:px-6 lg:pb-28">
            {sarvamMode === "degraded_manual" && sessionState === "ready" && (
              <div className="rounded-xl border border-ember/40 bg-[#1D160B] px-4 py-2.5 text-xs font-medium text-ember">
                Sarvam AI is in manual fallback mode — voice transcription and Tanglish AI parsing are temporarily unavailable. You can still log meals, adjust constraints, and manage workouts manually.
              </div>
            )}
            {statusMsg && (
              <div
                role="status"
                aria-live="polite"
                className="fixed right-4 top-16 z-40 max-w-sm rounded-md bg-sage-soft px-4 py-2.5 text-xs font-medium text-sage shadow-lg sm:right-6"
              >
                {statusMsg}
              </div>
            )}
            {errorMsg && (
              <div
                role="alert"
                aria-live="assertive"
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-danger/35 bg-danger/10 px-4 py-2.5 text-xs font-medium text-danger"
              >
                <span>{errorMsg}</span>
                {sessionState === "error" && (
                  <button
                    type="button"
                    onClick={loadSession}
                    className="rounded-full border border-danger/45 bg-danger/15 px-3 py-1 font-semibold text-danger hover:bg-danger/25"
                  >
                    Retry
                  </button>
                )}
              </div>
            )}

            {/* Focused Confirm Input overlay when a proposal is pending */}
            {hasPending && pending && (
              <ConfirmCard
                key={pending.interpretation_id}
                preferredLanguage={preferredLanguage}
                uiLang={uiLang}
                proposal={
                  pending.proposal ?? {
                    intents: ["log_meal"],
                    meal_items: [],
                    constraints: [],
                    readiness: { sleep_hours: null, fatigue: null, soreness: [], pain: [] },
                    workout_reference: { muscle: null, when: null },
                    needs_clarification: [],
                  }
                }
                resolvedMeals={pending.resolved_meals}
                nutritionLabel={pending.nutrition_label}
                messAddons={pending.mess_addons}
                rawText={pending.raw_text}
                latencyMs={pending.latency_ms}
                onConfirm={handleConfirm}
                onCancel={() => {
                  const id = pending.interpretation_id;
                  void rejectInterpretation(id).catch(() => {});
                  setPending(null);
                }}
              />
            )}

            {tab === "living" && !hasPending && (
              <>
                {/* Hero Heading */}
                <div>
                  <div className="flex flex-wrap items-end justify-between gap-3">
                    <div>
                      <h1 className="font-display text-3xl font-bold tracking-tight text-ink sm:text-4xl">
                        {(() => {
                          const hr = new Date().getHours();
                          const greet = hr < 12 ? t(uiLang, "greet.morning") : hr < 17 ? t(uiLang, "greet.afternoon") : t(uiLang, "greet.evening");
                          const first = (userLabel || "").trim().split(" ")[0];
                          const isGeneric = !first || first.toUpperCase() === "RIPPLE" || first.toLowerCase() === "demo";
                          return isGeneric ? `${greet}.` : `${greet}, ${first}.`;
                        })()}
                      </h1>
                      <p className="mt-1 text-sm text-ink-muted">
                        {(() => {
                          const p = planBundle?.plan;
                          if (!p) return "Change one thing about your day — workout and dinner adapt together.";
                          const lvl = p.readiness.level;
                          const wkMin = Math.round(p.workout.estimated_min);
                          const dnCost = Math.round(p.dinner.approx_price_inr);
                          if (lvl === "red") {
                            const pain = p.workout.pain_regions?.[0];
                            return pain
                              ? `Today's play: Protect ${pain} · ${wkMin} min mobility · ₹${dnCost} recovery dinner.`
                              : `Today's play: Recovery first · ${wkMin} min easy work · ₹${dnCost} dinner.`;
                          }
                          if (lvl === "amber") {
                            return `Today's play: Moderate output · ${wkMin} min session · ₹${dnCost} dinner.`;
                          }
                          return `Today's play: Full go · ${wkMin} min session · ₹${dnCost} protein-focused dinner.`;
                        })()}
                      </p>
                    </div>

                    {/* Simulate + Hostel kitchen + Copy Plan + Show Reasoning Toggle (Check-In Call lives in the calm bottom dock) */}
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setSimulatorOpen(true)}
                        disabled={!planBundle}
                        className="inline-flex min-h-[36px] items-center rounded-md bg-surface px-3.5 py-1.5 text-xs font-medium text-ink transition hover:bg-surface-inner disabled:opacity-50"
                      >
                        {t(uiLang, "cta.simulate")}
                      </button>
                      <button
                        type="button"
                        onClick={() => selectTab("kitchen")}
                        disabled={!planBundle}
                        className="inline-flex min-h-[36px] items-center rounded-md bg-surface px-3.5 py-1.5 text-xs font-medium text-ink-muted transition hover:bg-surface-inner hover:text-ink disabled:opacity-50"
                      >
                        {t(uiLang, "nav.kitchen")}
                      </button>
                      <button
                        type="button"
                        onClick={handleCopyPlan}
                        disabled={!planBundle}
                        aria-label="Copy today's plan as plain text"
                        className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-md px-3.5 py-1.5 text-xs font-medium transition disabled:opacity-50 ${
                          copyPlanState === "copied"
                            ? "bg-sage-soft text-sage"
                            : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
                        }`}
                      >
                        {copyPlanState === "copied" ? (
                          <Check className="h-3.5 w-3.5 shrink-0" />
                        ) : (
                          <Copy className="h-3.5 w-3.5 shrink-0" />
                        )}
                        <span>
                          {copyPlanState === "copied"
                            ? t(uiLang, "cta.copied")
                            : copyPlanState === "error"
                            ? "Copy blocked"
                            : t(uiLang, "cta.copyPlan")}
                        </span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setXrayMode((v) => !v)}
                        aria-pressed={xrayMode}
                        className={`inline-flex min-h-[36px] items-center rounded-md px-3.5 py-1.5 text-xs font-medium transition ${
                          xrayMode
                            ? "bg-sage-soft text-sage"
                            : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
                        }`}
                      >
                        {xrayMode ? "Hide reasoning" : "Show reasoning"}
                      </button>
                    </div>
                  </div>
                </div>

                {/* Unified Status & Constraints Strip (Live from Ripple Planner — NO fake %!) */}
                {(() => {
                  const p = planBundle?.plan;
                  const level = p?.readiness.level || "green";
                  const painRegions = p?.workout.pain_regions ?? [];
                  const levelColor =
                    level === "red"
                      ? "text-danger bg-danger/15"
                      : level === "amber"
                      ? "text-ember bg-ember/15"
                      : "text-sage bg-sage-soft";
                  const commitStripValue = async (kind: "time" | "budget", raw: number) => {
                    if (!Number.isFinite(raw)) return;
                    if (kind === "time") {
                      const clamped = Math.max(10, Math.min(120, Math.round(raw)));
                      setStripEditor(null);
                      await triggerQuickRipple({ time_min: clamped }, `${clamped} min workout cap`);
                    } else {
                      const clamped = Math.max(20, Math.min(500, Math.round(raw)));
                      setStripEditor(null);
                      await triggerQuickRipple({ budget_inr: clamped }, `₹${clamped} dinner cap`);
                    }
                  };
                  return (
                    <div className="ripple-card relative grid grid-cols-1 divide-y divide-white/[0.06] rounded-md sm:grid-cols-4 sm:divide-x sm:divide-y-0">
                      <div className="flex items-center justify-between gap-2 px-3.5 py-2.5">
                        <div className="flex min-w-0 items-center gap-2.5">
                          <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-md ${levelColor}`}>
                            <Activity className="h-4 w-4" />
                          </span>
                          <div className="min-w-0">
                            <p className={`text-xs font-semibold capitalize ${level === "red" ? "text-danger" : level === "amber" ? "text-ember" : "text-sage"}`}>
                              {level} Readiness
                            </p>
                            <p className="text-[11px] leading-tight text-ink-muted">
                              {p?.readiness.reasons.join(", ") || "Loading…"}
                            </p>
                          </div>
                        </div>
                        {painRegions.length > 0 && (
                          <button
                            type="button"
                            disabled={replanning}
                            onClick={async () => {
                              setReplanning(true);
                              setErrorMsg(null);
                              try {
                                const next = await clearSafetyFlag();
                                setPlanBundle(next);
                                setSnapshotHash(next.snapshot_hash);
                                setRipplePulseKey((k) => k + 1);
                                setStatusMsg(`Pain flag cleared (${painRegions.join(", ")}) — workout unlocked.`);
                              } catch (e) {
                                setErrorMsg(e instanceof Error ? e.message : "Could not clear pain flag.");
                              } finally {
                                setReplanning(false);
                              }
                            }}
                            className="shrink-0 rounded-md bg-danger/15 px-2.5 py-1 text-[11px] font-semibold text-danger transition hover:bg-danger/25 disabled:opacity-50"
                          >
                            Clear pain
                          </button>
                        )}
                      </div>

                      {/* Time cap (click-to-edit) */}
                      <div className="relative">
                        <button
                          type="button"
                          disabled={replanning || !p}
                          onClick={() => {
                            if (!p) return;
                            if (stripEditor === "time") {
                              setStripEditor(null);
                            } else {
                              setStripDraft(String(Math.round(p.constraints.time_min)));
                              setStripEditor("time");
                            }
                          }}
                          className="flex h-full w-full items-center justify-between gap-2.5 px-4 py-3 text-left transition hover:bg-surface-inner disabled:opacity-50"
                          aria-expanded={stripEditor === "time"}
                        >
                          <span className="flex items-center gap-2.5">
                            <Timer className="h-4 w-4 shrink-0 text-ink-muted" />
                            <span className="font-display text-lg font-bold text-ink tabular-nums">
                              {p ? `${p.constraints.time_min} min` : "—"}
                            </span>
                          </span>
                          <span className="text-[11px] font-medium text-ink-muted">Edit</span>
                        </button>
                        {stripEditor === "time" && (
                          <div className="absolute left-0 top-full z-30 mt-1.5 w-64 rounded-md bg-surface-inner p-3 shadow-xl ring-1 ring-white/10">
                            <p className="mb-2 text-[11px] font-semibold text-ink-muted">Available workout time (min)</p>
                            <div className="mb-2.5 grid grid-cols-3 gap-1.5">
                              {[15, 20, 30, 45, 60, 90].map((m) => (
                                <button
                                  key={m}
                                  type="button"
                                  onClick={() => void commitStripValue("time", m)}
                                  className={`rounded-md py-1.5 text-xs font-semibold tabular-nums transition ${
                                    Math.round(p?.constraints.time_min ?? 0) === m
                                      ? "bg-ember text-[#140E05]"
                                      : "bg-canvas text-ink hover:bg-surface"
                                  }`}
                                >
                                  {m}m
                                </button>
                              ))}
                            </div>
                            <form
                              onSubmit={(e) => {
                                e.preventDefault();
                                void commitStripValue("time", Number(stripDraft));
                              }}
                              className="flex gap-1.5"
                            >
                              <input
                                type="number"
                                min={10}
                                max={120}
                                value={stripDraft}
                                onChange={(e) => setStripDraft(e.target.value)}
                                aria-label="Custom workout minutes"
                                className="h-8 min-w-0 flex-1 rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums focus:outline-none focus:ring-1 focus:ring-ember"
                              />
                              <button
                                type="submit"
                                className="rounded-md bg-ember px-3 text-xs font-semibold text-[#140E05] hover:bg-ember-hover"
                              >
                                Set
                              </button>
                            </form>
                          </div>
                        )}
                      </div>

                      {/* Dinner budget cap (click-to-edit) */}
                      <div className="relative">
                        <button
                          type="button"
                          disabled={replanning || !p}
                          onClick={() => {
                            if (!p) return;
                            if (stripEditor === "budget") {
                              setStripEditor(null);
                            } else {
                              setStripDraft(String(Math.round(p.constraints.budget_inr)));
                              setStripEditor("budget");
                            }
                          }}
                          className="flex h-full w-full items-center justify-between gap-2.5 px-4 py-3 text-left transition hover:bg-surface-inner disabled:opacity-50"
                          aria-expanded={stripEditor === "budget"}
                        >
                          <span className="flex items-center gap-2.5">
                            <Wallet className="h-4 w-4 shrink-0 text-ink-muted" />
                            <span className="font-display text-lg font-bold text-ink tabular-nums">
                              {p ? `≤ ₹${p.constraints.budget_inr}` : "—"}{" "}
                              <span className="font-sans text-xs font-normal text-ink-muted">dinner</span>
                            </span>
                          </span>
                          <span className="text-[11px] font-medium text-ink-muted">Edit</span>
                        </button>
                        {stripEditor === "budget" && (
                          <div className="absolute left-0 top-full z-30 mt-1.5 w-64 rounded-md bg-surface-inner p-3 shadow-xl ring-1 ring-white/10">
                            <p className="mb-2 text-[11px] font-semibold text-ink-muted">Dinner budget cap (₹)</p>
                            <div className="mb-2.5 grid grid-cols-3 gap-1.5">
                              {[40, 60, 80, 100, 120, 150].map((b) => (
                                <button
                                  key={b}
                                  type="button"
                                  onClick={() => void commitStripValue("budget", b)}
                                  className={`rounded-md py-1.5 text-xs font-semibold tabular-nums transition ${
                                    Math.round(p?.constraints.budget_inr ?? 0) === b
                                      ? "bg-ember text-[#140E05]"
                                      : "bg-canvas text-ink hover:bg-surface"
                                  }`}
                                >
                                  ₹{b}
                                </button>
                              ))}
                            </div>
                            <form
                              onSubmit={(e) => {
                                e.preventDefault();
                                void commitStripValue("budget", Number(stripDraft));
                              }}
                              className="flex gap-1.5"
                            >
                              <input
                                type="number"
                                min={20}
                                max={500}
                                value={stripDraft}
                                onChange={(e) => setStripDraft(e.target.value)}
                                aria-label="Custom dinner budget in rupees"
                                className="h-8 min-w-0 flex-1 rounded-md bg-canvas px-2.5 text-xs text-ink tabular-nums focus:outline-none focus:ring-1 focus:ring-ember"
                              />
                              <button
                                type="submit"
                                className="rounded-md bg-ember px-3 text-xs font-semibold text-[#140E05] hover:bg-ember-hover"
                              >
                                Set
                              </button>
                            </form>
                          </div>
                        )}
                      </div>

                      <button
                        type="button"
                        disabled={replanning || !p}
                        onClick={handleToggleGym}
                        className="flex items-center gap-2.5 px-4 py-3 text-left transition hover:bg-surface-inner disabled:opacity-50"
                      >
                        <Dumbbell className={`h-4 w-4 shrink-0 ${p?.constraints.gym_ok ? "text-ink-muted" : "text-ember"}`} />
                        <span className="text-xs font-medium text-ink">
                          {p ? (p.constraints.gym_ok ? "Gym open (tap)" : "Gym closed · R3") : "—"}
                        </span>
                      </button>
                    </div>
                  );
                })()}

                {/* Standing Constraint Promotion banner (evolving context memory) */}
                {promotions.length > 0 && (
                  <div className="ripple-card-ember flex flex-wrap items-center justify-between gap-2 rounded-md px-3.5 py-2 text-xs">
                    <div className="flex min-w-0 items-center gap-2">
                      <Zap className="h-3.5 w-3.5 shrink-0 text-ember" />
                      <span className="text-ink">{promotions[0].message}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handlePromotionAction(promotions[0], "dismiss")}
                        className="min-h-[30px] rounded-md bg-surface-inner px-3 text-[11px] font-medium text-ink-muted hover:text-ink"
                      >
                        Dismiss
                      </button>
                      <button
                        type="button"
                        onClick={() => handlePromotionAction(promotions[0], "accept")}
                        className="min-h-[30px] rounded-md bg-ember px-3.5 text-[11px] font-semibold text-[#140E05] hover:bg-ember-hover"
                      >
                        Make default
                      </button>
                    </div>
                  </div>
                )}

                {/* Calm cold-start card for brand-new real users (zero fake data) */}
                {events.length === 0 && (
                  <div className="ripple-card flex flex-col gap-3 rounded-xl px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="text-sm font-semibold text-ink">Day 1 starts simple</p>
                      <p className="mt-0.5 text-xs text-ink-muted">
                        Tell me how today feels or log your first meal. Nothing is guessed until you share it.
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => setExpandTextSignal((n) => n + 1)}
                        className="min-h-[38px] rounded-lg bg-ember px-4 text-xs font-semibold text-[#140E05] hover:bg-ember-hover"
                      >
                        Tell me how today feels
                      </button>
                      <button
                        type="button"
                        onClick={() => selectTab("nutrition")}
                        className="min-h-[38px] rounded-lg bg-surface-inner px-4 text-xs font-medium text-ink hover:bg-surface"
                      >
                        Log your first meal
                      </button>
                    </div>
                  </div>
                )}

                {/* Calm Default Summary: 1 warm answer · 1 action · details behind a tap */}
                {planBundle && (() => {
                  const p = planBundle.plan;
                  const wkMin = Math.round(p.workout.estimated_min);
                  const rLevel = p.readiness.level;
                  const rLabel =
                    rLevel === "red"
                      ? "Protect & recover"
                      : rLevel === "amber"
                      ? "Go lighter tonight"
                      : "Good to train";
                  const rTone =
                    rLevel === "red"
                      ? "text-danger"
                      : rLevel === "amber"
                      ? "text-ember"
                      : "text-sage";
                  const dinnerItems = p.dinner.items || [];
                  const dinnerNames =
                    dinnerItems.length > 0
                      ? dinnerItems.map((it) => it.name).slice(0, 2).join(" + ") +
                        (dinnerItems.length > 2 ? ` +${dinnerItems.length - 2}` : "")
                      : "No combo inside cap";
                  const dnCost = Math.round(p.dinner.approx_price_inr);
                  const dnCap = Math.round(p.dinner.budget_inr);
                  const dayBudget = p.meals ? Math.round(p.meals.daily_budget_inr) : dnCap;
                  const topEx = p.workout.items[0]?.name || "Recovery flow";

                  return (
                    <div className="space-y-4">
                      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                        {/* Today's Move */}
                        <section
                          key={`summary-wk-${ripplePulseKey}`}
                          className={`ripple-card flex flex-col justify-between rounded-xl p-5 ${
                            ripplePulseKey > 0 ? "ripple-pulse-wave" : ""
                          }`}
                        >
                          <div>
                            <div className="flex items-center justify-between gap-2">
                              <h2 className="text-xs font-semibold text-ink-muted">{t(uiLang, "heading.todaysMove")}</h2>
                              <span className={`text-xs font-medium ${rTone}`}>{rLabel}</span>
                            </div>
                            <div className="mt-2 flex items-baseline gap-2">
                              <span className="font-display text-5xl font-extrabold leading-none tracking-tight text-ink tabular-nums">
                                {wkMin}
                              </span>
                              <span className="text-sm font-medium text-ink-muted">min</span>
                              {p.workout.rotation && (
                                <span
                                  className={`ml-auto rounded-full px-2 py-0.5 text-[11px] font-medium ${
                                    p.workout.rotation.missed_day
                                      ? "bg-[#241C12] text-ember"
                                      : "bg-surface-inner text-ink-muted"
                                  }`}
                                >
                                  {p.workout.rotation.label} · Next up
                                </span>
                              )}
                            </div>
                            <p className="mt-2 truncate text-xs text-ink-muted">
                              Starting with <span className="text-ink">{topEx}</span>
                              {p.workout.items.length > 1 ? ` · ${p.workout.items.length} moves` : ""}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => selectTab("train")}
                            className="mt-4 inline-flex min-h-[42px] w-full items-center justify-center gap-2 rounded-lg bg-surface-inner px-4 text-xs font-semibold text-ink transition hover:bg-ember hover:text-[#140E05]"
                          >
                            <Dumbbell className="h-3.5 w-3.5" />
                            {t(uiLang, "cta.startWorkout")}
                          </button>
                        </section>

                        {/* Tonight's Meal */}
                        <section
                          key={`summary-dn-${ripplePulseKey}`}
                          className={`ripple-card flex flex-col justify-between rounded-xl p-5 ${
                            ripplePulseKey > 0 ? "ripple-pulse-wave-delay" : ""
                          }`}
                        >
                          <div>
                            <div className="flex items-center justify-between gap-2">
                              <h2 className="text-xs font-semibold text-ink-muted">{t(uiLang, "heading.tonightsMeal")}</h2>
                              <span className="text-xs font-medium text-ink-muted tabular-nums">
                                Cap ₹{dnCap} · Day ₹{dayBudget}
                              </span>
                            </div>
                            <div className="mt-2 flex items-baseline gap-2">
                              <span className="font-display text-5xl font-extrabold leading-none tracking-tight text-ink tabular-nums">
                                ₹{dnCost}
                              </span>
                              <span className="text-sm font-medium text-ink-muted">approx</span>
                            </div>
                            <p className="mt-2 truncate text-xs text-ink-muted">
                              <span className="text-ink">{dinnerNames}</span>
                            </p>
                          </div>
                          <button
                            type="button"
                            disabled={loggingSlot || Boolean(loggedSlots.dinner) || dinnerItems.length === 0}
                            onClick={async () => {
                              setLoggingSlot(true);
                              setErrorMsg(null);
                              try {
                                await logMealsBatch(
                                  "dinner",
                                  dinnerItems.map((item) => ({
                                    food_id: item.food_id,
                                    qty: item.qty || 1,
                                  }))
                                );
                                setLoggedSlots((prev) => ({ ...prev, dinner: true }));
                                setNutritionRefresh((n) => n + 1);
                                setStatusMsg(
                                  pickClosingLine({
                                    readinessLevel: rLevel,
                                    dinnerBudgetInr: dnCap,
                                  })
                                );
                              } catch (e) {
                                setErrorMsg(e instanceof Error ? e.message : "Could not log dinner.");
                              } finally {
                                setLoggingSlot(false);
                              }
                            }}
                            className={`mt-4 inline-flex min-h-[42px] w-full items-center justify-center gap-2 rounded-lg px-4 text-xs font-semibold transition disabled:cursor-default ${
                              loggedSlots.dinner
                                ? "bg-sage-soft text-sage"
                                : "bg-ember text-[#140E05] hover:bg-ember-hover"
                            }`}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            {loggedSlots.dinner
                              ? "Dinner logged"
                              : loggingSlot
                              ? "Logging…"
                              : t(uiLang, "cta.iAteThis")}
                          </button>
                        </section>
                      </div>

                      {/* Calm Progressive Disclosure Toggles */}
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          aria-expanded={showFullDay}
                          onClick={() => setShowFullDay((v) => !v)}
                          className={`inline-flex min-h-[38px] items-center rounded-lg px-4 text-xs font-medium transition ${
                            showFullDay
                              ? "bg-surface-inner text-ink"
                              : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
                          }`}
                        >
                          {showFullDay ? t(uiLang, "cta.hideFullDay") : t(uiLang, "cta.showFullDay")}
                        </button>
                        <button
                          type="button"
                          aria-expanded={showWhyPlan}
                          onClick={() => setShowWhyPlan((v) => !v)}
                          className={`inline-flex min-h-[38px] items-center rounded-lg px-4 text-xs font-medium transition ${
                            showWhyPlan
                              ? "bg-surface-inner text-ink"
                              : "bg-surface text-ink-muted hover:bg-surface-inner hover:text-ink"
                          }`}
                        >
                          {showWhyPlan ? t(uiLang, "cta.hideWhy") : t(uiLang, "cta.whyThisPlan")}
                        </button>
                      </div>
                    </div>
                  );
                })()}

                {/* Expanded Full-Day Breakdown (Breakfast / Lunch / Dinner + full workout list) */}
                {planBundle && showFullDay && (
                  <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
                    {/* Workout Card */}
                    <section
                      key={`wk-${ripplePulseKey}`}
                      className={`ripple-card flex flex-col justify-between rounded-md p-4 ${
                        ripplePulseKey > 0 ? "ripple-pulse-wave" : ""
                      }`}
                    >
                      <div>
                        <div className="mb-2.5 flex items-center justify-between">
                          <h2 className="text-xs font-semibold text-ink-muted">
                            Workout
                          </h2>
                          {xrayMode && (
                            <span className="rounded bg-sage-soft px-2 py-0.5 text-[10px] font-medium text-sage">
                              Live Planner
                            </span>
                          )}
                        </div>

                        <div className="mb-3 flex items-baseline gap-2">
                          <span
                            key={`wk-num-${Math.round(planBundle.plan.workout.estimated_min)}-${ripplePulseKey}`}
                            className={`font-display text-[52px] font-extrabold leading-none tracking-[-0.04em] text-ink tabular-nums ${
                              ripplePulseKey > 0 ? "ripple-num-tick" : ""
                            }`}
                          >
                            {Math.round(planBundle.plan.workout.estimated_min)}
                          </span>
                          <span className="text-base font-medium text-ink-muted">min</span>
                          {planBundle.diff.has_previous &&
                            planBundle.diff.workout_duration_min.from !== planBundle.diff.workout_duration_min.to && (
                              <span className="rounded-md bg-surface-inner px-2 py-0.5 text-xs text-ink-muted line-through tabular-nums">
                                {Math.round(planBundle.diff.workout_duration_min.from)} min
                              </span>
                            )}
                        </div>

                        {planBundle.plan.workout.superset_applied && (
                          <div className="mb-2.5 flex items-center justify-between rounded-md bg-surface-inner px-3 py-2 text-xs">
                            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                              <Zap className="h-3.5 w-3.5 text-ember" />
                              Superset Mode (R1)
                            </span>
                            <span className="inline-flex items-center gap-1 text-ink-muted tabular-nums">
                              ≤30 min fit
                            </span>
                          </div>
                        )}

                        <div className="space-y-1.5">
                          {planBundle.plan.workout.items.slice(0, 4).map((ex) => {
                            const subs = ex.substitutes ?? [];
                            const swapIdx = swaps[ex.id] ?? 0;
                            const activeEx = swapIdx > 0 && subs.length > 0 ? subs[(swapIdx - 1) % subs.length] : ex;
                            const isSwapped = swapIdx > 0 && subs.length > 0;
                            return (
                              <div
                                key={ex.id}
                                className="flex items-center justify-between rounded-md bg-surface-inner px-3 py-2.5"
                              >
                                <div className="min-w-0 pr-2">
                                  <p className="flex items-center gap-1.5 truncate text-sm font-medium text-ink">
                                    <span className="truncate">{activeEx.name}</span>
                                    {isSwapped && (
                                      <span className="shrink-0 rounded bg-ember/20 px-1.5 py-0.5 text-[10px] font-semibold text-ember">
                                        Swapped
                                      </span>
                                    )}
                                    {!isSwapped && ex.is_override && xrayMode && (
                                      <span className="shrink-0 rounded bg-ember/20 px-1.5 py-0.5 text-[9px] font-bold text-ember">
                                        R11
                                      </span>
                                    )}
                                  </p>
                                  <p className="truncate text-xs capitalize text-ink-muted">
                                    {activeEx.primary_muscles.join(", ")}
                                  </p>
                                </div>
                                <span className="shrink-0 text-xs font-semibold text-ink tabular-nums">
                                  {ex.sets} × {ex.reps}
                                </span>
                              </div>
                            );
                          })}
                          {planBundle.plan.workout.items.length > 4 && (
                            <button
                              type="button"
                              onClick={() => selectTab("train")}
                              className="w-full rounded-md bg-surface-inner/70 px-3 py-2 text-center text-xs font-medium text-ink-muted transition hover:bg-surface-inner hover:text-ink"
                            >
                              +{planBundle.plan.workout.items.length - 4} more in Train
                            </button>
                          )}

                          {/* Compact muscle map + real cues on recovery days */}
                          {(planBundle.plan.readiness.level === "red" ||
                            planBundle.plan.workout.focus.toLowerCase().includes("recovery")) &&
                            planBundle.plan.workout.items.length > 0 && (
                            <div className="space-y-2.5 pt-1">
                              <MuscleMap compact data={muscleState} />
                              <div className="space-y-2 rounded-md bg-surface-inner/65 p-3 text-xs">
                                <p className="text-[11px] font-semibold text-ink">
                                  Session cues
                                </p>
                                <ul className="space-y-1 text-[11px] leading-snug text-ink-muted">
                                  {planBundle.plan.workout.items[0].cues
                                    .replace(/\.+$/, "")
                                    .split(/,\s*|\.\s+/)
                                    .map((step) => step.trim())
                                    .filter(Boolean)
                                    .slice(0, 4)
                                    .map((step, idx) => (
                                      <li key={idx} className="flex items-start gap-2">
                                        <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-sage" aria-hidden="true" />
                                        <span>{step.charAt(0).toUpperCase() + step.slice(1)}</span>
                                      </li>
                                    ))}
                                </ul>
                                {(planBundle.plan.workout.pain_regions?.length ?? 0) > 0 && (
                                  <button
                                    type="button"
                                    disabled={replanning}
                                    onClick={async () => {
                                      setReplanning(true);
                                      setErrorMsg(null);
                                      try {
                                        const next = await clearSafetyFlag();
                                        setPlanBundle(next);
                                        setSnapshotHash(next.snapshot_hash);
                                        setRipplePulseKey((k) => k + 1);
                                        setStatusMsg(
                                          `Pain flag cleared (${planBundle.plan.workout.pain_regions?.join(", ")}) — workout unlocked.`
                                        );
                                      } catch (e) {
                                        setErrorMsg(e instanceof Error ? e.message : "Could not clear pain flag.");
                                      } finally {
                                        setReplanning(false);
                                      }
                                    }}
                                    className="mt-1 inline-flex text-[11px] font-medium text-danger hover:underline disabled:opacity-50"
                                  >
                                    Clear pain flag when ready →
                                  </button>
                                )}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>

                      {(planBundle.plan.workout.excluded_by_pain.length > 0 ||
                        planBundle.plan.workout.removed_for_recovery.length > 0) && (
                        <div className="mt-3.5 flex items-center justify-between gap-2 rounded-md bg-danger/12 px-3 py-2 text-xs">
                          <div className="flex min-w-0 flex-1 items-center gap-2 font-medium text-danger">
                            <MinusCircle className="h-4 w-4 shrink-0" />
                            <span className="truncate">
                              Removed:{" "}
                              {planBundle.plan.workout.excluded_by_pain[0] ||
                                planBundle.plan.workout.removed_for_recovery[0]}
                            </span>
                          </div>
                          <span className="shrink-0 rounded bg-danger/20 px-1.5 py-0.5 text-[10px] font-semibold text-danger">
                            {planBundle.plan.workout.excluded_by_pain.length > 0 ? "R8" : "R2"}
                          </span>
                        </div>
                      )}
                    </section>

                    {/* Full-Day Meals & Budget Card (₹180 default: ₹45 / ₹65 / ₹70) */}
                    {(() => {
                      const dayMeals = planBundle.plan.meals;
                      const activeMeal = dayMeals ? dayMeals[mealTab] : planBundle.plan.dinner;
                      const slotLabel =
                        mealTab === "breakfast" ? "Breakfast" : mealTab === "lunch" ? "Lunch" : "Dinner";
                      const macros = activeMeal.macros;
                      const hasProteinPerRupee =
                        macros.protein_g !== null && activeMeal.approx_price_inr > 0;
                      const proteinPerInr = hasProteinPerRupee
                        ? macros.protein_g! / activeMeal.approx_price_inr
                        : null;
                      return (
                        <section
                          key={`dn-${ripplePulseKey}`}
                          className={`ripple-card flex flex-col justify-between rounded-md p-4 ${
                            ripplePulseKey > 0 ? "ripple-pulse-wave-delay" : ""
                          }`}
                        >
                          <div>
                            <div className="relative mb-2.5 flex items-center justify-between gap-2">
                              <h2 className="text-xs font-semibold text-ink-muted">
                                Today&apos;s Meals
                              </h2>
                              {dayMeals && (
                                <button
                                  type="button"
                                  aria-expanded={stripEditor === "daily_budget"}
                                  onClick={() => {
                                    if (stripEditor === "daily_budget") {
                                      setStripEditor(null);
                                    } else {
                                      setStripDraft(String(Math.round(dayMeals.daily_budget_inr)));
                                      setStripEditor("daily_budget");
                                    }
                                  }}
                                  className="inline-flex items-center gap-1 rounded bg-surface-inner px-2 py-0.5 text-[11px] font-medium text-ink-muted tabular-nums transition hover:bg-surface-elevated hover:text-ink"
                                  title="Click to edit total daily budget"
                                >
                                  Day ₹{Math.round(dayMeals.daily_approx_cost_inr)} / ₹{Math.round(dayMeals.daily_budget_inr)}
                                  <Pencil className="h-2.5 w-2.5 opacity-70" />
                                </button>
                              )}
                              {stripEditor === "daily_budget" && dayMeals && (
                                <div className="absolute right-0 top-7 z-30 w-64 rounded-lg border border-hairline bg-surface-elevated p-3 shadow-2xl">
                                  <p className="mb-2 text-[11px] font-semibold text-ink-muted">
                                    Daily budget (₹) · auto-splits B/L/D
                                  </p>
                                  <div className="mb-2 flex flex-wrap gap-1.5">
                                    {[120, 150, 180, 240, 300].map((d) => (
                                      <button
                                        key={d}
                                        type="button"
                                        onClick={() => {
                                          setStripEditor(null);
                                          void triggerQuickRipple(
                                            { daily_budget_inr: d },
                                            `₹${d}/day budget set (₹${Math.round(d * 45 / 180)} / ₹${Math.round(d * 65 / 180)} / ₹${d - Math.round(d * 45 / 180) - Math.round(d * 65 / 180)})`
                                          );
                                        }}
                                        className={`rounded px-2 py-1 text-[11px] font-semibold tabular-nums transition ${
                                          Math.round(dayMeals.daily_budget_inr) === d
                                            ? "bg-ember text-[#140E05]"
                                            : "bg-surface-inner text-ink hover:bg-canvas"
                                        }`}
                                      >
                                        ₹{d}
                                      </button>
                                    ))}
                                  </div>
                                  <form
                                    className="flex gap-1.5"
                                    onSubmit={(e) => {
                                      e.preventDefault();
                                      const val = Math.round(Number(stripDraft));
                                      if (!Number.isFinite(val)) return;
                                      const clamped = Math.max(60, Math.min(5000, val));
                                      setStripEditor(null);
                                      void triggerQuickRipple(
                                        { daily_budget_inr: clamped },
                                        `₹${clamped}/day budget set`
                                      );
                                    }}
                                  >
                                    <input
                                      type="number"
                                      min={60}
                                      max={5000}
                                      value={stripDraft}
                                      onChange={(e) => setStripDraft(e.target.value)}
                                      aria-label="Custom daily budget in rupees"
                                      className="w-full rounded border border-hairline bg-canvas px-2 py-1 text-xs text-ink tabular-nums"
                                    />
                                    <button
                                      type="submit"
                                      className="rounded bg-ember px-2.5 py-1 text-xs font-semibold text-[#140E05]"
                                    >
                                      Set
                                    </button>
                                  </form>
                                </div>
                              )}
                            </div>

                            {dayMeals && (
                              <div className="mb-3 grid grid-cols-3 gap-1 rounded-md bg-canvas p-1 text-[11px] font-semibold">
                                {(["breakfast", "lunch", "dinner"] as const).map((slotKey) => (
                                  <button
                                    key={slotKey}
                                    type="button"
                                    onClick={() => setMealTab(slotKey)}
                                    className={`rounded py-1 capitalize transition ${
                                      mealTab === slotKey
                                        ? "bg-surface-inner text-ink"
                                        : "text-ink-muted hover:text-ink"
                                    }`}
                                  >
                                    {slotKey}
                                  </button>
                                ))}
                              </div>
                            )}

                            <div className="mb-3 flex items-baseline gap-2.5">
                              <span
                                key={`dn-num-${Math.round(activeMeal.approx_price_inr)}-${mealTab}-${ripplePulseKey}`}
                                className={`font-display text-[52px] font-extrabold leading-none tracking-[-0.04em] text-ink tabular-nums ${
                                  ripplePulseKey > 0 ? "ripple-num-tick" : ""
                                }`}
                              >
                                ₹{Math.round(activeMeal.approx_price_inr)}
                              </span>
                              {mealTab === "dinner" &&
                                planBundle.diff.has_previous &&
                                planBundle.diff.dinner_price_inr.from !== planBundle.diff.dinner_price_inr.to && (
                                  <span className="text-base text-ink-muted line-through tabular-nums">
                                    ₹{Math.round(planBundle.diff.dinner_price_inr.from)}
                                  </span>
                                )}
                            </div>

                            <div className="mb-2.5 flex items-center justify-between gap-2 rounded-md bg-surface-inner px-3 py-2 text-xs text-ink-muted">
                              <span className="tabular-nums">
                                {slotLabel} cap ≤ ₹{Math.round(activeMeal.budget_inr)}
                              </span>
                              <span className={`text-[11px] font-semibold ${activeMeal.budget_shortfall ? "text-ember" : "text-sage"}`}>
                                {activeMeal.budget_shortfall ? "Shortfall" : "Within budget"}
                              </span>
                            </div>

                            <ul className="space-y-1.5">
                              {activeMeal.items.map((item) => (
                                <li
                                  key={`${mealTab}-${item.food_id}`}
                                  className="flex items-center justify-between rounded-md bg-surface-inner px-3 py-2 text-sm text-ink"
                                >
                                  <span>
                                    {item.name}{" "}
                                    <span className="text-xs text-ink-muted">({item.unit})</span>
                                  </span>
                                  <span className="inline-flex items-center gap-2 text-xs text-ink-muted tabular-nums">
                                    ≈₹{Math.round(item.approx_price_inr)}
                                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-sage" />
                                  </span>
                                </li>
                              ))}
                              {activeMeal.items.length === 0 && (
                                <li className="rounded-md bg-surface-inner/60 px-3 py-3 text-center text-xs text-ink-muted">
                                  No affordable {slotLabel.toLowerCase()} combo within ₹{Math.round(activeMeal.budget_inr)}.
                                </li>
                              )}
                            </ul>
                          </div>

                          <div className="mt-3.5 space-y-1.5 rounded-md bg-surface-inner px-3 py-2 text-xs text-ink-muted tabular-nums">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-ink">
                                {macros.kcal !== null ? `${Math.round(macros.kcal)} kcal` : "— kcal"}
                              </span>
                              <span>P {macros.protein_g !== null ? `${macros.protein_g} g` : "—"}</span>
                              <span>C {macros.carbs_g !== null ? `${macros.carbs_g} g` : "—"}</span>
                              <span>F {macros.fat_g !== null ? `${macros.fat_g} g` : "—"}</span>
                            </div>
                            {proteinPerInr !== null && (
                              <div className="flex items-center justify-between border-t border-white/[0.06] pt-1.5 text-[11px]">
                                <span>Protein value</span>
                                <span className="font-semibold text-sage">
                                  {proteinPerInr.toFixed(2)} g / ₹1
                                </span>
                              </div>
                            )}
                          </div>
                          {activeMeal.items.length > 0 && (
                            <button
                              type="button"
                              disabled={loggingSlot || Boolean(loggedSlots[mealTab])}
                              onClick={async () => {
                                setLoggingSlot(true);
                                setErrorMsg(null);
                                try {
                                  await logMealsBatch(
                                    mealTab,
                                    activeMeal.items.map((item) => ({
                                      food_id: item.food_id,
                                      qty: item.qty || 1,
                                    }))
                                  );
                                  setLoggedSlots((prev) => ({ ...prev, [mealTab]: true }));
                                  setNutritionRefresh((n) => n + 1);
                                  setStatusMsg(`Logged ${slotLabel} (${activeMeal.items.length} items) to Nutrition.`);
                                } catch (e) {
                                  setErrorMsg(e instanceof Error ? e.message : "Could not log meal.");
                                } finally {
                                  setLoggingSlot(false);
                                }
                              }}
                              className={`mt-2.5 flex min-h-[38px] w-full items-center justify-center gap-1.5 rounded-md text-xs font-semibold transition disabled:cursor-default ${
                                loggedSlots[mealTab]
                                  ? "bg-sage-soft text-sage"
                                  : "bg-surface-inner text-ink hover:bg-ember hover:text-[#140E05]"
                              }`}
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              {loggedSlots[mealTab]
                                ? `${slotLabel} logged today`
                                : loggingSlot
                                ? "Logging…"
                                : `I ate this (${slotLabel})`}
                            </button>
                          )}
                        </section>
                      );
                    })()}
                  </div>
                )}

                {/* Collapsible "Why this plan?" section (Diff + TTS + 5-step explainer) */}
                {planBundle && showWhyPlan && (
                  <section className="ripple-card flex flex-col justify-between rounded-md p-4">
                      <div>
                        <div className="mb-2.5 flex items-center justify-between">
                          <h2 className="text-xs font-semibold text-ink-muted">
                            Plan Diff &amp; Why
                          </h2>
                          <span className="text-[11px] font-medium text-ink-muted tabular-nums">
                            {planBundle.trace.length} rules
                          </span>
                        </div>

                        <div className="mb-2.5 space-y-1.5">
                          <div className="flex items-center justify-between gap-2 rounded-md bg-surface-inner px-3 py-2 text-xs">
                            <span className="font-medium text-ink">Workout</span>
                            {planBundle.diff.has_previous &&
                            Math.round(planBundle.diff.workout_duration_min.from) !==
                              Math.round(planBundle.diff.workout_duration_min.to) ? (
                              <span className="whitespace-nowrap font-mono tabular-nums">
                                <span className="text-ink-muted line-through decoration-ink-muted/60">
                                  {Math.round(planBundle.diff.workout_duration_min.from)} min
                                </span>{" "}
                                <span className="mx-1 font-bold text-ember">→</span>{" "}
                                <strong className="text-ember">
                                  {Math.round(planBundle.diff.workout_duration_min.to)} min
                                </strong>
                              </span>
                            ) : (
                              <span className="whitespace-nowrap font-mono text-ink-muted tabular-nums">
                                {Math.round(planBundle.diff.workout_duration_min.to)} min
                              </span>
                            )}
                          </div>
                          <div className="flex items-center justify-between gap-2 rounded-md bg-surface-inner px-3 py-2 text-xs">
                            <span className="font-medium text-ink">Dinner</span>
                            {planBundle.diff.has_previous &&
                            Math.round(planBundle.diff.dinner_price_inr.from) !==
                              Math.round(planBundle.diff.dinner_price_inr.to) ? (
                              <span className="whitespace-nowrap font-mono tabular-nums">
                                <span className="text-ink-muted line-through decoration-ink-muted/60">
                                  ₹{Math.round(planBundle.diff.dinner_price_inr.from)} dinner
                                </span>{" "}
                                <span className="mx-1 font-bold text-ember">→</span>{" "}
                                <strong className="text-ember">
                                  ₹{Math.round(planBundle.diff.dinner_price_inr.to)} dinner
                                </strong>
                              </span>
                            ) : (
                              <span className="whitespace-nowrap font-mono text-ink-muted tabular-nums">
                                ₹{Math.round(planBundle.diff.dinner_price_inr.to)} dinner
                              </span>
                            )}
                          </div>

                          {planBundle.diff.has_previous &&
                            (planBundle.diff.workout_removed?.length ?? 0) > 0 && (
                              <div className="space-y-1 rounded-md bg-surface-inner px-3 py-2 text-xs">
                                {planBundle.diff.workout_removed.map((ex, idx) => {
                                  const painLabel = planBundle.plan.workout.pain_regions?.[0];
                                  return (
                                    <div key={`rm-${ex.id}-${idx}`} className="flex flex-wrap items-center justify-between gap-1.5">
                                      <span className="text-ink-muted line-through decoration-ink-muted/60">
                                        {ex.name}
                                      </span>
                                      <span className="font-mono text-[10px] text-ember">
                                        {painLabel
                                          ? `skipped for ${painLabel} safety`
                                          : "removed to fit today"}
                                      </span>
                                    </div>
                                  );
                                })}
                              </div>
                            )}

                          {planBundle.diff.has_previous &&
                            (planBundle.diff.workout_modified?.length ?? 0) > 0 && (
                              <div className="space-y-1 rounded-md bg-surface-inner px-3 py-2 text-xs">
                                {planBundle.diff.workout_modified.map((mod, idx) => (
                                  <div key={`mod-${idx}`} className="flex flex-wrap items-center justify-between gap-1.5">
                                    <span className="text-ink">{mod.name}</span>
                                    <span className="whitespace-nowrap font-mono text-[11px] tabular-nums">
                                      <span className="text-ink-muted line-through decoration-ink-muted/60">
                                        {mod.from}
                                      </span>{" "}
                                      <span className="mx-1 text-ember">→</span>{" "}
                                      <strong className="text-ember">{mod.to}</strong>
                                    </span>
                                  </div>
                                ))}
                              </div>
                            )}
                        </div>

                        {/* Compact Who Checked This provenance strip */}
                        <div className="mb-3 rounded-md border border-hairline bg-canvas/60 px-3 py-2.5 font-mono text-[10px] leading-relaxed text-ink-muted">
                          <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                            <span className="font-semibold text-sage">Plain Python</span>
                            <span>Did every nutrition sum, budget rank, and safety check. No AI touches the math.</span>
                          </div>
                          <div className="mt-1 flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                            <span className="font-semibold text-ember">Sarvam AI</span>
                            <span>
                              {sarvamMode === "live"
                                ? "Voice, language, and optional audio summaries (live mode)."
                                : "Offline / manual mode"}
                            </span>
                          </div>
                        </div>

                        <div className="mb-3 flex flex-wrap items-center gap-1.5 rounded-md bg-sage-soft px-3 py-2 text-[11px] text-ink-muted">
                          <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-sage" />
                          <span className="font-semibold text-sage">Preserved:</span>
                          <span className="min-w-0 leading-snug text-ink">{planBundle.plan.preserved.join(" · ")}</span>
                        </div>

                        <div className="relative space-y-2.5 pl-4 text-xs">
                          <span
                            className="absolute bottom-2 left-1 top-2 w-px"
                            style={{
                              background:
                                "linear-gradient(180deg, #E89A3C 0%, rgba(232,154,60,0.45) 45%, rgba(132,186,110,0.35) 100%)",
                            }}
                            aria-hidden="true"
                          />
                          {(showAllRules ? planBundle.trace : planBundle.trace.slice(0, 3)).map((tr, i) => (
                            <div key={`${tr.rule_id}-${i}`} className="relative">
                              <span
                                className={`absolute -left-4 top-1.5 h-2 w-2 rounded-full ${
                                  i === 0 ? "bg-ember ring-2 ring-ember/25" : "bg-ink-muted/70"
                                }`}
                              />
                              <p className="mb-0.5 flex items-center gap-1.5">
                                <span
                                  className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                                    i === 0 ? "bg-ember/20 text-ember" : "bg-surface-inner text-ink-muted"
                                  }`}
                                >
                                  {tr.rule_id}
                                </span>
                                <span className="font-semibold capitalize text-ink">
                                  {tr.domain.replace("_", " ")}
                                </span>
                              </p>
                              <p className="leading-snug text-ink-muted">{tr.effect}</p>
                            </div>
                          ))}
                        </div>
                        {planBundle.trace.length > 3 && (
                          <button
                            type="button"
                            onClick={() => setShowAllRules((v) => !v)}
                            className="mt-2 text-[11px] font-medium text-ink-muted transition hover:text-ink"
                          >
                            {showAllRules ? "Show fewer rules" : `Show all ${planBundle.trace.length} rules`}
                          </button>
                        )}
                      </div>

                      <div className="mt-3.5 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={handleListenTamil}
                          className="flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-md bg-surface-inner px-4 py-2 text-xs font-semibold text-ink transition hover:bg-white/10"
                        >
                          {ttsPlaying ? (
                            <span className="inline-flex h-3.5 items-end gap-0.5" aria-hidden="true">
                              <span className="ripple-audio-bar h-3 w-0.5 rounded-full bg-ember" style={{ animationDelay: "0ms" }} />
                              <span className="ripple-audio-bar h-3.5 w-0.5 rounded-full bg-ember" style={{ animationDelay: "180ms" }} />
                              <span className="ripple-audio-bar h-2.5 w-0.5 rounded-full bg-ember" style={{ animationDelay: "90ms" }} />
                            </span>
                          ) : ttsBusy ? (
                            <Square className="h-3.5 w-3.5 fill-current text-ember" />
                          ) : (
                            <Play className="h-3.5 w-3.5 fill-current text-ink-muted" />
                          )}
                          <span>{ttsLabel}</span>
                        </button>
                        <button
                          type="button"
                          aria-label={`Audio playback speed ${ttsSpeed}x`}
                          onClick={() => {
                            const next: 1 | 1.25 | 1.5 =
                              ttsSpeed === 1 ? 1.25 : ttsSpeed === 1.25 ? 1.5 : 1;
                            setTtsSpeed(next);
                            if (audioRef.current) {
                              audioRef.current.playbackRate = next;
                            }
                          }}
                          className="min-h-[40px] shrink-0 rounded-md bg-surface-inner px-3 text-xs font-semibold text-ink-muted tabular-nums transition hover:bg-white/10 hover:text-ink"
                        >
                          {ttsSpeed}×
                        </button>
                      </div>

                      <details className="mt-3 rounded-md bg-surface-inner/60 px-3 py-2 text-[11px] text-ink-muted">
                        <summary className="cursor-pointer font-medium text-ink">
                          How RIPPLE works (5 steps)
                        </summary>
                        <ol className="mt-2 list-decimal space-y-1 pl-4">
                          <li>Listens or reads your voice, text, or nutrition labels</li>
                          <li>Checks for pain and safety signals before planning</li>
                          <li>Calculates workout and meal adjustments deterministically (missing data stays blank, never 0)</li>
                          <li>Explains the plan clearly in your preferred language</li>
                          <li>Asks for your confirmation before saving anything</li>
                        </ol>
                      </details>
                    </section>
                )}

                {/* Collapsible Event Log — visible in Why / X-Ray Mode */}
                {xrayMode && (
                <section className="ripple-card rounded-2xl px-4 py-3">
                  <button
                    type="button"
                    onClick={() => setShowRawEvents((v) => !v)}
                    className="flex w-full flex-wrap items-center justify-between gap-2 text-left text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <Database className="h-4 w-4 text-sage" />
                      <span className="font-semibold text-ink">
                        {showRawEvents ? "Hide raw event log" : "Show raw event log"}{" "}
                        <span className="text-ink-muted tabular-nums">({events.length})</span>
                      </span>
                      <span className="rounded-full border border-sage/30 bg-sage-soft px-2 py-0.5 text-[10px] font-medium text-sage">
                        Real SQLite
                      </span>
                    </div>
                    <span className="font-mono text-[10px] text-ink-muted tabular-nums">
                      {snapshotHash ? `snapshot ${snapshotHash.slice(0, 12)}…` : "—"}
                    </span>
                  </button>
                  {showRawEvents && (
                    <div className="mt-3">
                      {events.length === 0 ? (
                        <p className="text-xs text-ink-muted">
                          No live events committed yet — speak or tap a Tanglish chip below to test Saaras v4 + 105B extraction.
                        </p>
                      ) : (
                        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {events.slice(0, 6).map((ev) => (
                            <li
                              key={ev.id}
                              className="rounded-xl border border-white/10 bg-surface-inner px-3 py-2 text-[11px]"
                            >
                              <div className="mb-1 flex items-center justify-between">
                                <span className="font-semibold text-sage">{ev.event_type}</span>
                                <span className="text-ink-muted">{ev.provenance}</span>
                              </div>
                              <p className="truncate font-mono text-ink-muted">{JSON.stringify(ev.payload)}</p>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </section>
                )}
              </>
            )}

            {tab === "nutrition" && !hasPending && (
              <NutritionView
                refreshToken={nutritionRefresh}
                preferredLanguage={preferredLanguage}
                uiLang={uiLang}
                hasConsent={Boolean(consentAt)}
                sarvamMode={sarvamMode}
                onRequireConsent={() => setConsentOpen(true)}
                onDocumentParsed={(interp) => {
                  setPending(interp);
                  setStatusMsg("Menu items extracted — review and confirm before logging.");
                }}
                onPlanUpdated={(pb) => {
                  setPlanBundle(pb);
                  setSnapshotHash(pb.snapshot_hash);
                }}
                onMealLogged={refreshSessionMetadata}
                onOpenHostelKitchen={() => selectTab("kitchen")}
              />
            )}

            {tab === "kitchen" && !hasPending && planBundle && (
              <HostelKitchenModal
                open
                inline
                preferredLanguage={preferredLanguage}
                uiLang={uiLang}
                currentPlan={planBundle.plan}
                initialKitchenMode={kitchenMode}
                initialNoFridge={noFridge}
                onMealLogged={refreshSessionMetadata}
                onSaved={(updatedBundle, saved) => {
                  setKitchenMode(saved.kitchen_mode);
                  setNoFridge(saved.no_fridge);
                  setPlanBundle(updatedBundle);
                  setSnapshotHash(updatedBundle.snapshot_hash);
                  setRipplePulseKey((k) => k + 1);
                  setStatusMsg("Saved hostel kitchen mode — today's meals adapted.");
                }}
                onClose={() => selectTab("living")}
              />
            )}

            {tab === "train" && !hasPending && (
              <TrainView
                planBundle={planBundle}
                muscleState={muscleState}
                swaps={swaps}
                onSwapChange={(exId, nextIdx) => setSwaps((prev) => ({ ...prev, [exId]: nextIdx }))}
                preferredExercises={preferredExercises}
                xrayMode={xrayMode}
                sarvamMode={sarvamMode}
                hasConsent={Boolean(consentAt)}
                preferredLanguage={preferredLanguage}
                uiLang={uiLang}
                preferredLanguageLabel={activeLangMeta?.native || "தமிழ்"}
                onRequireConsent={() => setConsentOpen(true)}
                onPreferredSaved={(ids, nextPlan) => {
                  setPreferredExercises(ids);
                  setPlanBundle(nextPlan);
                  setSnapshotHash(nextPlan.snapshot_hash);
                }}
                onPlanUpdated={(nextPlan) => {
                  setPlanBundle(nextPlan);
                  setSnapshotHash(nextPlan.snapshot_hash);
                }}
                onCoachText={(t) => {
                  setTranscript(t);
                  selectTab("living");
                }}
                onNotify={handleNotify}
              />
            )}

            {tab === "progress" && !hasPending && (
              <ProgressView
                preferredLanguage={preferredLanguage}
                uiLang={uiLang}
                preferredLanguageLabel={activeLangMeta?.native || "தமிழ்"}
                xrayMode={xrayMode}
                hasConsent={Boolean(consentAt)}
                sarvamMode={sarvamMode}
                onRequireConsent={() => setConsentOpen(true)}
                onPlanUpdated={(pb) => {
                  setPlanBundle(pb);
                  setSnapshotHash(pb.snapshot_hash);
                  setNutritionRefresh((n) => n + 1);
                  fetchConstraintPromotions().then((pr) => setPromotions(pr.items)).catch(() => {});
                }}
                onNotify={handleNotify}
              />
            )}

            {tab === "settings" && !hasPending && (
              <ProfileView
                key={userLabel || "anon"}
                userLabel={userLabel ?? ""}
                preferredLanguage={preferredLanguage}
                uiLang={uiLang}
                uiLangMode={uiLangMode}
                onUiLangModeChange={handleUiLangModeChange}
                languages={languages}
                consentAt={consentAt}
                sarvamMode={sarvamMode}
                painRegions={planBundle?.plan.workout.pain_regions ?? []}
                onOpenKitchen={() => selectTab("kitchen")}
                onProfileSaved={({ label, preferredLanguage: lang, planBundle: nextPlan }) => {
                  setUserLabel(label);
                  setPreferredLanguage(lang);
                  setPlanBundle(nextPlan);
                  setSnapshotHash(nextPlan.snapshot_hash);
                }}
                onPainCleared={(nextPlan) => {
                  setPlanBundle(nextPlan);
                  setSnapshotHash(nextPlan.snapshot_hash);
                }}
                onLanguageChange={handleLanguageChange}
                onReviewConsent={() => setConsentOpen(true)}
                onRevokeConsent={handleRevokeConsent}
                onSwitchAccount={handleSwitchAccount}
                onDeleteAll={handleDeleteAll}
              />
            )}

            {/* Persistent Opaque Bottom Voice / Text Input Dock (full on Living Plan, collapsed floating Mic on sub-tabs) */}
            {tab !== "settings" && tab !== "kitchen" && (
              (tab === "living" || micExpandedOnSubtab || transcript.trim().length > 0 || hasPending) ? (
                <div className="sticky bottom-14 z-20 -mx-4 mt-auto border-t border-hairline bg-rail px-4 pb-3 pt-3 sm:-mx-6 sm:px-6 lg:bottom-0 lg:pb-4">
                  {tab !== "living" && !hasPending && (
                    <div className="mb-1.5 flex justify-end">
                      <button
                        type="button"
                        onClick={() => setMicExpandedOnSubtab(false)}
                        className="text-xs font-medium text-ink-muted hover:text-ink"
                      >
                        Collapse
                      </button>
                    </div>
                  )}
                  <MicBar
                    transcript={transcript}
                    onTranscriptChange={setTranscript}
                    onParse={handleParse}
                    onQuickRipple={(body, label) => void triggerQuickRipple(body, label)}
                    onOpenCheckInCall={() => setCheckinOpen(true)}
                    languageCode={preferredLanguage}
                    uiLang={uiLang}
                    expandTextSignal={expandTextSignal}
                    parsing={parsing}
                    disabled={sessionState !== "ready" || sarvamMode === "degraded_manual"}
                    showChips={tab === "living" && !hasPending}
                    ensureConsent={ensureConsent}
                  />
                </div>
              ) : (
                <button
                  type="button"
                  aria-label={t(uiLang, "cta.speakUpdate")}
                  title={t(uiLang, "cta.speakUpdate")}
                  onClick={() => setMicExpandedOnSubtab(true)}
                  className="fixed bottom-20 right-4 z-30 flex h-12 w-12 items-center justify-center rounded-full bg-ember text-[#140E05] shadow-lg transition hover:bg-ember-hover lg:bottom-6 lg:right-6"
                >
                  <Mic className="h-5 w-5" />
                </button>
              )
            )}
          </main>
        </div>

        {/* Fixed 5-item Mobile Bottom Tab Bar (Plan · Food · Kitchen · Train · Stats; Profile lives in top-right avatar) */}
        <nav
          className="fixed bottom-0 left-0 right-0 z-30 grid grid-cols-5 border-t border-hairline bg-rail lg:hidden"
          aria-label="Mobile navigation"
        >
          {DAILY_NAV_ITEMS.map(({ key, shortLabelKey, labelKey, icon: Icon }) => {
            const active = tab === key;
            const shortLabel = t(uiLang, shortLabelKey);
            const label = t(uiLang, labelKey);
            return (
              <button
                key={key}
                type="button"
                aria-label={label}
                aria-current={active ? "page" : undefined}
                onClick={() => selectTab(key)}
                className={`relative flex min-h-[58px] flex-col items-center justify-center gap-1 px-1 text-[11px] font-medium transition ${
                  active ? "text-ember" : "text-ink-muted hover:text-ink"
                }`}
              >
                {active && (
                  <span
                    className="absolute top-0 h-[2px] w-7 rounded-b-full bg-ember"
                    aria-hidden="true"
                  />
                )}
                <Icon className="h-[18px] w-[18px] shrink-0" />
                <span className="max-w-full truncate whitespace-nowrap">{shortLabel}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <ConsentModal
        open={consentOpen}
        onAccept={handleAcceptConsent}
        onManualOnly={() => {
          pendingParseAfterConsentRef.current = false;
          setConsentOpen(false);
          setStatusMsg("Manual-only mode active. External Sarvam AI calls are blocked.");
        }}
      />

      {welcomeOpen && (
        <WelcomeScreen
          onEnterDemo={() => dismissWelcome("demo")}
          onStartOnboarding={() => dismissWelcome("onboarding")}
          onClose={
            welcomeReopened
              ? () => {
                  setWelcomeOpen(false);
                  setWelcomeReopened(false);
                }
              : undefined
          }
        />
      )}

      <OnboardingModal
        open={onboardingOpen}
        languages={languages}
        sarvamMode={sarvamMode}
        onAuthenticated={async (session) => {
          try {
            localStorage.setItem("ripple_onboarded", "1");
          } catch {
            // Ignore storage errors in private/restricted browsers
          }
          await applySessionData(session);
          setOnboardingOpen(false);
          setStatusMsg(`Welcome, ${session.label}! Your Day 1 plan is ready.`);
        }}
        onTryDemo={handleTryDemo}
        onClose={sessionState === "ready" ? () => setOnboardingOpen(false) : undefined}
      />

      {planBundle && (
        <RippleSimulatorDrawer
          open={simulatorOpen}
          currentPlan={planBundle.plan}
          onApply={async ({ time_min, budget_inr, gym_ok }) => {
            await triggerQuickRipple(
              { time_min, budget_inr, gym_ok },
              `Simulated plan applied (${time_min} min, ₹${budget_inr} dinner, ${gym_ok ? "gym open" : "home only"})`
            );
          }}
          onClose={() => setSimulatorOpen(false)}
        />
      )}

      <CheckInCallModal
        open={checkinOpen}
        preferredLanguage={preferredLanguage}
        preferredLanguageLabel={languages.find((l) => l.code === preferredLanguage)?.native || "தமிழ்"}
        hasConsent={Boolean(consentAt)}
        sarvamMode={sarvamMode}
        onRequireConsent={() => {
          setCheckinOpen(false);
          setConsentOpen(true);
        }}
        onComplete={(res) => {
          setPending(res);
          setTranscript(res.raw_text || "");
          setTab("living");
          setStatusMsg("Check-in call ready — review and confirm below to update your plan.");
        }}
        onClose={() => setCheckinOpen(false)}
      />
    </div>
  );
}
