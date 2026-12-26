export interface ClosingToneContext {
  sleepHours?: number | null;
  readinessLevel?: "green" | "amber" | "red" | string | null;
  hasPain?: boolean;
  dinnerBudgetInr?: number | null;
  missedWorkout?: boolean;
  gymOk?: boolean | null;
}

/**
 * Deterministic warm closing acknowledgement (zero extra LLM calls).
 * Picks one calm, guilt-free line grounded in real user state.
 */
export function pickClosingLine(ctx: ClosingToneContext = {}): string {
  if (ctx.hasPain || ctx.readinessLevel === "red") {
    return "Protecting your body counts as a win. Take it easy today and we'll re-check tomorrow.";
  }
  if ((typeof ctx.sleepHours === "number" && ctx.sleepHours <= 5.5) || ctx.readinessLevel === "amber") {
    return "You showed up even on low sleep. That's enough for today — rest well tonight.";
  }
  if (ctx.missedWorkout || ctx.gymOk === false) {
    return "No guilt and no make-up sets. One calm step today keeps the habit alive.";
  }
  if (typeof ctx.dinnerBudgetInr === "number" && Number.isFinite(ctx.dinnerBudgetInr) && ctx.dinnerBudgetInr <= 75) {
    return `Stretched your dinner inside ₹${Math.round(ctx.dinnerBudgetInr)} without skipping real nutrition.`;
  }
  return "Got it. Tonight's plan is updated — take it one step at a time.";
}
