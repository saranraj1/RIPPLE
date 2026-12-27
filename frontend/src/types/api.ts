export interface MealItemProposal {
  name_as_said: string;
  qty: number | null;
  unit: string | null;
  slot: "breakfast" | "lunch" | "dinner" | "snack" | null;
}

export interface ConstraintProposal {
  type: "time_min" | "budget_inr" | "gym_ok" | "equipment";
  value: number | boolean | string | null;
  scope: "today" | "this_week" | "standing";
  applies_to: "breakfast" | "lunch" | "dinner" | "workout" | null;
}

export interface SorenessItem {
  region: string;
  level: number;
}

export interface PainItem {
  region: string;
}

export interface ReadinessProposal {
  sleep_hours: number | null;
  fatigue: number | null;
  soreness: SorenessItem[];
  pain: PainItem[];
}

export interface WorkoutReference {
  muscle: string | null;
  when: string | null;
}

export interface RippleExtractionProposal {
  intents: ("log_meal" | "set_constraint" | "report_readiness" | "ask_plan")[];
  meal_items: MealItemProposal[];
  constraints: ConstraintProposal[];
  readiness: ReadinessProposal;
  workout_reference: WorkoutReference;
  needs_clarification: string[];
}

export interface StoredEvent {
  id: string;
  event_type: string;
  payload: Record<string, unknown>;
  provenance: string;
  occurred_at: string;
}

export interface LanguageOption {
  code: string;
  label: string;
  native: string;
}

export interface OnboardingProposal {
  label: string | null;
  age: number | null;
  height_cm: number | null;
  weight_kg: number | null;
  goal: "muscle_gain" | "fat_loss" | "general_fitness" | null;
  experience_level: "beginner" | "intermediate" | null;
  diet_type: "veg" | "vegetarian" | "vegan" | "eggetarian" | "non_veg" | null;
  allergens: string[];
  dinner_budget_inr: number | null;
  gym_ok: boolean | null;
  equipment: ("gym_full" | "dumbbells" | "bodyweight")[];
  time_min: number | null;
  pain_regions: string[];
  preferred_language: string | null;
  welcome_note: string | null;
}

export type KitchenMode = "full" | "kettle" | "none";

export interface PrepStep {
  step: number;
  title: string;
  detail: string;
  minutes: number;
}

export interface StandingConstraints {
  time_min?: number;
  dinner_budget_inr?: number;
  gym_ok?: boolean;
  equipment?: Array<"bodyweight" | "dumbbells" | "gym_full">;
  preferred_exercises?: string[];
  kitchen_mode?: KitchenMode;
  no_fridge?: boolean;
  [key: string]: unknown;
}

export interface ProfileUpdateRequest {
  label?: string;
  age?: number | null;
  height_cm?: number | null;
  weight_kg?: number | null;
  goal?: "muscle_gain" | "fat_loss" | "maintenance" | "general_fitness";
  experience_level?: "beginner" | "intermediate";
  diet_type?: "veg" | "vegetarian" | "vegan" | "eggetarian" | "non_veg";
  allergens?: string[];
  preferred_language?: string;
  time_min?: number;
  dinner_budget_inr?: number;
  gym_ok?: boolean;
  equipment?: Array<"bodyweight" | "dumbbells" | "gym_full">;
  kitchen_mode?: KitchenMode;
  no_fridge?: boolean;
}

export interface DemoSessionResponse {
  user_id: string;
  session_token?: string;
  username?: string | null;
  label: string;
  is_synthetic: boolean;
  profile: {
    age?: number | null;
    height_cm?: number | null;
    weight_kg?: number | null;
    goal: string;
    diet_type: string;
    allergens: string[];
    experience_level: string;
    preferred_language?: string;
    standing_constraints?: StandingConstraints;
    consent_sarvam_at: string | null;
  };
  snapshot_hash: string;
  events: StoredEvent[];
  plan_bundle?: PlanBundle;
}

export interface TranscribeResponse {
  transcript: string;
  language_code: string | null;
  language_probability: number | null;
  latency_ms: number;
}

export interface ResolvedMealItem {
  name_as_said: string;
  qty: number | null;
  unit: string | null;
  slot: string | null;
  status: "resolved" | "ambiguous" | "unresolved";
  food_id: string | null;
  food_name: string | null;
  confidence: number;
  candidates: {
    food_id: string;
    name: string;
    score: number;
    serving_unit: string;
    grams_per_unit: number;
    approx_price_inr: number;
  }[];
}

export interface NutritionLabelProposal {
  kind: "nutrition_label" | "menu";
  product_name: string | null;
  serving_size_g: number | null;
  basis: "per_100g" | "per_serving" | "unknown";
  kcal: number | null;
  protein_g: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  fiber_g: number | null;
  sugar_g: number | null;
  sodium_mg: number | null;
  servings_eaten: number;
  price_inr: number | null;
}

export interface MacroCheckResult {
  expected_kcal: number | null;
  printed_kcal: number | null;
  pct_diff: number | null;
  warning: boolean;
  warning_message: string | null;
}

export interface NutritionLabelParsed {
  proposal?: NutritionLabelProposal;
  facts: {
    product_name: string | null;
    basis: "per_100g" | "per_serving" | "unknown";
    serving_size_g: number | null;
    kcal: number | null;
    protein_g: number | null;
    carbs_g: number | null;
    fat_g: number | null;
    fiber_g: number | null;
    sugar_g: number | null;
    sodium_mg: number | null;
  };
  sanity_check: {
    estimated_kcal: number | null;
    printed_kcal: number | null;
    divergence_pct: number | null;
    has_warning: boolean;
    warning_message: string | null;
  };
  macro_check?: MacroCheckResult;
  requires_confirmation: boolean;
}

export interface MessAddonSuggestion {
  food_id: string;
  name: string;
  approx_price_inr: number;
  serving_unit: string;
  protein_g: number;
  protein_per_inr: number;
  note: string;
}

export interface InterpretResponse {
  interpretation_id: string;
  status: "pending" | "failed" | "parsed_only";
  kind?: "nutrition_label" | "menu";
  fallback?: "manual";
  error?: string;
  raw_text: string;
  nutrition_label?: NutritionLabelParsed | null;
  mess_addons?: MessAddonSuggestion[];
  proposal?: RippleExtractionProposal;
  resolved_meals?: ResolvedMealItem[];
  needs_clarification?: string[];
  latency_ms: number;
  attempts?: number;
}

export interface NutrientDayEntry {
  code: string;
  label: string;
  unit: string;
  lower_bound: number | null;
  coverage_pct: number;
  known_mass_g: number;
}

export interface NutritionDayResponse {
  date: string;
  is_complete: boolean;
  total_mass_g: number;
  approx_cost_inr: number;
  logged_item_count: number;
  unresolved_items: string[];
  nutrients: Record<string, NutrientDayEntry>;
  non_assessable: { code: string; label: string; reason: string }[];
}

export interface NutritionPatternEntry {
  code: string;
  label: string;
  unit: string;
  status: string;
  avg_lower_bound: number | null;
  avg_coverage_pct: number;
  reference: number;
  note: string;
}

export interface NutritionAssessmentResponse {
  days: number;
  complete_days: number;
  day_completeness: {
    date: string;
    label: string;
    is_complete: boolean;
    logged_item_count: number;
    approx_cost_inr: number;
  }[];
  patterns: Record<string, NutritionPatternEntry>;
  non_assessable: { code: string; label: string; reason: string }[];
  disclaimer: string;
}

export interface FoodSearchItem {
  id: string;
  name: string;
  category: string;
  serving_unit: string;
  grams_per_unit: number;
  approx_price_inr: number;
  score?: number;
}

export interface ConfirmResponse {
  confirmed: boolean;
  interpretation_id: string;
  events_created: string[];
  snapshot_hash: string;
  events: StoredEvent[];
  plan_bundle?: PlanBundle;
}

export interface ExerciseCatalogItem {
  id: string;
  name: string;
  movement_pattern: string;
  equipment: string[];
  home_suitable: boolean;
  is_compound: boolean;
  risk_tags: string[];
  cues: string;
}

export interface ExerciseSubstitute {
  id: string;
  name: string;
  movement_pattern?: string;
  equipment?: string[];
  primary_muscles: string[];
  secondary_muscles: string[];
  is_compound: boolean;
  home_suitable: boolean;
  cues: string;
}

export interface WorkoutItem {
  id: string;
  name: string;
  movement_pattern?: string;
  equipment?: string[];
  primary_muscles: string[];
  secondary_muscles: string[];
  sets: number;
  reps: string;
  rir: string;
  is_compound: boolean;
  est_min: number;
  cues: string;
  substitutes?: ExerciseSubstitute[];
  is_override?: boolean;
  override_reason?: string | null;
}

export interface DinnerItem {
  food_id: string;
  name: string;
  qty: number;
  unit: string;
  approx_price_inr: number;
  protein_g: number;
}

export interface TraceEntry {
  rule_id: string;
  domain: string;
  trigger: string;
  effect: string;
  provenance: string;
  assumption: string;
}

export interface PlanDiff {
  has_previous: boolean;
  workout_added: { id: string; name: string; sets: number; reps: string }[];
  workout_removed: { id: string; name: string }[];
  workout_modified: { id: string; name: string; field: string; from: number; to: number }[];
  workout_duration_min: { from: number; to: number };
  dinner_price_inr: { from: number; to: number };
  dinner_changed: boolean;
  preserved: string[];
  unchanged_items?: Array<{ domain: string; name: string; reason: string }>;
}

export interface DinnerPlan {
  items: DinnerItem[];
  approx_price_inr: number;
  budget_inr: number;
  budget_shortfall: boolean;
  macros: { kcal: number | null; protein_g: number | null; carbs_g: number | null; fat_g: number | null };
  price_note: string;
  prep_steps?: PrepStep[];
  kitchen_mode?: KitchenMode;
  no_fridge?: boolean;
  kitchen_note?: string | null;
}

export interface PlanData {
  rules_version: string;
  snapshot_hash: string;
  readiness: { level: "green" | "amber" | "red"; reasons: string[]; note: string };
  constraints: { time_min: number; budget_inr: number; gym_ok: boolean; equipment: string[] };
  workout: {
    focus: string;
    rotation?: {
      slot: "A" | "B" | "C";
      label: string;
      last_slot: "A" | "B" | "C" | null;
      last_completed_date: string | null;
      days_since_last: number | null;
      missed_day: boolean;
      note: string;
    };
    rotation_slot?: "A" | "B" | "C";
    items: WorkoutItem[];
    estimated_min: number;
    superset_applied: boolean;
    excluded_by_pain: string[];
    pain_regions?: string[];
    removed_for_recovery: string[];
    heuristic_note: string;
  };
  dinner: DinnerPlan;
  meals?: {
    breakfast: MealSlotPlan;
    lunch: MealSlotPlan;
    dinner: MealSlotPlan;
    daily_budget_inr: number;
    daily_approx_cost_inr: number;
    daily_incomplete_macros: boolean;
    daily_macros: { kcal: number | null; protein_g: number | null; carbs_g: number | null; fat_g: number | null };
    default_split_note?: string;
  };
  preserved: string[];
  tamil_summary?: string;
}

export interface MealSlotPlan {
  slot?: "breakfast" | "lunch" | "dinner";
  status?: "logged" | "planned";
  items: DinnerItem[];
  approx_price_inr: number;
  budget_inr: number;
  budget_shortfall: boolean;
  incomplete_macros?: boolean;
  macros: { kcal: number | null; protein_g: number | null; carbs_g: number | null; fat_g: number | null };
  price_note: string;
  prep_steps?: PrepStep[];
  kitchen_mode?: KitchenMode;
  no_fridge?: boolean;
  kitchen_note?: string | null;
}

export interface PlanBundle {
  plan_id: string;
  snapshot_hash: string;
  rules_version: string;
  plan: PlanData;
  previous_plan: PlanData | null;
  diff: PlanDiff;
  trace: TraceEntry[];
}

export interface TTSResponse {
  audio_base64: string;
  codec: string;
  cached: boolean;
  latency_ms: number;
  normalized_text: string;
  language_code?: string;
  translated?: boolean;
}

export interface ProgressWeekResponse {
  complete_food_days: number;
  window_days: number;
  sets_logged: number;
  plans_generated: number;
  feedback_summary: { accept: number; reject: number; total: number };
  day_completeness: {
    date: string;
    label: string;
    is_complete: boolean;
    logged_item_count: number;
    approx_cost_inr: number;
  }[];
  daily_protein_per_inr?: {
    date: string;
    label: string;
    protein_g: number | null;
    cost_inr: number;
    g_per_inr: number | null;
  }[];
}

export interface ConstraintPromotion {
  key: string;
  type: "time_min" | "budget_inr" | "gym_ok";
  value: number | boolean;
  count: number;
  label: string;
  message: string;
}

export interface GapSuggestion {
  food_id: string;
  name: string;
  serving_unit: string;
  grams_per_unit: number;
  approx_price_inr: number;
  contribution: number;
  unit: string;
  pct_of_reference: number;
  why: string;
}

export interface GapRescueItem {
  code: string;
  label: string;
  unit: string;
  status: string;
  avg_lower_bound: number | null;
  reference: number;
  coverage_pct: number;
  foods_with_data: string;
  reason: string;
  suggestions: GapSuggestion[];
}

export interface GapSamplePick {
  code: string;
  label: string;
  unit: string;
  foods_with_data: string;
  suggestions: GapSuggestion[];
}

export interface GapRescueResponse {
  gated: boolean;
  complete_days: number;
  min_complete_days: number;
  diet_type: string;
  allergens: string[];
  total_foods: number;
  gaps: GapRescueItem[];
  sample_picks: GapSamplePick[];
  non_assessable: { code: string; label: string; reason: string }[];
  disclaimer: string;
}

export interface SimulateRequest {
  time_min?: number;
  budget_inr?: number;
  gym_ok?: boolean;
  sleep_hours?: number;
  diet_type?: "vegan" | "vegetarian" | "eggetarian" | "non_veg";
  kitchen_mode?: KitchenMode;
  no_fridge?: boolean;
}

export interface SimulateResponse {
  simulated: boolean;
  persisted: boolean;
  overrides: Record<string, unknown>;
  current_plan: PlanData;
  plan: PlanData;
  diff: PlanDiff;
  trace: TraceEntry[];
}

export interface MemoryResponse {
  stated: {
    goal: string;
    diet_type: string;
    allergens: string[];
    preferred_language: string;
    defaults: { key: string; label: string }[];
    preferred_exercises: string[];
  };
  inferred: {
    promotions: ConstraintPromotion[];
    dismissed_promotions: string[];
    repeated_feedback: { target_type: string; target_id: string; action: string; count: number }[];
  };
  feedback_counts: {
    workout_accept: number;
    workout_reject: number;
    meal_accept: number;
    meal_reject: number;
    exercise_swap: number;
  };
}

export type MuscleStatusKey = "pain" | "sore" | "targeted" | "recent" | "ready";

export interface MuscleStateResponse {
  muscles: Record<string, { state: MuscleStatusKey; reason: string }>;
  pain_regions: string[];
  readiness_level: "green" | "amber" | "red";
}

export interface EnergyTargetEntry {
  label: string;
  kcal: number;
  delta: string;
  note: string;
}

export interface EnergyMetricsResponse {
  has_metrics: boolean;
  profile: {
    age: number | null;
    height_cm: number | null;
    weight_kg: number | null;
    goal: string;
    activity: string;
    activity_label: string;
  };
  bmi: {
    value: number;
    category: string;
    tone: "good" | "warn" | "alert";
    note: string;
  } | null;
  bmr: {
    low: number;
    high: number;
    midpoint: number;
    equation: string;
  } | null;
  tdee: {
    low: number;
    high: number;
    midpoint: number;
    multiplier: number;
    activity_label: string;
  } | null;
  targets: {
    fat_loss: EnergyTargetEntry;
    maintenance: EnergyTargetEntry;
    muscle_gain: EnergyTargetEntry;
  } | null;
  active_goal?: "fat_loss" | "maintenance" | "muscle_gain";
  active_target_kcal: number | null;
  logged_kcal: number | null;
  remaining_kcal: number | null;
  macros_logged: {
    protein_g: number | null;
    carbs_g: number | null;
    fat_g: number | null;
  };
  note?: string;
  disclaimer: string;
}

export type PantryOccasion = "post_workout" | "breakfast" | "dinner" | "snack";

export interface PantryResolvedItem {
  name_as_said: string;
  food_id: string;
  name: string;
  qty: number;
  unit: string;
  grams: number;
  approx_price_inr: number | null;
  price_source: "catalog" | "user_override";
  protein_g: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  fibre_g: number | null;
  allergens: string[];
  diet_conflict: string | null;
}

export interface PantryUnresolvedItem {
  name: string;
  status: string;
  reason: string;
}

export interface PantryRecipeTotals {
  protein_g: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  fibre_g: number | null;
  approx_price_inr: number | null;
  total_mass_g: number;
  coverage_pct: Record<string, number>;
  price_note: string;
}

export interface PantryRecipeResponse {
  title: string;
  occasion: PantryOccasion;
  kitchen_mode: KitchenMode;
  resolved_items: PantryResolvedItem[];
  unresolved_items: PantryUnresolvedItem[];
  totals: PantryRecipeTotals;
  prep_steps: PrepStep[];
  allergen_warnings: string[];
  recipe_source: "sarvam_105b" | "deterministic";
  latency_ms: number;
}
