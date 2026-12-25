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

export interface DemoSessionResponse {
  user_id: string;
  label: string;
  is_synthetic: boolean;
  profile: {
    goal: string;
    diet_type: string;
    allergens: string[];
    experience_level: string;
    consent_sarvam_at: string | null;
  };
  snapshot_hash: string;
  events: StoredEvent[];
}

export interface TranscribeResponse {
  transcript: string;
  language_code: string | null;
  language_probability: number | null;
  latency_ms: number;
}

export interface InterpretResponse {
  interpretation_id: string;
  status: "pending" | "failed";
  fallback?: "manual";
  error?: string;
  raw_text: string;
  proposal?: RippleExtractionProposal;
  needs_clarification?: string[];
  latency_ms: number;
  attempts?: number;
}

export interface ConfirmResponse {
  confirmed: boolean;
  interpretation_id: string;
  events_created: string[];
  snapshot_hash: string;
  events: StoredEvent[];
}
