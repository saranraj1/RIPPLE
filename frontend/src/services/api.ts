import type {
  ConfirmResponse,
  ConstraintPromotion,
  DemoSessionResponse,
  EnergyMetricsResponse,
  ExerciseCatalogItem,
  FoodSearchItem,
  GapRescueResponse,
  InterpretResponse,
  KitchenMode,
  LanguageOption,
  MemoryResponse,
  MuscleStateResponse,
  NutritionAssessmentResponse,
  NutritionDayResponse,
  NutritionLabelProposal,
  OnboardingProposal,
  PantryOccasion,
  PantryRecipeResponse,
  PlanBundle,
  ProfileUpdateRequest,
  ProgressWeekResponse,
  ResolvedMealItem,
  RippleExtractionProposal,
  SimulateRequest,
  SimulateResponse,
  StandingConstraints,
  TTSResponse,
  TranscribeResponse,
} from "../types/api";

const USER_ID_KEY = "ripple_user_id";
const SESSION_TOKEN_KEY = "ripple_session_token";

export function getSavedUserId(): string | null {
  return localStorage.getItem(USER_ID_KEY);
}

export function getSavedSessionToken(): string | null {
  return localStorage.getItem(SESSION_TOKEN_KEY);
}

export function saveAuthSession(userId: string, token?: string): void {
  localStorage.setItem(USER_ID_KEY, userId);
  if (token) {
    localStorage.setItem(SESSION_TOKEN_KEY, token);
  } else {
    localStorage.removeItem(SESSION_TOKEN_KEY);
  }
}

export function clearAuthSession(): void {
  localStorage.removeItem(USER_ID_KEY);
  localStorage.removeItem(SESSION_TOKEN_KEY);
}

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  const uid = getSavedUserId();
  if (uid) headers["X-User-Id"] = uid;
  const tok = getSavedSessionToken();
  if (tok) headers["Authorization"] = `Bearer ${tok}`;
  return headers;
}

type UnauthorizedHandler = () => void;
let unauthorizedHandler: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(cb: UnauthorizedHandler | null): void {
  unauthorizedHandler = cb;
}

function isAuthEndpointUrl(url: string): boolean {
  if (!url) return false;
  return (
    url.includes("/api/auth/") ||
    url.includes("/api/session/me") ||
    url.includes("/api/session/demo")
  );
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    if (res.status === 401 && unauthorizedHandler && !isAuthEndpointUrl(res.url)) {
      unauthorizedHandler();
    }
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        msg = data.detail;
      } else if (Array.isArray(data?.detail)) {
        const parts = data.detail
          .map((item: { loc?: unknown[]; msg?: string }) => {
            const field = Array.isArray(item?.loc) ? String(item.loc[item.loc.length - 1] ?? "") : "";
            const text = item?.msg || "invalid value";
            return field ? `${field}: ${text}` : text;
          })
          .filter(Boolean);
        if (parts.length > 0) msg = parts.join(" · ");
      } else if (data?.detail?.message) {
        msg = data.detail.message;
      }
    } catch {
      // ignore non-json error body
    }
    const err = new Error(msg) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<{ status: string; sarvam_mode: "live" | "degraded_manual" }> {
  const res = await fetch("/api/health");
  return handleJson(res);
}

export async function startDemoSession(): Promise<DemoSessionResponse> {
  const res = await fetch("/api/session/demo", { method: "POST" });
  const data = await handleJson<DemoSessionResponse>(res);
  saveAuthSession(data.user_id, data.session_token);
  return data;
}

export async function fetchCurrentSession(): Promise<DemoSessionResponse> {
  const res = await fetch("/api/session/me", { headers: authHeaders() });
  const data = await handleJson<DemoSessionResponse>(res);
  saveAuthSession(data.user_id, data.session_token);
  return data;
}

export async function fetchLanguages(): Promise<{ items: LanguageOption[] }> {
  const res = await fetch("/api/languages");
  return handleJson(res);
}

export async function parseOnboardingText(
  text: string,
  preferred_language?: string
): Promise<{ ok: boolean; proposal: OnboardingProposal | null; error?: string; fallback?: string }> {
  const res = await fetch("/api/onboarding/parse", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, preferred_language }),
  });
  return handleJson(res);
}

export async function registerAccount(payload: {
  username: string;
  password: string;
  label: string;
  preferred_language: string;
  goal: "muscle_gain" | "fat_loss" | "general_fitness";
  experience_level: "beginner" | "intermediate";
  age?: number | null;
  height_cm?: number | null;
  weight_kg?: number | null;
  diet_type: "veg" | "vegetarian" | "vegan" | "eggetarian" | "non_veg";
  allergens: string[];
  dinner_budget_inr: number;
  gym_ok: boolean;
  equipment: string[];
  time_min: number;
  pain_regions: string[];
  consent_sarvam: boolean;
}): Promise<DemoSessionResponse> {
  const res = await fetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await handleJson<DemoSessionResponse>(res);
  saveAuthSession(data.user_id, data.session_token);
  return data;
}

export async function loginAccount(username: string, password: string): Promise<DemoSessionResponse> {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await handleJson<DemoSessionResponse>(res);
  saveAuthSession(data.user_id, data.session_token);
  return data;
}

export async function logoutAccount(): Promise<void> {
  await fetch("/api/auth/logout", { method: "POST", headers: authHeaders() }).catch(() => undefined);
  clearAuthSession();
}

export interface ProfileDetailsResponse {
  user_id: string;
  username?: string | null;
  label: string;
  is_synthetic: boolean;
  consent_sarvam_at: string | null;
  age: number | null;
  height_cm: number | null;
  weight_kg: number | null;
  goal: "muscle_gain" | "fat_loss" | "general_fitness";
  diet_type: "vegetarian" | "vegan" | "eggetarian" | "non_veg";
  allergens: string[];
  experience_level: "beginner" | "intermediate";
  preferred_language: string;
  standing_constraints?: StandingConstraints;
}

export type ProfileUpdatePayload = ProfileUpdateRequest;

export async function fetchMyProfile(): Promise<ProfileDetailsResponse> {
  const res = await fetch("/api/me/profile", { headers: authHeaders() });
  return handleJson(res);
}

export async function updateProfile(
  payload: ProfileUpdatePayload
): Promise<{ profile: ProfileDetailsResponse; plan_bundle: PlanBundle }> {
  const body: ProfileUpdatePayload = {
    ...payload,
    ...(payload.kitchen_mode !== undefined ? { kitchen_mode: payload.kitchen_mode as KitchenMode } : {}),
    ...(payload.no_fridge !== undefined ? { no_fridge: Boolean(payload.no_fridge) } : {}),
  };
  const res = await fetch("/api/me/profile", {
    method: "PATCH",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleJson(res);
}

export async function updatePreferredLanguage(
  preferred_language: string
): Promise<{ preferred_language: string }> {
  const res = await fetch("/api/profile/language", {
    method: "PUT",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ preferred_language }),
  });
  return handleJson(res);
}

export async function clearSafetyFlag(region?: string): Promise<PlanBundle> {
  const res = await fetch("/api/safety/clear", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ region: region || null }),
  });
  return handleJson(res);
}

export async function dictateVoice(
  blob: Blob,
  languageCode: string,
  contextText?: string
): Promise<{ text: string; language_code: string; latency_ms: number; product: string }> {
  const form = new FormData();
  const ext = blob.type.includes("mp4") ? "mp4" : blob.type.includes("ogg") ? "ogg" : "webm";
  form.append("file", blob, `dictate.${ext}`);
  form.append("language_code", languageCode);
  if (contextText) form.append("context_text", contextText);
  const res = await fetch("/api/voice/dictate", {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  return handleJson(res);
}

export async function triageWithPrism(text: string): Promise<{
  pain_risk: boolean;
  intent_domain: string;
  urgency: string;
  source: string;
  latency_ms: number;
}> {
  const res = await fetch("/api/triage/prism", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ text }),
  });
  return handleJson(res);
}

export async function parseDocumentMenu(
  file: File,
  languageCode = "en-IN"
): Promise<InterpretResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("language_code", languageCode);
  const res = await fetch("/api/document/parse", {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  return handleJson(res);
}

export async function generateWeeklyRecap(languageCode?: string): Promise<{
  recap: string;
  model: string;
  source: string;
  language_code: string;
  translated: boolean;
  latency_ms: number;
}> {
  const res = await fetch("/api/progress/recap", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ language_code: languageCode || null }),
  });
  return handleJson(res);
}

export async function acceptConsent(): Promise<{ accepted: boolean; consent_sarvam_at: string }> {
  const res = await fetch("/api/consent", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ accepted: true }),
  });
  return handleJson(res);
}

export async function revokeConsent(): Promise<{ accepted: boolean; consent_sarvam_at: string | null }> {
  const res = await fetch("/api/consent", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ accepted: false }),
  });
  return handleJson(res);
}

export async function deleteAllData(): Promise<{ deleted: boolean }> {
  const res = await fetch("/api/me", {
    method: "DELETE",
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function transcribeAudioBlob(
  blob: Blob,
  filename: string,
  languageCode = "unknown"
): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("file", blob, filename);
  form.append("language_code", languageCode || "unknown");
  const res = await fetch("/api/voice/transcribe", {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  return handleJson(res);
}

export async function interpretText(text: string): Promise<InterpretResponse> {
  const res = await fetch("/api/interpret", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ text }),
  });
  return handleJson(res);
}

export async function confirmInterpretation(
  interpretationId: string,
  editedProposal: RippleExtractionProposal,
  resolvedMeals?: ResolvedMealItem[],
  nutritionLabel?: NutritionLabelProposal | null
): Promise<ConfirmResponse> {
  const payload: Record<string, unknown> = {
    edited_proposal: editedProposal,
    resolved_meals: resolvedMeals,
  };
  if (nutritionLabel) {
    payload.nutrition_label = nutritionLabel;
  }
  const res = await fetch(`/api/interpret/${encodeURIComponent(interpretationId)}/confirm`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function rejectInterpretation(
  interpretationId: string
): Promise<{ rejected: boolean; interpretation_id: string }> {
  const res = await fetch(`/api/interpret/${encodeURIComponent(interpretationId)}/reject`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function fetchNutritionDay(dateStr?: string): Promise<NutritionDayResponse> {
  const qs = dateStr ? `?date=${encodeURIComponent(dateStr)}` : "";
  const res = await fetch(`/api/nutrition/day${qs}`, {
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function fetchNutritionAssessment(days = 7): Promise<NutritionAssessmentResponse> {
  const res = await fetch(`/api/nutrition/assessment?days=${days}`, {
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function searchFoodsApi(
  q: string,
  signal?: AbortSignal
): Promise<{ total?: number; items: FoodSearchItem[] }> {
  const res = await fetch(`/api/foods/search?q=${encodeURIComponent(q)}&limit=10`, {
    headers: authHeaders(),
    signal,
  });
  return handleJson(res);
}

export async function updateFoodPriceApi(
  foodId: string,
  approx_price_inr: number
): Promise<{
  food_id: string;
  name: string;
  approx_price_inr: number;
  price_source: string;
  plan_bundle: PlanBundle | null;
}> {
  const res = await fetch(`/api/foods/${encodeURIComponent(foodId)}/price`, {
    method: "PATCH",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ approx_price_inr }),
  });
  return handleJson(res);
}

export async function logMealApi(
  foodId: string,
  qty: number,
  slot: string
): Promise<{ event_id: string; nutrition_day: NutritionDayResponse }> {
  const res = await fetch("/api/meals", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ slot, items: [{ food_id: foodId, qty }] }),
  });
  return handleJson(res);
}

export async function logMealsBatch(
  slot: string,
  items: { food_id: string; qty: number }[]
): Promise<{ event_id: string; nutrition_day: NutritionDayResponse }> {
  const res = await fetch("/api/meals", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ slot, items }),
  });
  return handleJson(res);
}

export async function toggleDayComplete(dateStr: string, isComplete: boolean): Promise<{ date: string; is_complete: boolean }> {
  const res = await fetch("/api/day/complete", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ date: dateStr, is_complete: isComplete }),
  });
  return handleJson(res);
}

export async function fetchPlanToday(): Promise<PlanBundle> {
  const res = await fetch("/api/plan/today", {
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function replanToday(body: {
  gym_ok?: boolean;
  time_min?: number;
  budget_inr?: number;
  daily_budget_inr?: number;
  missed_workout?: boolean;
}): Promise<PlanBundle> {
  const res = await fetch("/api/plan/replan", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleJson(res);
}

export async function synthesizeTts(
  text: string,
  options?: { languageCode?: string; translate?: boolean }
): Promise<TTSResponse> {
  const res = await fetch("/api/tts", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      text,
      language_code: options?.languageCode || "ta-IN",
      speaker: "ratan",
      translate: Boolean(options?.translate),
    }),
  });
  return handleJson(res);
}

export async function fetchProgressWeek(): Promise<ProgressWeekResponse> {
  const res = await fetch("/api/progress/week", {
    headers: authHeaders(),
  });
  return handleJson(res);
}

export interface LastLoggedExercise {
  exercise_id: string;
  date: string;
  set_num: number | null;
  reps: number | null;
  weight_kg: number | null;
  summary: string;
  is_synthetic: boolean;
  cue: string;
}

export async function fetchLastLoggedExercises(): Promise<{
  readiness_level: "green" | "amber" | "red" | string;
  items: Record<string, LastLoggedExercise>;
}> {
  const res = await fetch("/api/exercise/last-logged", { headers: authHeaders() });
  return handleJson(res);
}

export async function logWorkoutSet(
  planId: string,
  payload: {
    exercise_id: string;
    set_num?: number;
    reps?: number | null;
    weight_kg?: number | null;
    rir?: number | null;
    completed?: boolean;
  }
): Promise<{ event_id: string }> {
  const res = await fetch(`/api/workouts/${encodeURIComponent(planId)}/sets`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function submitFeedback(payload: {
  plan_id: string;
  target_type: string;
  target_id: string;
  action: "accept" | "reject";
}): Promise<{ id: string }> {
  const res = await fetch("/api/feedback", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function fetchExercises(): Promise<{ total: number; items: ExerciseCatalogItem[] }> {
  const res = await fetch("/api/exercises");
  return handleJson(res);
}

export async function savePreferredExercises(
  preferred_exercises: string[]
): Promise<{ preferred_exercises: string[]; plan_bundle: PlanBundle }> {
  const res = await fetch("/api/me/exercises", {
    method: "PUT",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ preferred_exercises }),
  });
  return handleJson(res);
}

export async function fetchConstraintPromotions(): Promise<{ items: ConstraintPromotion[] }> {
  const res = await fetch("/api/constraints/promotions", {
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function respondConstraintPromotion(payload: {
  type: ConstraintPromotion["type"];
  value: number | boolean;
  action: "accept" | "dismiss";
}): Promise<{ promoted: boolean; plan_bundle?: PlanBundle; promotions: ConstraintPromotion[] }> {
  const res = await fetch("/api/constraints/promote", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export type CheckInStep = "readiness" | "safety" | "constraints" | "done";

export interface CheckInTurnResponse {
  step: CheckInStep;
  next_step: CheckInStep;
  agent_reply: string;
  agent_reply_en: string;
  language_code: string;
  translated: boolean;
  triage: {
    pain_risk: boolean;
    intent_domain: string;
    urgency: string;
    source: string;
  } | null;
  done: boolean;
}

export async function checkinTurn(payload: {
  step: CheckInStep;
  user_text?: string;
  language_code?: string;
}): Promise<CheckInTurnResponse> {
  const res = await fetch("/api/checkin/turn", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function checkinComplete(turns: string[]): Promise<InterpretResponse> {
  const res = await fetch("/api/checkin/complete", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ turns }),
  });
  return handleJson(res);
}

export interface VoiceAgentStatus {
  mode: "live" | "fallback_inapp";
  configured: boolean;
  webhook_configured: boolean;
  agent_id: string | null;
  deployment_id: string | null;
  phone_number: string | null;
  voice: string;
  languages: string[];
  fallback_mode: string;
  sarvam_mode?: "live" | "degraded_manual";
}

export async function fetchVoiceAgentStatus(): Promise<VoiceAgentStatus> {
  const res = await fetch("/api/checkin/agent/status", { headers: authHeaders() });
  return handleJson(res);
}

export async function fetchGapRescue(): Promise<GapRescueResponse> {
  const res = await fetch("/api/nutrition/gap-rescue", { headers: authHeaders() });
  return handleJson(res);
}

export interface AskAgentResponse {
  ok: boolean;
  mode: "live" | "degraded_manual";
  agent_id: string | null;
  conversation_id: string | null;
  reply: string | null;
  latency_ms: number;
  read_only: boolean;
  error?: string;
}

export async function askNutritionAgent(question: string): Promise<AskAgentResponse> {
  const res = await fetch("/api/nutrition/ask-agent", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ question }),
  });
  return handleJson(res);
}

export async function simulatePlan(payload: SimulateRequest): Promise<SimulateResponse> {
  const body: SimulateRequest = {
    ...payload,
    ...(payload.kitchen_mode !== undefined ? { kitchen_mode: payload.kitchen_mode } : {}),
    ...(payload.no_fridge !== undefined ? { no_fridge: Boolean(payload.no_fridge) } : {}),
  };
  const res = await fetch("/api/plan/simulate", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  return handleJson(res);
}

export async function fetchMemory(): Promise<MemoryResponse> {
  const res = await fetch("/api/memory", { headers: authHeaders() });
  return handleJson(res);
}

export async function clearMemoryPreference(payload: {
  kind: "standing_default" | "dismissed_promotion" | "preferred_exercise";
  key: string;
}): Promise<{ memory: MemoryResponse; plan_bundle: PlanBundle }> {
  const res = await fetch("/api/memory/preference/clear", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function seedFiveDaySampleLog(): Promise<{
  seeded_days: number;
  new_meal_days: number;
  note: string;
  memory: MemoryResponse;
  plan_bundle: PlanBundle;
}> {
  const res = await fetch("/api/demo/seed-5d", {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function fetchMuscleState(): Promise<MuscleStateResponse> {
  const res = await fetch("/api/exercise/muscle-state", { headers: authHeaders() });
  return handleJson(res);
}

export async function flagSafetyPain(region: string): Promise<PlanBundle> {
  const res = await fetch("/api/safety/flag", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ region }),
  });
  return handleJson(res);
}

export async function copyPreviousMeals(): Promise<{
  copied_from: string;
  item_count: number;
  nutrition_day: NutritionDayResponse;
}> {
  const res = await fetch("/api/meals/copy-previous", {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function fetchEnergyMetrics(activity = "moderate"): Promise<EnergyMetricsResponse> {
  const res = await fetch(`/api/nutrition/energy?activity=${encodeURIComponent(activity)}`, {
    headers: authHeaders(),
  });
  return handleJson(res);
}

export async function updateBodyMetrics(payload: {
  age: number;
  height_cm: number;
  weight_kg: number;
  goal?: "fat_loss" | "maintenance" | "muscle_gain";
}): Promise<EnergyMetricsResponse> {
  const res = await fetch("/api/nutrition/body-metrics", {
    method: "PATCH",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function generatePantryRecipe(payload: {
  items: string[];
  kitchen_mode: KitchenMode;
  occasion: PantryOccasion;
}): Promise<PantryRecipeResponse> {
  const res = await fetch("/api/nutrition/pantry-recipe", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}
