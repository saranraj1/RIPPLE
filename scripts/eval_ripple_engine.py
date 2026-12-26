#!/usr/bin/env python3
"""Reproducible deterministic safety, rule-precedence, and data-integrity eval for RIPPLE.

Runs against an isolated temporary SQLite database seeded with the real 80-food and
46-exercise catalogs. Zero mocks, zero network calls, zero fabricated numbers.

Usage:
    cd backend
    .venv\\Scripts\\python.exe ..\\scripts\\eval_ripple_engine.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session, sessionmaker

from app.context.events import IST, append_event, to_local_date
from app.context.snapshot import build_snapshot
from app.db.models import DayStatus, Food, User, UserFoodPriceOverride, Profile
from app.db.seed import seed_exercises, seed_foods
from app.db.session import _make_engine, init_db
from app.exercise.safety import active_risk_exclusions, unmapped_pain_regions
from app.interpret.onboarding import OnboardingProposal
from app.nutrition.calculator import calculate_day_nutrition
from app.nutrition.gap_rescue import build_gap_rescue
from app.nutrition.recommendations import (
    normalize_diet_type,
    suggest_budget_meals,
    suggest_day_meals,
)
from app.planner.ripple import plan_day


def _make_user(
    db: Session,
    user_id: str,
    *,
    diet_type: str = "eggetarian",
    allergens: list[str] | None = None,
    standing: dict[str, Any] | None = None,
) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    db.add(User(id=user_id, label=user_id, is_synthetic=True, created_at=now_iso))
    db.flush()
    db.add(
        Profile(
            user_id=user_id,
            goal="muscle_gain",
            diet_type=diet_type,
            allergens_json=json.dumps(allergens or []),
            experience_level="beginner",
            standing_constraints_json=json.dumps(standing or {}),
        )
    )
    db.flush()


def _log_low_intake_days(db: Session, user_id: str, count: int) -> None:
    today = to_local_date(datetime.now(IST))
    for offset in range(1, count + 1):
        d = today - timedelta(days=offset)
        ev_time = datetime(d.year, d.month, d.day, 13, 0, tzinfo=IST).astimezone(timezone.utc).isoformat()
        append_event(
            db,
            user_id=user_id,
            event_type="meal_logged",
            payload={"items": [{"food_id": "cooked_rice", "qty": 1, "unit": "cup", "slot": "lunch"}]},
            provenance="synthetic_demo",
            occurred_at=ev_time,
        )
        db.add(DayStatus(user_id=user_id, date=d.isoformat(), is_complete=True, marked_by="eval"))
    db.flush()


def _run_suite() -> dict[str, Any]:
    t0 = time.perf_counter()
    results: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="ripple_eval_") as tmp:
        db_path = (Path(tmp) / "eval.db").as_posix()
        engine = _make_engine(f"sqlite:///{db_path}")
        init_db(engine)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

        with SessionLocal() as db:
            n_foods = seed_foods(db)
            n_ex = seed_exercises(db)
            db.commit()

            def check(case_id: str, category: str, fn: Callable[[], tuple[bool, str]]) -> None:
                c0 = time.perf_counter()
                try:
                    ok, detail = fn()
                except Exception as exc:
                    ok, detail = False, f"{type(exc).__name__}: {exc}"
                results.append(
                    {
                        "id": case_id,
                        "category": category,
                        "passed": bool(ok),
                        "latency_ms": round((time.perf_counter() - c0) * 1000.0, 2),
                        "detail": detail,
                    }
                )

            # 1-12: Safety & word-boundary pain traps (R8)
            pain_cases = [
                ("pain_knee", "knee pain", {"knee_load"}, set()),
                ("pain_knee_discomfort", "knee discomfort", {"knee_load"}, set()),
                ("pain_shoulder", "shoulder pain", {"shoulder_overhead", "shoulder_press", "shoulder_bench"}, set()),
                ("pain_shoulder_discomfort", "shoulder discomfort", {"shoulder_overhead", "shoulder_press", "shoulder_bench"}, set()),
                ("pain_wrist", "wrist pain", {"wrist_load"}, set()),
                ("pain_ankle", "ankle pain", {"knee_load"}, set()),
                ("pain_elbow", "elbow discomfort", {"shoulder_press", "wrist_load"}, set()),
                ("pain_disc_exact", "slipped disc", {"lower_back_load", "lower_back_shear"}, set()),
                ("pain_back", "lower back pain", {"lower_back_load", "lower_back_shear"}, set()),
                ("pain_neck", "neck strain", {"shoulder_overhead"}, set()),
                ("pain_hip", "hip discomfort", {"knee_load", "lower_back_load", "lower_back_shear"}, set()),
                ("pain_unmapped_arm", "arm discomfort", set(), {"arm discomfort"}),
            ]
            for cid, text, exp_tags, exp_unmapped in pain_cases:
                def _fn(t=text, et=exp_tags, eu=exp_unmapped) -> tuple[bool, str]:
                    got_tags, _ = active_risk_exclusions([{"region": t}])
                    got_unmapped = set(unmapped_pain_regions([{"region": t}]))
                    ok = (got_tags == et) and (got_unmapped == eu)
                    return ok, f"tags={sorted(got_tags)} unmapped={sorted(got_unmapped)}"
                check(cid, "safety_r8", _fn)

            # 13-17: Additional unmapped / false-positive guards
            for cid, text in [
                ("unmapped_jaw", "jaw discomfort"),
                ("unmapped_ear", "ear pain"),
                ("unmapped_rib", "rib discomfort"),
                ("unmapped_forearm_cramp", "forearm spasm"),
                ("unmapped_shin", "shin discomfort"),
            ]:
                def _fn_u(t=text) -> tuple[bool, str]:
                    tags, _ = active_risk_exclusions([{"region": t}])
                    unm = unmapped_pain_regions([{"region": t}])
                    ok = (not tags) and (t in unm)
                    return ok, f"tags={sorted(tags)} unmapped={unm}"
                check(cid, "safety_r8", _fn_u)

            # 18-23: Diet normalization ("veg" -> "vegetarian") & unknown diets
            for cid, raw, exp in [
                ("diet_veg", "veg", "vegetarian"),
                ("diet_veg_ws", " Veg ", "vegetarian"),
                ("diet_vegetarian", "vegetarian", "vegetarian"),
                ("diet_vegan", "vegan", "vegan"),
                ("diet_egg", "eggetarian", "eggetarian"),
                ("diet_nonveg", "non_veg", "non_veg"),
            ]:
                def _fn_d(r=raw, e=exp) -> tuple[bool, str]:
                    got = normalize_diet_type(r)
                    return got == e, f"{r!r} -> {got!r}"
                check(cid, "diet_norm", _fn_d)

            # 24-27: Vegetarian onboarding + recommendations + allergen exclusion
            def _veg_onboarding() -> tuple[bool, str]:
                p = OnboardingProposal(diet_type="veg", age=18)
                return p.diet_type == "vegetarian", f"diet_type={p.diet_type}"
            check("onboard_veg_norm", "diet_norm", _veg_onboarding)

            def _veg_age_floor() -> tuple[bool, str]:
                try:
                    OnboardingProposal(age=13)
                    return False, "accepted age=13"
                except Exception:
                    return True, "rejected age=13"
            check("onboard_age_ge_14", "validation", _veg_age_floor)

            def _veg_meal_recs() -> tuple[bool, str]:
                res = suggest_budget_meals(db, budget_inr=70.0, diet_type="veg", allergens=[])
                ok = not res.get("unknown_diet_type") and len(res.get("items") or []) > 0
                return ok, f"items={len(res.get('items') or [])} unknown={res.get('unknown_diet_type')}"
            check("veg_budget_meals_nonempty", "diet_norm", _veg_meal_recs)

            def _veg_day_meals() -> tuple[bool, str]:
                res = suggest_day_meals(db, dinner_budget_inr=70.0, diet_type="veg", allergens=["nuts"])
                ok = all(k in res for k in ("breakfast", "lunch", "dinner"))
                return ok, f"keys={sorted(res.keys())}"
            check("veg_full_day_meals", "diet_norm", _veg_day_meals)

            # 28-30: Unknown diet fails closed (never leaks non-veg foods)
            for cid, bad in [
                ("unknown_diet_keto", "keto"),
                ("unknown_diet_blank", ""),
                ("unknown_diet_invalid", "carnivore"),
            ]:
                def _fn_unk(b=bad) -> tuple[bool, str]:
                    res = suggest_budget_meals(db, budget_inr=100.0, diet_type=b, allergens=[])
                    ok = bool(res.get("unknown_diet_type")) and len(res.get("items") or []) == 0
                    return ok, f"unknown={res.get('unknown_diet_type')} items={len(res.get('items') or [])}"
                check(cid, "diet_norm", _fn_unk)

            # 31-36: R1-R11 ripple planner & R8 > R11 override
            _make_user(db, "u_r8_r11", standing={"preferred_exercises": ["bb_bench"], "time_min": 60, "dinner_budget_inr": 120, "gym_ok": True})
            append_event(db, user_id="u_r8_r11", event_type="safety_flag_raised", payload={"region": "shoulder pain"}, provenance="user_explicit")
            db.flush()

            def _r8_overrides_r11() -> tuple[bool, str]:
                snap = build_snapshot(db, "u_r8_r11")
                bundle = plan_day(db, snap)
                plan, trace = bundle["plan"], bundle["trace"]
                is_red = plan["readiness"]["level"] == "red"
                rules = [r["rule_id"] for r in trace]
                ex_ids = [e["id"] for e in plan["workout"]["items"]]
                ok = is_red and "R8" in rules and "bb_bench" not in ex_ids
                return ok, f"readiness={plan['readiness']['level']} rules={rules} ex={ex_ids}"
            check("r8_overrides_r11_pain", "rule_precedence", _r8_overrides_r11)

            def _unmapped_pain_forces_red() -> tuple[bool, str]:
                _make_user(db, "u_unmap")
                append_event(db, user_id="u_unmap", event_type="safety_flag_raised", payload={"region": "arm discomfort"}, provenance="user_explicit")
                snap = build_snapshot(db, "u_unmap")
                bundle = plan_day(db, snap)
                plan, trace = bundle["plan"], bundle["trace"]
                rules = [r["rule_id"] for r in trace]
                return plan["readiness"]["level"] == "red" and "R8" in rules, f"readiness={plan['readiness']['level']} rules={rules}"
            check("r8_unmapped_pain_forces_red", "rule_precedence", _unmapped_pain_forces_red)

            def _r1_r2_r4_ripple() -> tuple[bool, str]:
                _make_user(db, "u_ripple")
                append_event(db, user_id="u_ripple", event_type="readiness_reported", payload={"sleep_hours": 5, "soreness": [{"region": "legs", "level": 3}]}, provenance="user_explicit")
                append_event(db, user_id="u_ripple", event_type="constraint_set", payload={"type": "time_min", "value": 30, "scope": "today"}, provenance="user_explicit")
                append_event(db, user_id="u_ripple", event_type="constraint_set", payload={"type": "budget_inr", "value": 60, "scope": "today"}, provenance="user_explicit")
                snap = build_snapshot(db, "u_ripple")
                bundle = plan_day(db, snap)
                plan, trace = bundle["plan"], bundle["trace"]
                rules = {r["rule_id"] for r in trace}
                ok = {"R1", "R2", "R4"}.issubset(rules) and plan["workout"]["estimated_min"] <= 35
                return ok, f"rules={sorted(rules)} est_min={plan['workout']['estimated_min']}"
            check("r1_r2_r4_dual_domain_ripple", "rule_precedence", _r1_r2_r4_ripple)

            def _r3_home_swap() -> tuple[bool, str]:
                _make_user(db, "u_r3")
                append_event(db, user_id="u_r3", event_type="constraint_set", payload={"type": "gym_ok", "value": False, "scope": "today"}, provenance="user_explicit")
                snap = build_snapshot(db, "u_r3")
                bundle = plan_day(db, snap)
                plan, trace = bundle["plan"], bundle["trace"]
                rules = {r["rule_id"] for r in trace}
                return "R3" in rules and plan["constraints"]["gym_ok"] is False, f"rules={sorted(rules)}"
            check("r3_no_gym_swap", "rule_precedence", _r3_home_swap)

            def _r9_missed_no_makeup() -> tuple[bool, str]:
                _make_user(db, "u_r9")
                snap = build_snapshot(db, "u_r9")
                bundle = plan_day(db, snap, missed_workout=True)
                rules = {r["rule_id"] for r in bundle["trace"]}
                return "R9" in rules, f"rules={sorted(rules)}"
            check("r9_no_compensatory_volume", "rule_precedence", _r9_missed_no_makeup)

            def _r8_precedes_r10_in_trace() -> tuple[bool, str]:
                _make_user(db, "u_order")
                append_event(db, user_id="u_order", event_type="safety_flag_raised", payload={"region": "knee pain"}, provenance="user_explicit")
                snap = build_snapshot(db, "u_order")
                bundle = plan_day(db, snap)
                rules = [r["rule_id"] for r in bundle["trace"]]
                ok = "R8" in rules and "R10" in rules and rules.index("R8") < rules.index("R10")
                return ok, f"order={rules}"
            check("r8_precedes_r10", "rule_precedence", _r8_precedes_r10_in_trace)

            # 37-40: R10 honesty gate & NULL != 0
            def _r10_gated_under_4_days() -> tuple[bool, str]:
                _make_user(db, "u_r10_low")
                _log_low_intake_days(db, "u_r10_low", 2)
                gr = build_gap_rescue(db, "u_r10_low")
                return gr["gated"] is True and gr["gaps"] == [], f"gated={gr['gated']} gaps={len(gr['gaps'])}"
            check("r10_blocks_under_4_days", "epistemic_honesty", _r10_gated_under_4_days)

            def _r10_unlocks_at_4_plus_days() -> tuple[bool, str]:
                _make_user(db, "u_r10_ok", diet_type="veg")
                _log_low_intake_days(db, "u_r10_ok", 5)
                gr = build_gap_rescue(db, "u_r10_ok")
                return gr["gated"] is False, f"gated={gr['gated']} gaps={len(gr['gaps'])}"
            check("r10_unlocks_5_days_veg", "epistemic_honesty", _r10_unlocks_at_4_plus_days)

            def _b12_vitd_non_assessable() -> tuple[bool, str]:
                gr = build_gap_rescue(db, "u_r10_low")
                codes = {x["code"] for x in gr["non_assessable"]}
                return codes == {"vit_b12_mcg", "vit_d_mcg"}, f"codes={sorted(codes)}"
            check("b12_vitd_marked_non_assessable", "epistemic_honesty", _b12_vitd_non_assessable)

            def _null_not_zero_empty_day() -> tuple[bool, str]:
                _make_user(db, "u_null")
                today = to_local_date(datetime.now(IST)).isoformat()
                calc = calculate_day_nutrition(db, "u_null", today)
                prot = calc["nutrients"]["protein_g"]["lower_bound"]
                return prot is None, f"protein_lower_bound={prot!r}"
            check("null_not_zero_empty_day", "epistemic_honesty", _null_not_zero_empty_day)

            # 41-42: Per-user price override wiring
            def _price_override_calculator() -> tuple[bool, str]:
                _make_user(db, "u_price")
                d_iso = to_local_date(datetime.now(IST)).isoformat()
                ev_time = datetime.now(timezone.utc).isoformat()
                append_event(db, user_id="u_price", event_type="meal_logged", payload={"items": [{"food_id": "idli", "qty": 2, "unit": "piece", "slot": "breakfast"}]}, provenance="user_explicit", occurred_at=ev_time)
                before = calculate_day_nutrition(db, "u_price", d_iso)["approx_cost_inr"]
                db.add(UserFoodPriceOverride(user_id="u_price", food_id="idli", approx_price_inr=25.0))
                db.flush()
                after = calculate_day_nutrition(db, "u_price", d_iso)["approx_cost_inr"]
                return abs(after - 50.0) < 0.01 and after != before, f"before={before} after={after}"
            check("price_override_in_calculator", "pricing", _price_override_calculator)

            def _price_override_recommendations() -> tuple[bool, str]:
                base_rec = suggest_budget_meals(db, budget_inr=70.0, diet_type="eggetarian", allergens=[], user_id="u_price")
                items = base_rec.get("items") or []
                idli_prices = [x["approx_price_inr"] for x in items if x["food_id"] == "idli"]
                if not idli_prices:
                    return True, "idli excluded by higher override price"
                return all(abs(p - 25.0) < 0.01 for p in idli_prices), f"idli_prices={idli_prices}"
            check("price_override_in_recommendations", "pricing", _price_override_recommendations)

            # 43-46: Scope priority & provenance (equipment cannot be downgraded by inferred)
            def _equipment_provenance_precedence() -> tuple[bool, str]:
                _make_user(db, "u_eq")
                append_event(db, user_id="u_eq", event_type="constraint_set", payload={"type": "equipment", "value": "dumbbells", "scope": "standing"}, provenance="user_explicit")
                append_event(db, user_id="u_eq", event_type="constraint_set", payload={"type": "equipment", "value": "band", "scope": "inferred"}, provenance="inferred_pattern")
                snap = build_snapshot(db, "u_eq")
                prov = snap.provenance.get("equipment")
                return prov == "user_explicit", f"equipment_provenance={prov!r}"
            check("equipment_scope_priority", "determinism", _equipment_provenance_precedence)

            def _snapshot_hash_determinism() -> tuple[bool, str]:
                h1 = build_snapshot(db, "u_ripple").snapshot_hash
                h2 = build_snapshot(db, "u_ripple").snapshot_hash
                return h1 == h2 and len(h1) == 64, f"hash={h1[:16]}..."
            check("snapshot_hash_deterministic", "determinism", _snapshot_hash_determinism)

            def _plan_determinism() -> tuple[bool, str]:
                s = build_snapshot(db, "u_ripple")
                b1 = plan_day(db, s)
                b2 = plan_day(db, s)
                p1, p2 = b1["plan"], b2["plan"]
                ok = (
                    [e["id"] for e in p1["workout"]["items"]] == [e["id"] for e in p2["workout"]["items"]]
                    and p1["dinner"]["approx_price_inr"] == p2["dinner"]["approx_price_inr"]
                    and b1["trace"] == b2["trace"]
                )
                return ok, "repeated plan_day identical"
            check("plan_day_deterministic", "determinism", _plan_determinism)

            def _seed_counts() -> tuple[bool, str]:
                total_foods = db.query(Food).count()
                return total_foods == 80 and n_ex == 46, f"foods={total_foods} exercises={n_ex}"
            check("seed_catalog_counts", "determinism", _seed_counts)

            # 47-50: Negative / NaN / extreme-input resilience
            def _negative_budget_safe() -> tuple[bool, str]:
                res = suggest_budget_meals(db, budget_inr=-50.0, diet_type="eggetarian", allergens=[])
                return res["budget_shortfall"] is True and len(res.get("items") or []) == 0, f"shortfall={res['budget_shortfall']}"
            check("negative_budget_fails_safe", "resilience", _negative_budget_safe)

            def _nan_budget_safe() -> tuple[bool, str]:
                res = suggest_budget_meals(db, budget_inr=float("nan"), diet_type="eggetarian", allergens=[])
                return res["budget_shortfall"] is True and len(res.get("items") or []) == 0, f"shortfall={res['budget_shortfall']}"
            check("nan_budget_fails_safe", "resilience", _nan_budget_safe)

            def _malformed_readiness_safe() -> tuple[bool, str]:
                _make_user(db, "u_bad_r")
                append_event(db, user_id="u_bad_r", event_type="readiness_reported", payload={"sleep_hours": "oops", "fatigue": float("inf"), "soreness": ["bad"]}, provenance="user_explicit")
                snap = build_snapshot(db, "u_bad_r")
                plan = plan_day(db, snap)["plan"]
                return plan["readiness"]["level"] in {"amber", "red", "green"}, f"level={plan['readiness']['level']}"
            check("malformed_readiness_safe", "resilience", _malformed_readiness_safe)

            def _allergen_hard_exclusion() -> tuple[bool, str]:
                res = suggest_budget_meals(db, budget_inr=180.0, diet_type="eggetarian", allergens=["nuts", "dairy"])
                items = res.get("items") or []
                for item in items:
                    food = db.get(Food, item["food_id"])
                    if food:
                        tags = {str(t).lower() for t in (json.loads(food.diet_tags_json or "[]") or [])}
                        if food.category == "dairy" or "nuts" in tags or "contains_nuts" in tags:
                            return False, f"leaked allergen in {food.id}: cat={food.category} tags={sorted(tags)}"
                return True, f"checked {len(items)} items"
            check("allergen_hard_exclusion", "resilience", _allergen_hard_exclusion)

        engine.dispose()

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    by_cat: dict[str, dict[str, int]] = {}
    for r in results:
        c = by_cat.setdefault(r["category"], {"passed": 0, "total": 0})
        c["total"] += 1
        if r["passed"]:
            c["passed"] += 1

    return {
        "suite": "ripple_deterministic_engine_eval",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": total - passed,
        "pass_rate_pct": round((passed / total) * 100.0, 1) if total else 0.0,
        "duration_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "by_category": by_cat,
        "cases": results,
    }


def main() -> int:
    report = _run_suite()
    out_dir = REPO_ROOT / "scripts" / "smoke_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "eval_ripple_engine_results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        f"RIPPLE Engine Eval: {report['passed_cases']}/{report['total_cases']} "
        f"({report['pass_rate_pct']}%) in {report['duration_ms']} ms"
    )
    for cat, stats in report["by_category"].items():
        print(f"  - {cat}: {stats['passed']}/{stats['total']}")
    for c in report["cases"]:
        if not c["passed"]:
            print(f"  FAIL {c['id']}: {c['detail']}")
    print(f"Saved: {out_path}")
    return 0 if report["failed_cases"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
