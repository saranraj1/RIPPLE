import type {
  ConfirmResponse,
  ConstraintPromotion,
  DemoSessionResponse,
  ExerciseCatalogItem,
  FoodSearchItem,
  InterpretResponse,
  NutritionAssessmentResponse,
  NutritionDayResponse,
  PlanBundle,
  ProgressWeekResponse,
  ResolvedMealItem,
  RippleExtractionProposal,
  TTSResponse,
  TranscribeResponse,
} from "../types/api";

const USER_ID_KEY = "ripple_user_id";

export function getSavedUserId(): string {
  return localStorage.getItem(USER_ID_KEY) || "demo-arun";
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") msg = data.detail;
      else if (data?.detail?.message) msg = data.detail.message;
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
  localStorage.setItem(USER_ID_KEY, data.user_id);
  return data;
}

export async function acceptConsent(): Promise<{ accepted: boolean; consent_sarvam_at: string }> {
  const res = await fetch("/api/consent", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ accepted: true }),
  });
  return handleJson(res);
}

export async function revokeConsent(): Promise<{ accepted: boolean; consent_sarvam_at: string | null }> {
  const res = await fetch("/api/consent", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ accepted: false }),
  });
  return handleJson(res);
}

export async function deleteAllData(): Promise<{ deleted: boolean }> {
  const res = await fetch("/api/me", {
    method: "DELETE",
    headers: { "X-User-Id": getSavedUserId() },
  });
  return handleJson(res);
}

export async function transcribeAudioBlob(blob: Blob, filename: string): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("file", blob, filename);
  form.append("language_code", "unknown");
  const res = await fetch("/api/voice/transcribe", {
    method: "POST",
    headers: { "X-User-Id": getSavedUserId() },
    body: form,
  });
  return handleJson(res);
}

export async function interpretText(text: string): Promise<InterpretResponse> {
  const res = await fetch("/api/interpret", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ text }),
  });
  return handleJson(res);
}

export async function confirmInterpretation(
  interpretationId: string,
  editedProposal: RippleExtractionProposal,
  resolvedMeals?: ResolvedMealItem[]
): Promise<ConfirmResponse> {
  const res = await fetch(`/api/interpret/${interpretationId}/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ edited_proposal: editedProposal, resolved_meals: resolvedMeals }),
  });
  return handleJson(res);
}

export async function fetchNutritionDay(dateStr?: string): Promise<NutritionDayResponse> {
  const qs = dateStr ? `?date=${encodeURIComponent(dateStr)}` : "";
  const res = await fetch(`/api/nutrition/day${qs}`, {
    headers: { "X-User-Id": getSavedUserId() },
  });
  return handleJson(res);
}

export async function fetchNutritionAssessment(days = 7): Promise<NutritionAssessmentResponse> {
  const res = await fetch(`/api/nutrition/assessment?days=${days}`, {
    headers: { "X-User-Id": getSavedUserId() },
  });
  return handleJson(res);
}

export async function searchFoodsApi(
  q: string,
  signal?: AbortSignal
): Promise<{ total?: number; items: FoodSearchItem[] }> {
  const res = await fetch(`/api/foods/search?q=${encodeURIComponent(q)}&limit=10`, { signal });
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
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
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
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ slot, items: [{ food_id: foodId, qty }] }),
  });
  return handleJson(res);
}

export async function toggleDayComplete(dateStr: string, isComplete: boolean): Promise<{ date: string; is_complete: boolean }> {
  const res = await fetch("/api/day/complete", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ date: dateStr, is_complete: isComplete }),
  });
  return handleJson(res);
}

export async function fetchPlanToday(): Promise<PlanBundle> {
  const res = await fetch("/api/plan/today", {
    headers: { "X-User-Id": getSavedUserId() },
  });
  return handleJson(res);
}

export async function replanToday(body: {
  gym_ok?: boolean;
  time_min?: number;
  budget_inr?: number;
  missed_workout?: boolean;
}): Promise<PlanBundle> {
  const res = await fetch("/api/plan/replan", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify(body),
  });
  return handleJson(res);
}

export async function synthesizeTts(text: string): Promise<TTSResponse> {
  const res = await fetch("/api/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ text, language_code: "ta-IN", speaker: "ratan" }),
  });
  return handleJson(res);
}

export async function fetchProgressWeek(): Promise<ProgressWeekResponse> {
  const res = await fetch("/api/progress/week", {
    headers: { "X-User-Id": getSavedUserId() },
  });
  return handleJson(res);
}

export async function logWorkoutSet(
  planId: string,
  payload: { exercise_id: string; set_num: number; reps: number; completed: boolean }
): Promise<{ event_id: string }> {
  const res = await fetch(`/api/workouts/${planId}/sets`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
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
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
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
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify({ preferred_exercises }),
  });
  return handleJson(res);
}

export async function fetchConstraintPromotions(): Promise<{ items: ConstraintPromotion[] }> {
  const res = await fetch("/api/constraints/promotions", {
    headers: { "X-User-Id": getSavedUserId() },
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
    headers: { "Content-Type": "application/json", "X-User-Id": getSavedUserId() },
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}
