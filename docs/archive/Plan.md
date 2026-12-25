> **Historical Reference (Superseded 2026-12-25):** Original multi-team planning draft preserved for context. Authoritative prototype specs live in [PRD.md](PRD.md), [TRD.md](TRD.md), [SPECS.md](SPECS.md), [DESIGN.md](DESIGN.md), [WORKFLOW.md](WORKFLOW.md), and [RIPPLE_5DAY_MASTER_PLAN.md](RIPPLE_5DAY_MASTER_PLAN.md).

# RIPPLE
## Context-Aware Personal Fitness Intelligence System

**Hackathon:** Sarvam AI Year-End Hackathon  
**Track:** Hit the Gym  
**Build duration:** 5 days  
**Product name:** RIPPLE

**Tagline:** Your day changes. Your fitness plan adapts.

---

# 1. Executive Summary

RIPPLE is an AI-powered, context-aware personal fitness intelligence system that continuously adapts an individual's nutrition and exercise plans according to their goals, nutritional intake, training history, recovery, budget, available time, equipment and everyday circumstances.

Most fitness applications treat nutrition, workouts and daily routines as separate problems. Users are expected to manually coordinate these activities and repeatedly adjust their plans whenever circumstances change.

RIPPLE takes a different approach.

It maintains an evolving representation of the user's fitness context and uses it to coordinate nutrition and exercise recommendations through one unified planning engine.

A user can simply say:

"Yesterday I trained chest. Today I only have 30 minutes, and my dinner budget is ₹70."

RIPPLE interprets the request, updates the relevant context, recalculates the workout and nutrition recommendations, and presents the changes with transparent explanations.

The central concept is:

**One person. One evolving context. One coordinated fitness intelligence system.**

RIPPLE is not another calorie tracker, workout tracker or AI chatbot. It is an adaptive planning layer that connects these activities.

---

# 2. Problem Statement

Existing fitness applications commonly focus on individual dimensions:

- Nutrition applications track calories and macronutrients.
- Workout applications generate exercise routines.
- Fitness assistants answer questions and provide generic recommendations.
- Habit trackers monitor consistency.

However, these systems often leave the user responsible for coordinating everything.

Consider a college student trying to build muscle.

Their circumstances change frequently:
- They have limited money for food.
- Their gym is occasionally unavailable.
- Their college schedule changes.
- They sometimes have less time to exercise.
- Their recovery varies.
- Their meals depend on hostel or home availability.

A workout application might recommend a 60-minute workout even when the user has only 25 minutes.

A nutrition application might recommend foods that exceed their budget.

A chatbot might understand the problem but fail to update the user's actual fitness plan.

Another important problem is nutritional visibility.

A person may consume sufficient protein and calories while still having inconsistent intake of important micronutrients. However, incomplete food logging and incomplete nutrient databases make it difficult to distinguish a genuinely low recorded intake pattern from insufficient information.

**RIPPLE addresses the coordination problem rather than treating each activity independently.**

---

# 3. Product Vision

RIPPLE aims to become a personal fitness intelligence system that understands the user's changing circumstances and coordinates the next best actions across nutrition and exercise.

## Core product pillars

### Pillar 1: Context Intelligence

Maintain an evolving understanding of:
- Personal profile and fitness goals.
- Current and temporary constraints.
- Food preferences and availability.
- Training history.
- Recovery feedback.
- Budget and available time.
- User decisions and feedback.

### Pillar 2: Nutrition Intelligence

Understand both macronutrients and selected micronutrients.

Track:
- Protein.
- Carbohydrates.
- Fat.
- Fibre.
- Iron.
- Calcium.
- Zinc.
- Magnesium.
- Potassium.
- Vitamin C.
- Vitamin A.
- Folate.

The final assessed set should be restricted to nutrients with sufficiently reliable data coverage. Fibre is included as a dietary component, not a micronutrient.

B12 and vitamin D should explicitly display "Not assessable from food logs" unless reliable data and appropriate assessment methods become available.

### Pillar 3: Exercise Intelligence

Generate and adapt workouts using:
- Fitness goals.
- Previous training sessions.
- Muscle-group training history.
- Available equipment.
- Time availability.
- Recovery feedback.
- Safety constraints.

### Pillar 4: Ripple Planning

A change in one part of the user's life should be evaluated for its impact on the overall plan.

Examples:
- Less time → shorter workout and adjusted meal timing.
- Limited budget → affordable food recommendations.
- Gym unavailable → home exercise substitutions.
- Recent muscle soreness → conservative training changes.
- Repeatedly low recorded nutrient intake → promote suitable food options.

### Pillar 5: Explainable Recommendations

Every important recommendation should answer:

1. What changed?
2. Why did it change?
3. Which user information influenced it?
4. Which planning rule was applied?
5. What assumptions or uncertainties remain?

---

# 4. Target User

**Primary demonstration persona:**

An Indian college student living in a hostel or at home who wants to improve fitness while working around limited time, budget and equipment.

Typical characteristics:
- Beginner or intermediate fitness experience.
- Muscle gain, strength or general fitness goals.
- Tamil, English or code-mixed communication.
- Indian meals and regional food preferences.
- Limited or variable daily food budget.
- Gym and home workout alternatives.

The product should support other users too. This persona is for prioritizing the first implementation, not restricting the final product.

---

# 5. Core User Experience

RIPPLE will have five primary experiences.

## 5.1 Today — Living Plan

The central dashboard.

Displays:
- Today's workout.
- Estimated workout duration.
- Nutrition overview.
- Meal suggestions.
- Important nutritional intake patterns.
- Recovery status.
- Current constraints.
- Recommendations and reasons.

The Living Plan is the primary screen, not a separate dashboard and planning module.

## 5.2 Log — Voice and Text Interaction

A persistent voice/text input experience.

Users can:
- Log meals.
- Report workouts.
- Change available time.
- Update food budgets.
- Report gym availability.
- Describe fatigue and soreness.
- Request plan adjustments.

Example:

"Morning three idlis and sambar. Lunch rice, dal and curd. I only have 70 rupees for dinner."

RIPPLE should:
1. Interpret the statement.
2. Display the transcript.
3. Identify foods and quantities.
4. Ask for clarification where necessary.
5. Show a confirmation card.
6. Save confirmed events.
7. Recalculate the plan when relevant.

## 5.3 Nutrition Intelligence

Displays:
- Daily macro intake.
- Selected micronutrient intake.
- Nutrient data coverage.
- Logging completeness.
- Seven-day intake patterns.
- Food suggestions.
- Approximate food costs.

Unknown nutrient values must never be silently treated as zero.

## 5.4 Train

Displays:
- Today's workout.
- Exercise instructions.
- Sets, repetitions and load guidance.
- Workout timer.
- Equipment alternatives.
- Exercise history.
- Muscle-group training history.
- Progression information.

Set logging should use simple controls rather than requiring voice input.

## 5.5 Progress

Displays:
- Workout consistency.
- Training history.
- Nutrition trends.
- Goal progress.
- Recommendation completion.
- User feedback.
- Weekly summaries.

Privacy, consent and data deletion controls should be accessible from settings.

---

# 6. The Signature Feature: The RIPPLE Engine

This is the most important part of the product.

RIPPLE should not merely generate a new answer when the user provides information. It should calculate how the new information affects the existing plan.

## Example workflow

### Initial state

- Goal: Muscle gain.
- Available workout time: 60 minutes.
- Gym: Available.
- Last workout: Chest.
- Dinner budget: ₹120.
- Nutrition priorities: Protein and calcium.

### New user input

"Today I have only 30 minutes. Gym is closed, and I have ₹70 for dinner."

### Context changes

- Time availability: 60 → 30 minutes.
- Gym availability: Available → Unavailable.
- Dinner budget: ₹120 → ₹70.

### Updated plan

Workout:
- Replace gym-only exercises with suitable home alternatives.
- Select a suitable training focus based on history and recovery.
- Fit the session within the available time.
- Preserve training objectives where possible.

Nutrition:
- Filter foods by diet, allergens and availability.
- Rank affordable combinations.
- Prioritize relevant nutritional needs.
- Respect the user's food preferences.

### Explanation

The Why panel displays:
- Which constraints changed.
- Which recommendations changed.
- Which rules fired.
- Which recommendations stayed unchanged.
- Why each decision was made.

The user can compare the previous plan with the updated plan.

**The Ripple Engine must use deterministic application logic. Sarvam helps interpret and communicate changes; it does not independently invent the final plan.**

---

# 7. Technical Architecture

## Architecture philosophy

Use a modular monolith.

Do not build microservices, an independent agent platform or an elaborate distributed context system in five days.

### Technology stack

Frontend:
- React.
- TypeScript.
- Vite or Next.js.
- Tailwind CSS.
- Responsive PWA-style experience.

Backend:
- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy.

Database:
- SQLite for local development.
- PostgreSQL for deployment if the hosting setup is straightforward.

AI:
- Sarvam speech-to-text.
- Sarvam language model.
- Sarvam text-to-speech.

Other:
- RapidFuzz for food matching.
- OpenAPI-generated TypeScript types.
- Pytest.
- GitHub Actions.
- HTTPS deployment.

Choose the framework the team can ship with fastest. Do not introduce a new framework merely for architectural preference.

## High-level architecture

User voice/text input
↓
Sarvam integration
↓
Context interpretation
↓
Structured proposal
↓
Pydantic validation
↓
User confirmation
↓
Event storage and context update
↓
Context snapshot builder
↓
Nutrition Engine + Exercise Engine
↓
Unified Ripple Planning Engine
↓
Updated plan + explanation trace
↓
Frontend presentation
↓
User feedback and future context updates

## Backend modules

```text
backend/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── routes/
│   │   └── dependencies.py
│   ├── core/
│   │   ├── config.py
│   │   └── security.py
│   ├── db/
│   │   ├── models.py
│   │   ├── session.py
│   │   └── seed.py
│   ├── sarvam/
│   │   ├── stt.py
│   │   ├── llm.py
│   │   └── tts.py
│   ├── interpret/
│   │   ├── extraction.py
│   │   ├── schemas.py
│   │   └── food_resolver.py
│   ├── context/
│   │   ├── events.py
│   │   ├── constraints.py
│   │   └── snapshot.py
│   ├── nutrition/
│   │   ├── calculator.py
│   │   ├── coverage.py
│   │   ├── assessment.py
│   │   └── recommendations.py
│   ├── exercise/
│   │   ├── signals.py
│   │   ├── readiness.py
│   │   ├── session_builder.py
│   │   ├── progression.py
│   │   └── safety.py
│   ├── planner/
│   │   ├── ripple.py
│   │   ├── rules.py
│   │   ├── trace.py
│   │   └── templates.py
│   └── feedback/
│       └── service.py
├── tests/
├── scripts/
└── requirements.txt
```

Frontend:

```text
frontend/
├── src/
│   ├── components/
│   │   ├── MicBar/
│   │   ├── ConfirmCard/
│   │   ├── PlanDiff/
│   │   ├── WhyPanel/
│   │   └── NutritionCards/
│   ├── pages/
│   │   ├── Today/
│   │   ├── Log/
│   │   ├── Nutrition/
│   │   ├── Train/
│   │   └── Progress/
│   ├── services/
│   ├── hooks/
│   ├── types/
│   └── App.tsx
└── package.json
```

This is a proposed structure, not a requirement to create every file on Day 1.

---

# 8. Context Engine

The context engine is the foundation of RIPPLE.

It should be implemented as a deterministic snapshot builder over stored user state and event history.

## Two types of information

### A. Current materialized state

Information that represents the user's current profile:
- Age.
- Height.
- Weight.
- Fitness goal.
- Diet type.
- Allergens.
- Standing preferences.
- Experience level.

### B. Append-only event history

Examples:
- Meal logged.
- Workout completed.
- Readiness reported.
- Constraint updated.
- Recommendation accepted.
- Recommendation rejected.
- Safety flag raised.

Temporary constraints should support:
- `today`
- `this_week`
- `standing`

A constraint should not become permanent simply because it appears once.

Repeated constraints can trigger a proposal:

"You've had only 30 minutes available on most days. Should I make that your default?"

The user must confirm.

## ContextSnapshot

```python
class ContextSnapshot(BaseModel):
    as_of: datetime

    user: UserFacts
    goal: Goal

    constraints: EffectiveConstraints

    safety: list[SafetyFlag]

    nutrition: NutritionSignals
    training: TrainingSignals
    recovery: ReadinessSignal
    feedback: FeedbackSignals

    provenance: dict[str, Provenance]

    snapshot_hash: str
```

Every important field should carry provenance:
- User stated.
- System inferred.
- Default.
- Timestamp.

### Constraint precedence

1. Safety restrictions.
2. Explicit temporary overrides.
3. This-week constraints.
4. Standing constraints.
5. Inferred information.
6. Defaults.

The context engine must never silently convert an inference into a user-confirmed fact.

---

# 9. Nutrition Intelligence

## 9.1 Food database

Create a verified seed dataset of approximately 120–150 Indian food entries.

Categories:
- South Indian tiffin.
- Rice and cereals.
- Legumes.
- Vegetables and greens.
- Dairy.
- Eggs.
- Meat and fish.
- Fruits.
- Nuts and seeds.
- Common hostel meals.

Include common Tamil aliases and romanized variations.

Examples:
- Idli / இட்லி / idly.
- Dosa / தோசை / dosai.
- Sambar / சாம்பார்.
- Keerai / கீரை.
- Curd / தயிர்.

Do not attempt to build a full recipe-generation engine.

## 9.2 Food resolution

Use this pipeline:

1. Normalize input.
2. Check exact aliases.
3. Apply transliteration normalization.
4. Run fuzzy matching.
5. Automatically resolve only high-confidence matches with a clear margin.
6. Otherwise ask the user to choose from candidate foods.
7. If unresolved, exclude it from nutrient totals and flag incomplete data.

The language model must never invent nutrient values or guess ingredients for an unidentified dish.

## 9.3 Nutrient calculation

Store nutrient values per 100 g.

Unknown values must be NULL.

```python
grams = quantity * portion.grams_per_unit

nutrient_value = (
    grams / 100 * food.nutrient_per_100g
)
```

If the underlying nutrient value is unknown, the result remains unknown.

For every nutrient, calculate:

- Known nutrient total.
- Data coverage.
- Total logged food mass.

Example display:

"At least 410 mg calcium, based on 84% of logged food mass with available calcium data."

## 9.4 Logging completeness

A day can be marked complete by the user or confirmed through an evening prompt.

A heuristic based on multiple eating occasions can be used to suggest completion, but should not silently assume that all meals were logged.

Incomplete days must not be treated as zero-intake days.

## 9.5 Intake pattern assessment

Use a seven-day window and appropriate official reference values.

A possible initial engineering policy:
- Fewer than four complete days: insufficient logging.
- Less than 80% nutrient data coverage: insufficient data.
- Intake at or above reference: on track.
- Lower recorded intake: below reference.
- Repeatedly low recorded intake across complete days: consistently low.

These thresholds are prototype assumptions, not clinical standards. Document and validate them.

Use the wording:

"Your logged calcium intake has averaged 58% of the selected reference across five complete days. This describes food logs, not your blood calcium level."

Never diagnose nutrient deficiency.

## 9.6 Reference values and sources

Use:
- ICMR-NIN dietary reference values.
- IFCT 2017 where applicable.
- INDB where access and licensing permit.
- USDA FoodData Central only as supplementary data.

Verify source versions, permissions and redistribution conditions before publishing the dataset.

## 9.7 Food prices

Food prices should be manually seeded as approximate values.

Display:
"Approximate price — user editable."

Do not represent estimates as real-time market prices.

---

# 10. Exercise Intelligence

Use a deterministic template-and-rules system.

Do not train a machine-learning recommender.

## Exercise library

Target: 50–60 exercises.

Each exercise should include:
- Name.
- Primary and secondary muscles.
- Movement pattern.
- Equipment requirements.
- Compound/accessory classification.
- Difficulty.
- Risk tags.
- Home suitability.
- Substitution group.
- Instructional cues.

## Training history

Record:
- Workout date.
- Exercise.
- Sets.
- Repetitions.
- Weight.
- RIR, if available.
- Session duration.
- User-reported effort.

Derived signals:
- Last trained per muscle.
- Weekly hard sets.
- Recent training volume.
- Last top set.
- Optional estimated one-repetition maximum.

## Workout generation

1. Evaluate the user's goal.
2. Review recent training history.
3. Evaluate available equipment.
4. Apply safety restrictions.
5. Select appropriate movement patterns.
6. Estimate workout duration.
7. Fit the session into available time.
8. Apply conservative progression rules.

## Time adaptation

Estimate:

```python
estimated_time = (
    warmup_time
    + exercise_work_time
    + rest_time
)
```

If the workout exceeds the available time:
- Reduce sets within safe limits.
- Remove lower-priority accessories.
- Preserve the primary training objective where feasible.
- Never promise a duration that the estimated session cannot meet.

## Progression

Use conservative double progression:
- Increase repetitions within the target range.
- Increase load only after performance criteria are met.
- Hold load when repetitions are missed.
- Reduce load conservatively after repeated performance drops.

For users without exercise history, provide effort guidance rather than fabricated starting weights.

## Recovery

Collect:
- Sleep duration.
- Fatigue.
- Muscle soreness.
- Pain separately from soreness.

Possible readiness categories:
- Green: proceed as planned.
- Amber: reduce volume or avoid affected muscle groups.
- Red: rest or choose conservative light activity.

These are heuristic planning signals, not medical assessments.

Pain or injury must trigger conservative restrictions and a recommendation to seek qualified professional guidance. RIPPLE must not provide rehabilitation or injury-treatment instructions.

---

# 11. Ripple Planning Rules

The planner computes independent signals first, then applies decisions in a fixed order.

Proposed initial rules:

| ID | Trigger | Effect |
|---|---|---|
| R1 | Available time below planned duration | Compress workout and recalculate meal timing where needed |
| R2 | Poor readiness and repeated low recorded energy intake | Conservative workout and affordable energy-food suggestions |
| R3 | Gym unavailable | Substitute appropriate home exercises |
| R4 | Tight food budget and supported nutrient priorities | Rank affordable food options |
| R5 | Workout scheduled | Position meal suggestions relative to workout time |
| R6 | Rest day | Do not automatically push extra calories |
| R7 | Repeated low recorded nutrient intake with sufficient data | Promote relevant food priorities |
| R8 | Pain or injury flag | Exclude exercises that could aggravate the affected region |
| R9 | Missed workout | Reorganize schedule without compensatory volume |
| R10 | Incomplete food logging | Avoid claims of low intake |

## Planner pseudocode

```python
def plan_day(snapshot):
    trace = Trace()

    readiness = assess_readiness(
        snapshot,
        trace
    )

    workout = exercise.plan_session(
        snapshot,
        readiness,
        trace
    )

    priorities = nutrition.pick_priorities(
        snapshot,
        workout,
        trace
    )

    meals = nutrition.suggest(
        snapshot,
        priorities,
        workout.window,
        trace
    )

    plan = apply_cross_domain_rules(
        snapshot,
        readiness,
        workout,
        meals,
        trace
    )

    validate_hard_constraints(plan, snapshot)

    return plan
```

The planner must be deterministic: the same snapshot and rules version should produce the same plan.

Every plan should preserve:
- Snapshot.
- Snapshot hash.
- Rules version.
- Previous plan reference.
- Recommendation trace.

---

# 12. Sarvam AI Integration

Sarvam is a core interaction layer, not a decorative chatbot integration.

Use Sarvam for:
- Speech-to-text.
- Natural-language interpretation.
- Structured extraction proposals.
- Tamil and English explanations where supported.
- Text-to-speech.

Exact model names, API versions, supported formats, limits and hackathon credits must be verified against current official documentation.

## Voice interaction pipeline

```text
User speaks
    ↓
Browser records audio
    ↓
FastAPI receives audio
    ↓
Sarvam speech-to-text
    ↓
Transcript shown to user
    ↓
Sarvam language model interprets transcript
    ↓
Pydantic validation
    ↓
Deterministic food and constraint resolution
    ↓
Confirmation card
    ↓
User confirms
    ↓
Events stored
    ↓
Context snapshot rebuilt
    ↓
Ripple planner executes
    ↓
Plan diff + Why panel
    ↓
Optional Sarvam TTS
```

Do not implement streaming voice unless the complete basic pipeline is already stable.

## Structured extraction

Sarvam should produce a proposal similar to:

```json
{
  "intents": [
    "log_meal",
    "set_constraint",
    "ask_plan"
  ],
  "meal_items": [
    {
      "name_as_said": "idli",
      "qty": 3,
      "unit": "piece",
      "slot": "breakfast"
    }
  ],
  "constraints": [
    {
      "type": "time_min",
      "value": 30,
      "scope": "today"
    },
    {
      "type": "budget_inr",
      "value": 70,
      "applies_to": "dinner"
    }
  ],
  "needs_clarification": []
}
```

The model must extract what was said, not invent facts.

Every state-changing proposal must:
1. Pass schema validation.
2. Pass range checks.
3. Pass deterministic resolution.
4. Be confirmed by the user.

If parsing fails, allow one repair attempt, then fall back to editable manual input.

## Evaluation

Create 30–40 labelled utterances across:
- Tamil.
- English.
- Code-mixed Tamil-English.

Measure:
- Valid structured output rate.
- Field-level extraction accuracy.
- Food-name extraction accuracy.
- Quantity extraction accuracy.
- Latency.

Present actual results, not fabricated accuracy numbers.

---

# 13. Database Design

Core tables:

### Identity
- users
- profiles
- consents

### Context
- events
- constraints
- safety_flags
- readiness_checkins

### Nutrition
- nutrients
- reference_values
- foods
- food_nutrients
- food_aliases
- food_portions
- food_prices

### Nutrition logs
- meals
- meal_items
- day_status

### Exercise
- exercises
- workout_sessions
- set_logs

### Planning
- plans
- recommendation_feedback

### AI interpretation
- interpretations

Use nullable nutrient values, source provenance, user ownership checks and deletion cascades.

For the hackathon, keep schema management simple and use a reset-and-seed script. Introduce migrations if deployed data must survive ongoing schema changes.

---

# 14. API Design

Core REST endpoints:

| Endpoint | Purpose |
|---|---|
| POST /api/session/demo | Start demo session |
| GET/PUT /api/me/profile | Read or update profile |
| POST /api/consent | Record consent |
| DELETE /api/me | Delete user data |
| POST /api/voice/transcribe | Speech-to-text |
| POST /api/interpret | Interpret natural-language input |
| POST /api/interpret/{id}/confirm | Confirm and commit proposal |
| GET /api/foods/search | Search foods |
| POST /api/meals | Log meals |
| POST /api/day/complete | Mark food log complete |
| GET /api/nutrition/day | Daily nutrient summary |
| GET /api/nutrition/assessment | Intake pattern assessment |
| GET /api/nutrition/suggestions | Food recommendations |
| POST /api/readiness | Readiness check-in |
| GET /api/plan/today | Today's plan |
| POST /api/plan/replan | Recalculate after context change |
| GET /api/plan/{id}/trace | Explain plan decisions |
| POST /api/workouts/{id}/sets | Log exercise sets |
| POST /api/feedback | Accept or reject recommendation |
| GET /api/progress/week | Weekly summary |
| POST /api/tts | Text-to-speech |

Generate frontend TypeScript types from the backend OpenAPI schema.

---

# 15. Five-Day Execution Strategy

## Development principle

Build a working vertical slice every day.

Do not spend the first four days building independent modules and attempt integration on the last day.

Deploy from Day 1 and demonstrate progress daily.

## Pre-Day 1: Two-hour preparation

- Verify current Sarvam API documentation.
- Test Tamil, English and code-mixed speech.
- Verify audio formats and length limits.
- Test structured extraction.
- Test Tamil TTS.
- Check API credits and rate limits.
- Verify nutrition dataset licensing.
- Read the actual hackathon judging rubric.
- Finalize the framework and deployment strategy.

## Day 1 — Foundation and First Working Journey

**Goal:** A deployed application that can understand and store a basic user interaction.

Tasks:
- Initialize repository.
- Establish frontend and backend.
- Configure database.
- Create core database tables.
- Implement demo persona sessions.
- Implement user profile.
- Implement event storage.
- Build context snapshot v0.
- Integrate Sarvam STT.
- Integrate basic LLM extraction.
- Validate extracted proposals.
- Create the first confirmation card.
- Deploy HTTPS application.
- Test microphone on a real phone.

**Exit criteria:**
A user can open RIPPLE, speak a Tamil or English request, see the transcript and structured interpretation, confirm the input, and store the event.

A working deployed URL must exist.

## Day 2 — Nutrition Intelligence

**Goal:** Real food logging and nutrient calculation.

Tasks:
- Seed at least 100 verified food entries.
- Build food aliases and portions.
- Implement food resolver.
- Implement manual meal logging.
- Implement voice meal logging.
- Implement nutrient calculations.
- Implement nullable nutrient propagation.
- Implement nutrient coverage.
- Implement day completeness.
- Implement seven-day intake pattern assessment.
- Build Nutrition screen.
- Write calculation tests.

**Exit criteria:**
A user can log Indian meals and see macro/micronutrient totals, data coverage, incomplete logging states and supported intake patterns.

## Day 3 — Exercise and Ripple Core

**Goal:** Generate a context-aware workout and coordinate it with nutrition.

Tasks:
- Seed exercise library.
- Implement workout history.
- Implement set logging.
- Implement readiness check-in.
- Implement training signals.
- Implement time-based workout selection.
- Implement equipment substitutions.
- Implement conservative progression.
- Implement exercise safety restrictions.
- Implement nutrition recommendation ranking.
- Implement planning rules R1–R10.
- Implement plan trace.
- Implement plan versioning.
- Write scenario tests.

**Exit criteria:**
Changing time, equipment or recovery information changes the workout appropriately. Budget and nutrition context influence food suggestions. The planner returns an inspectable explanation trace.

## Day 4 — Product Experience and Integration

**Goal:** The full user journey works from the interface.

Tasks:
- Build Today/Living Plan.
- Build Nutrition screen.
- Build Train screen.
- Build Progress screen.
- Integrate voice confirmation.
- Build plan comparison/diff.
- Build Why panel.
- Add Tamil and English explanation templates.
- Integrate TTS where stable.
- Implement feedback.
- Add synthetic demo personas and labelled history.
- Test on mobile browsers.
- Run complete end-to-end journey.

**Exit criteria:**
A stranger can use the application without database edits or developer intervention.

## Day 5 — Validation and Submission

**Morning:**
- Freeze features at noon.
- Run calculation tests.
- Run exercise safety tests.
- Run extraction evaluation.
- Test user isolation.
- Test deletion.
- Test microphone on real devices.
- Fix critical defects.
- Verify deployment.

**Afternoon:**
- Record demo.
- Prepare architecture diagram.
- Write README.
- Prepare evaluation report.
- Document limitations and assumptions.
- Verify demo fallback.
- Submit with a time buffer.

**Exit criteria:**
A stable, deployed and independently usable product with a recorded demonstration.

---

# 16. Team and Parallel Work Allocation

Divide work by stable interfaces, not by vague feature ownership.

### Track A — Core and Context
- Backend setup.
- Database.
- User profile.
- Events.
- Constraints.
- Context snapshot.
- OpenAPI contracts.

### Track B — Nutrition
- Food dataset.
- Food aliases.
- Portion mapping.
- Nutrient calculations.
- Data coverage.
- Intake pattern assessment.
- Food ranking.

### Track C — Exercise and Planning
- Exercise library.
- Training history.
- Readiness.
- Workout selection.
- Progression.
- Safety.
- Ripple rules and trace.

### Track D — Sarvam Integration
- STT.
- LLM extraction.
- Pydantic validation.
- TTS.
- Tamil prompt examples.
- Extraction evaluation.

### Track E — Frontend and Integration
- Responsive UI.
- Confirmation cards.
- Today/Living Plan.
- Nutrition and Train views.
- Plan diff.
- Why panel.
- End-to-end integration.

A person may own multiple smaller tasks, but every module must have one accountable owner.

### Collaboration rules

- Freeze core contracts by the end of Day 1 morning.
- Keep shared schemas under one owner.
- Integrate at least twice daily.
- Deploy after successful merges.
- Do not allow agents to independently redefine shared database models.
- Every task must have a definition of done.
- Every track must provide tests and integration instructions.

---

# 17. Testing and Acceptance Criteria

## Nutrition
- Known nutrient calculations match hand-calculated test cases.
- NULL values remain NULL.
- Coverage is correct.
- Unknown foods are excluded from totals.
- Incomplete days do not become zero-intake days.
- Reference values have source and version.
- Budget recommendations never exceed the supplied budget.

## Exercise
- All selected exercises satisfy equipment constraints.
- Workout duration fits available time.
- Pain flags exclude affected risk-tagged exercises.
- Amber readiness avoids aggressive progression.
- Missed workouts do not create compensatory volume.
- Progression limits are enforced.

## Ripple Engine
- Identical snapshots produce identical plans.
- A time change modifies the workout when necessary.
- Gym unavailability produces suitable substitutions.
- Budget changes alter eligible food options.
- Nutrition priorities influence recommendations.
- Every plan change has a trace.
- Hard constraints are validated before returning the plan.

## Sarvam
- Malformed output never changes user state.
- Uncertain food matches require clarification.
- Every state-changing proposal requires confirmation.
- Tamil and code-mixed extraction results are measured.
- API failure leaves manual input functional.

## Platform
- Users cannot access another user's data.
- Data deletion works.
- Sensitive information is not written to application logs.
- Consent is collected before external processing of user data.
- Voice interaction works on a real Android and iOS browser where supported.

---

# 18. Demo Storyline

**Duration: approximately three minutes.**

Use a clearly labelled synthetic persona named Arun.

Profile:
- Age: 20.
- Location: Chennai.
- Goal: Muscle gain.
- Diet: Vegetarian with eggs.
- Environment: Hostel.
- Dinner budget: ₹70.

### Scene 1 — Introduction

"Most fitness apps ask users to adapt their lives around a plan. RIPPLE adapts the plan around their lives."

### Scene 2 — Voice meal logging

Arun says:

"Morning moonu idli sambar, lunch rice dal curd."

Show:
- Transcript.
- Identified food items.
- Portion clarification.
- Confirmation card.
- Nutrient summary.

### Scene 3 — Nutrition honesty

Show:
- Protein intake pattern.
- Calcium intake pattern.
- Nutrient data coverage.
- An incomplete logging warning.
- B12 and vitamin D as not assessable from food logs.

Explain that the results describe recorded food intake, not a medical diagnosis.

### Scene 4 — The Ripple

Arun says:

"நேத்து chest workout பண்ணேன். இன்னைக்கு 30 minutes தான் இருக்கு. Dinner-க்கு 70 rupees தான்."

Show:
- Previous workout.
- Updated workout.
- Previous meal suggestions.
- Updated meal suggestions.
- Before-and-after plan diff.
- R1, R4 and any other applicable rules in the Why panel.
- Tamil explanation.

Use values produced by the actual planner and seeded data. Do not hard-code the outcome as if it were generated dynamically.

### Scene 5 — Stress test

Change gym availability.

Show home exercise substitutions.

Change readiness.

Show a conservative plan.

### Scene 6 — Closing

"One person. One evolving context. One coordinated fitness intelligence system."

Display the architecture and actual extraction evaluation results.

---

# 19. Privacy, Safety and Limitations

RIPPLE handles sensitive personal fitness and nutrition information.

The application must:
- Collect only necessary information.
- Disclose when voice or text is sent to Sarvam.
- Obtain appropriate consent.
- Support deletion.
- Protect user-specific data.
- Avoid unnecessary transcript logging.
- Avoid medical diagnoses.
- Avoid claims of identifying nutritional deficiencies.
- Avoid supplement prescriptions.
- Avoid rehabilitation advice.
- Avoid aggressive weight-loss recommendations.
- Apply conservative exercise restrictions.

Clearly distinguish:
- User-provided facts.
- Inferred information.
- Estimated values.
- Missing information.
- Synthetic demo data.

---

# 20. Scope Control

## P0 — Must build

- User context and profile.
- Sarvam-powered voice/text interaction.
- Confirmation workflow.
- Indian food logging.
- Macro and selected micronutrient calculations.
- Nutrient data coverage.
- Intake pattern assessment.
- Workout generation.
- Exercise history.
- Time and equipment adaptation.
- Unified Ripple planner.
- Plan diff and Why panel.
- Feedback.
- Responsive deployed application.

## P1 — Build if P0 is stable

- More regional food aliases.
- Tamil TTS.
- Weekly analytics.
- More exercise templates.
- Budget optimization.
- Standing constraint proposals.
- Enhanced progress visualizations.

## P2 — Explicitly defer

- Native mobile application.
- Camera-based food recognition.
- Exercise pose estimation.
- Wearable integration.
- Advanced learned recommendation models.
- Social fitness.
- Calendar integrations.
- Streaming speech recognition.
- Microservices.
- Full recipe builder.
- Clinical nutritional assessment.

---

# 21. Success Metrics

The hackathon product should be judged on whether its central idea works, not how many features it contains.

### Functional metrics
- Complete onboarding and demo journey.
- Successful meal logging.
- Correct nutrient calculations.
- Correct data coverage.
- Validated voice extraction.
- Workout time compliance.
- Equipment constraint compliance.
- Plan adaptation after context changes.

### Intelligence metrics
- Percentage of recommendations with traceable reasons.
- Percentage of context changes that correctly trigger relevant planning rules.
- Extraction field-level accuracy.
- Determinism across repeated planner executions.
- Number of invalid recommendations caught by hard constraints.

### User experience metrics
- Time to log a meal.
- Time to replan.
- Number of clarification steps.
- Successful completion without developer assistance.

Report actual measurements. Do not invent success percentages.

---

# 22. Final Product Definition

RIPPLE is an adaptive personal fitness intelligence system that coordinates nutrition and exercise through an evolving user context.

Its central innovation is not that it can track meals, generate workouts or talk to users.

It is that it can understand how changes in a person's everyday circumstances affect their fitness decisions, coordinate those decisions across multiple domains, and explain the resulting adaptations.

**The product promise:**

"Your fitness plan should understand your life, not the other way around."

**The engineering principle:**

Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.

**The five-day objective:**

Build one complete, reliable, demonstrable experience that proves this concept end to end.

Not twenty disconnected features. Not an elaborate architecture without a working product.

One real Ripple.