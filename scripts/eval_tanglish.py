"""Live 15-utterance Tamil/English/Tanglish extraction & resolver benchmark for RIPPLE (Day 4).

NOTE: Utterances 1-10 overlap with the smoke-test benchmark used during prompt tuning
(`scripts/sarvam_smoke_test.py`). Treat these results as a regression check, NOT an
unbiased held-out generalization score. Add a separate held-out split before reporting
accuracy metrics externally.
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_ROOT))

from app.db.seed import seed_foods  # noqa: E402
from app.db.session import _make_engine, init_db  # noqa: E402
from app.interpret.extraction import extract_proposal  # noqa: E402
from app.interpret.food_resolver import resolve_meal_items  # noqa: E402

EVAL_UTTERANCES: list[dict] = [
    {"text": "Morning moonu idli sambar, lunch rice dal curd.", "expect_intent": "log_meal"},
    {"text": "நேத்து chest workout பண்ணேன். இன்னைக்கு 30 minutes தான் இருக்கு.", "expect_time": 30},
    {"text": "Dinner-க்கு 70 rupees தான் இருக்கு.", "expect_budget": 70},
    {"text": "Gym close ஆயிடுச்சு, home-la dumbbells மட்டும் இருக்கு.", "expect_gym_ok": False},
    {"text": "Slept only 5 hours, legs romba sore.", "expect_sleep": 5.0},
    {"text": "My right shoulder hurts when I press overhead.", "expect_pain": True},
    {"text": "Two chapati and paneer butter masala for lunch, one glass milk.", "expect_intent": "log_meal"},
    {"text": "இன்னைக்கு workout skip பண்ணிட்டேன்.", "expect_intent": "report_readiness"},
    {"text": "Had some biryani.", "expect_clarify": True},
    {"text": "Make it 20 minutes and no gym today, budget 50 rupees.", "expect_time": 20},
    {"text": "Night rendu boiled egg and curd saapten.", "expect_intent": "log_meal"},
    {"text": "Today only 25 mins, knee pain irukku.", "expect_pain": True},
    {"text": "Breakfast pongal and vadai, evening oru banana.", "expect_intent": "log_meal"},
    {"text": "Budget romba tight, dinner 60 rupees max.", "expect_budget": 60},
    {"text": "Slept 4 hours only, full tired today.", "expect_sleep": 4.0},
]


async def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ripple_eval_") as tmp_dir:
        db_path = Path(tmp_dir) / "eval.db"
        engine = _make_engine(f"sqlite:///{db_path.as_posix()}")
        init_db(engine)
        EvalSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
        try:
            with EvalSession() as db:
                seed_foods(db)
                pass_count = 0
                field_hits = 0
                field_total = 0
                resolved_food_total = 0
                resolved_food_ok = 0
                latencies: list[float] = []
                details = []

                for idx, case in enumerate(EVAL_UTTERANCES, start=1):
                    t0 = time.perf_counter()
                    res = await extract_proposal(case["text"])
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    latencies.append(ms)

                    ok = bool(res["ok"])
                    if ok:
                        pass_count += 1
                        p = res["proposal"]
                        if "expect_intent" in case:
                            field_total += 1
                            if case["expect_intent"] in p.intents:
                                field_hits += 1
                        if "expect_time" in case:
                            field_total += 1
                            if any(c.type == "time_min" and c.value == case["expect_time"] for c in p.constraints):
                                field_hits += 1
                        if "expect_budget" in case:
                            field_total += 1
                            if any(c.type == "budget_inr" and c.value == case["expect_budget"] for c in p.constraints):
                                field_hits += 1
                        if "expect_gym_ok" in case:
                            field_total += 1
                            if any(c.type == "gym_ok" and c.value is case["expect_gym_ok"] for c in p.constraints):
                                field_hits += 1
                        if "expect_sleep" in case:
                            field_total += 1
                            if p.readiness.sleep_hours == case["expect_sleep"]:
                                field_hits += 1
                        if case.get("expect_pain"):
                            field_total += 1
                            if len(p.readiness.pain) > 0:
                                field_hits += 1
                        if case.get("expect_clarify"):
                            field_total += 1
                            if len(p.needs_clarification) > 0:
                                field_hits += 1
                        if p.meal_items:
                            rm = await resolve_meal_items(db, [m.model_dump() for m in p.meal_items])
                            resolved_food_total += len(rm)
                            resolved_food_ok += sum(1 for item in rm if item["status"] == "resolved")
                    print(f"#{idx:02d} ok={ok} ({ms} ms) | {case['text']}")
                    details.append({"id": idx, "text": case["text"], "ok": ok, "latency_ms": ms})
        finally:
            engine.dispose()

    lat_s = sorted(latencies)
    p50 = lat_s[len(lat_s) // 2] if lat_s else 0
    p95 = lat_s[min(len(lat_s) - 1, int(len(lat_s) * 0.95))] if lat_s else 0
    summary = {
        "total": len(EVAL_UTTERANCES),
        "pydantic_pass": pass_count,
        "pydantic_pass_pct": round(pass_count / len(EVAL_UTTERANCES) * 100, 1),
        "field_hits": field_hits,
        "field_total": field_total,
        "field_acc_pct": round(field_hits / max(field_total, 1) * 100, 1),
        "food_resolved": resolved_food_ok,
        "food_total": resolved_food_total,
        "food_res_pct": round(resolved_food_ok / max(resolved_food_total, 1) * 100, 1),
        "p50_ms": p50,
        "p95_ms": p95,
        "details": details,
    }
    out = Path(__file__).resolve().parent / "smoke_out" / "eval_tanglish_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nSUMMARY:", json.dumps({k: v for k, v in summary.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
