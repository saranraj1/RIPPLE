> **Historical Reference (Superseded 2026-12-25):** Original Exercise Intelligence v2 addendum preserved for context (balanced MVP scope locked; BFR/myo-reps/cluster sets/biomechanics tables deferred). Authoritative specs live in [PRD.md](PRD.md), [SPECS.md](SPECS.md), and [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md).

# RIPPLE — New Feature Addition

## Adaptive Exercise Intelligence v2

**Integration:** Add this to the existing Exercise Intelligence section of the RIPPLE Full Product & Engineering Plan.

### 1. Feature objective

RIPPLE will select exercises and training methods based on scientific evidence, training effectiveness, time efficiency, recovery demands and individual circumstances.

The objective is:

**The most productive training plan a person's available time and recovery can support.**

RIPPLE must not simply recommend traditional exercises or popular workout routines. It should understand compound movements, exercise variations, resistance profiles, muscle-length considerations, training methods and individual progression.

### 2. Core selection philosophy

Use a compound-first approach, without treating compound exercises as universally superior.

The selection engine should optimize:

- Useful training stimulus.
- Muscle-group coverage.
- Time required.
- Local and systemic fatigue.
- Progression potential.
- Equipment availability.
- Movement skill and experience.
- Recovery capacity.
- Safety suitability.
- Evidence quality.

Single-joint exercises remain important when a muscle needs additional direct stimulus or compound movements do not sufficiently cover it.

### 3. Exercise intelligence dimensions

Every exercise should have structured metadata.

**Muscle coverage**

- Primary muscles.
- Secondary muscles.
- Stabilizing muscles.
- Direct and indirect contribution.
- Movement pattern.
- Unilateral or bilateral classification.

**Biomechanics**

- Range-of-motion profile.
- Resistance profile.
- Muscle-length emphasis.
- Stability demands.
- Joint and movement considerations.

**Practical suitability**

- Equipment requirements.
- Skill level.
- Setup time.
- Execution time.
- Recovery demands.
- Substitution group.
- Risk tags.

**Progression**

- Load progression.
- Repetition progression.
- Range-of-motion progression.
- Performance history.
- Appropriate progression criteria.

### 4. Training methods library

RIPPLE should understand and selectively use:

| Method                 | Intended application                      |
| ---------------------- | ----------------------------------------- |
| Antagonist supersets   | Reduce session duration                   |
| Upper/lower supersets  | Improve session density                   |
| Drop sets              | Time-efficient accessory training         |
| Rest-pause             | Advanced, time-efficient set structure    |
| Cluster sets           | Maintain repetition quality               |
| Myo-reps               | Advanced accessory training               |
| Eccentric emphasis     | Specific training objectives              |
| Lengthened partials    | Targeted use where evidence supports it   |
| Blood-flow restriction | Specialized, appropriately supervised use |

These are optional tools, not automatic upgrades over traditional training.

Method selection must account for experience, fatigue, equipment, safety and the user's training objective.

### 5. Stimulus–Time–Fatigue Selection Model

Introduce a deterministic exercise-ranking heuristic.

\[
S(e)=\frac{G(e)\cdot M(e)\cdot P(e)\cdot C(e)}
{T(e)+\lambda F(e)}
\]

Where:

- G = goal relevance.
- M = useful muscle stimulus and coverage.
- P = progression potential.
- C = context compatibility.
- T = time cost.
- F = fatigue cost.
- λ = recovery-dependent fatigue penalty.

This is an engineering heuristic, not a scientifically validated physiological equation. Its weights must be treated as tunable assumptions and evaluated against test scenarios.

The engine must rank complete workout combinations rather than selecting exercises independently.

### 6. Direct versus indirect training volume

Do not count every muscle involved in a compound movement as receiving a full direct set.

Classify muscle contributions as:

- Primary/direct stimulus.
- Meaningful secondary contribution.
- Stabilization.
- Negligible contribution.

This prevents the system from overstating weekly training volume and helps identify muscles that require additional direct work.

### 7. Evidence-backed exercise library

Expand the exercise library to approximately 60–80 curated movements for the initial version.

Prioritize:

- Compound movements.
- High-value movement-pattern coverage.
- Equipment-flexible alternatives.
- Unilateral variations.
- Muscle-length and resistance-profile variations.
- Appropriate isolation exercises.
- Beginner-friendly and advanced options.

Do not fill the database with hundreds of exercises before proving that selection and ranking work correctly.

### 8. Evidence provenance

Add an `exercise_evidence` table.

Suggested fields:

- `exercise_id`
- `claim`
- `outcome`
- `population`
- `evidence_type`
- `confidence_level`
- `source_title`
- `doi_or_url`
- `limitations`
- `reviewed_at`

Evidence should distinguish between:

- Direct comparative research.
- Systematic reviews and meta-analyses.
- Position stands and consensus statements.
- Mechanistic or biomechanical explanations.
- Preliminary or emerging evidence.

Never present a biomechanical hypothesis as proof of superior muscle growth.

### 9. Additional database tables

**`training_methods`**

- `method_id`
- `name`
- `description`
- `goal_suitability`
- `experience_requirements`
- `fatigue_profile`
- `equipment_requirements`
- `safety_constraints`

**`exercise_method_compatibility`**

- `exercise_id`
- `method_id`
- `compatibility`
- `reason`
- `evidence_reference`

Extend the existing `exercises` table with the exercise metadata described above. Do not create a parallel exercise library.

### 10. Workout construction

The workout planner should:

1. Read the user's goal and training experience.
2. Read previous training sessions and muscle-group history.
3. Identify available time and equipment.
4. Evaluate recovery and safety constraints.
5. Calculate remaining useful training volume.
6. Select appropriate compound movements.
7. Identify muscle groups needing direct work.
8. Evaluate time-efficient training methods.
9. Construct a session with appropriate rest and transition time.
10. Validate the complete workout.
11. Generate an explanation of exercise and method selection.

The weekly plan must be considered when constructing an individual session. The planner must not attempt to train every muscle in every workout.

### 11. Adaptation and feedback loop

Collect:

- Sets and repetitions.
- Load.
- Repetitions in reserve (RIR).
- Session duration.
- Exercise completion.
- Performance changes.
- Recovery feedback.
- Pain or discomfort flags.
- User feedback.

Use deterministic rules initially to adapt exercise selection, volume, progression and training methods.

Do not introduce a machine-learning recommender before sufficient reliable individual training data exists.

### 12. Safety and scientific constraints

- Progressive overload and consistency take priority over novelty.
- Do not prescribe failure training as a universal requirement.
- Do not automatically prioritize advanced techniques.
- Avoid demanding compound supersets when they compromise the primary strength objective.
- Do not use soreness as proof of training effectiveness.
- Preserve technique and appropriate range of motion.
- Pain flags override normal exercise rankings.
- Do not prescribe rehabilitation or diagnose injuries.
- Adjust progression conservatively for beginners.
- Do not equate exercise popularity with evidence quality.

### 13. Integration with the Ripple Planning Engine

Extend the existing planner with exercise-intelligence outputs.

The planner should now consider:

- Muscle coverage.
- Direct versus indirect volume.
- Exercise-method compatibility.
- Time efficiency.
- Fatigue and recovery.
- Evidence confidence.
- Progression history.

The existing safety, time, equipment, recovery and missed-session rules remain authoritative.

Every recommendation should retain its rule trace, selected exercise metadata, relevant evidence references and reason for selection.

### 14. Implementation priority

**P0**

- Structured exercise metadata.
- Curated exercise library.
- Direct versus indirect muscle contributions.
- Compound-first selection.
- Time and fatigue-aware ranking.
- Basic supersets.
- Exercise substitution.
- Evidence references.
- Deterministic selection tests.

**P1**

- Drop sets and rest-pause.
- Cluster sets and myo-reps.
- Muscle-length and resistance-profile metadata.
- Advanced progression strategies.
- More detailed evidence grading.

**P2**

- Individualized response modeling.
- Advanced exercise personalization.
- Data-driven optimization after sufficient training history.

### 15. Evaluation scenarios

Test whether RIPPLE can:

1. Construct a productive 30-minute workout.
2. Select exercises for a user with only dumbbells.
3. Cover major muscle groups without excessive redundant work.
4. Identify a muscle group receiving insufficient direct stimulus.
5. Select an appropriate superset.
6. Avoid an inappropriate advanced method for a beginner.
7. Adapt training after poor recovery.
8. Replace an unavailable exercise while preserving its training objective.
9. Avoid overcounting indirect muscle contributions.
10. Explain why one exercise was selected over another.

Never fabricate performance or research results.

### 16. Research foundation

Use these as initial evidence-library references and verify the exact publications and conclusions before encoding recommendations:

- ACSM 2026 Resistance Training Position Stand.
- Resistance-training dose-response meta-regression research.
- Superset versus traditional resistance-training meta-analyses.
- Drop-set hypertrophy research.
- Proximity-to-failure and hypertrophy research.
- Muscle-length and regional hypertrophy research.

Each research claim must be connected to its actual population, outcome and limitations.

---

## Updated product principle

RIPPLE does not simply recommend exercises.

It selects a training strategy, explains the evidence behind it, measures the user's response and adapts the next session.

**Exercise Intelligence principle: Optimize useful stimulus, time and recovery—not exercise novelty or the number of muscles listed in an exercise description.**
