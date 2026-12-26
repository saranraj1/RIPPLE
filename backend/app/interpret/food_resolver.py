from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import httpx
from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db.models import Food, FoodAlias
from app.sarvam.transliterate import has_tamil_script, transliterate_to_latin

AUTO_MATCH_SCORE = 90.0
AUTO_MATCH_MARGIN = 8.0
AMBIGUOUS_FLOOR = 75.0
SHORT_QUERY_MAX_LEN = 4


@dataclass
class ResolvedCandidate:
    food_id: str
    name: str
    score: float
    serving_unit: str
    grams_per_unit: float
    approx_price_inr: float


@dataclass
class ResolvedMealItem:
    name_as_said: str
    qty: float | None
    unit: str | None
    slot: str | None
    status: str  # "resolved" | "ambiguous" | "unresolved"
    food_id: str | None = None
    food_name: str | None = None
    confidence: float = 0.0
    candidates: list[dict[str, Any]] = field(default_factory=list)
    needs_clarification: bool = False
    clarification_note: str | None = None


def normalize_food_text(text: str) -> str:
    s = unicodedata.normalize("NFC", text).strip().lower()
    s = re.sub(r"[^\w\s\u0B80-\u0BFF]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _load_alias_index(db: Session) -> tuple[dict[str, Food], dict[str, list[Food]], list[str]]:
    foods = {f.id: f for f in db.scalars(select(Food).order_by(Food.id.asc())).all()}
    exact_map: dict[str, list[Food]] = {}

    def _add(norm_key: str, food: Food) -> None:
        if not norm_key:
            return
        bucket = exact_map.setdefault(norm_key, [])
        if all(existing.id != food.id for existing in bucket):
            bucket.append(food)

    for f in foods.values():
        _add(normalize_food_text(f.name), f)
    for a in db.scalars(select(FoodAlias).order_by(FoodAlias.id.asc())).all():
        f = foods.get(a.food_id)
        if f is not None:
            _add(normalize_food_text(a.alias_normalized), f)
    return foods, exact_map, list(exact_map.keys())


def _candidate_dict(food: Food, score: float) -> dict[str, Any]:
    return {
        "food_id": food.id,
        "name": food.name,
        "score": round(score, 1),
        "serving_unit": food.serving_unit,
        "grams_per_unit": food.grams_per_unit,
        "approx_price_inr": food.approx_price_inr,
    }


def _match_single(
    query: str,
    exact_map: dict[str, list[Food]],
    keys: list[str],
) -> tuple[str, Food | None, float, list[dict[str, Any]]]:
    norm = normalize_food_text(query)
    if not norm:
        return "unresolved", None, 0.0, []

    if norm in exact_map:
        matches = sorted(exact_map[norm], key=lambda f: f.id)
        if len(matches) == 1:
            f = matches[0]
            return "resolved", f, 100.0, [_candidate_dict(f, 100.0)]
        cands = [_candidate_dict(f, 100.0) for f in matches[:5]]
        return "ambiguous", None, 100.0, cands

    if not keys:
        return "unresolved", None, 0.0, []

    # Use stricter token-aware scoring for short queries to avoid substring false positives
    scorer = fuzz.ratio if len(norm) <= SHORT_QUERY_MAX_LEN else fuzz.WRatio
    raw_matches = process.extract(
        norm, keys, scorer=scorer, limit=max(50, len(keys)), score_cutoff=AMBIGUOUS_FLOOR
    )
    # Deduplicate by food_id keeping best score
    by_food: dict[str, tuple[Food, float]] = {}
    for alias_key, score, _ in raw_matches:
        for f in exact_map[alias_key]:
            prev = by_food.get(f.id)
            if prev is None or score > prev[1]:
                by_food[f.id] = (f, float(score))

    ranked = sorted(by_food.values(), key=lambda x: (-x[1], x[0].id))[:3]
    if not ranked:
        return "unresolved", None, 0.0, []

    top_food, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0
    cands = [_candidate_dict(f, s) for f, s in ranked if s >= AMBIGUOUS_FLOOR]

    if top_score >= AUTO_MATCH_SCORE and (top_score - second_score >= AUTO_MATCH_MARGIN or len(ranked) == 1):
        return "resolved", top_food, top_score, cands
    if top_score >= AMBIGUOUS_FLOOR:
        return "ambiguous", None, top_score, cands
    return "unresolved", None, top_score, []


def _split_compound(text: str, exact_map: dict[str, list[Food]], keys: list[str]) -> list[str]:
    norm = normalize_food_text(text)
    if " " not in norm and "," not in text and "+" not in text:
        return []
    tokens = [
        t.strip()
        for t in re.split(r"[,+]|\band\b|\s+", norm)
        if t.strip() and t.strip() not in {"with", "and", "of", "for"}
    ]
    if len(tokens) < 2:
        return []
    matched = []
    for tok in tokens:
        if tok in exact_map:
            matched.append(tok)
    return matched if len(matched) == len(tokens) else []


async def resolve_meal_items(
    db: Session,
    meal_items: list[dict[str, Any]],
    *,
    allow_transliterate: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, Any]]:
    """Deterministic 6-step pipeline: normalize -> exact -> compound split -> RapidFuzz -> cached transliterate -> unresolved."""
    _, exact_map, keys = await run_in_threadpool(_load_alias_index, db)
    resolved_out: list[dict[str, Any]] = []

    def _resolve_initial(
        raw_name: str,
        qty: Any,
        unit: Any,
        slot: Any,
    ) -> tuple[bool, list[dict[str, Any]] | tuple[str, Food | None, float, list[dict[str, Any]]]]:
        norm = normalize_food_text(raw_name)
        status, food, score, cands = _match_single(raw_name, exact_map, keys)

        # Compound split fallback (e.g. "rice dal curd" -> 3 separate items).
        # Do not split if single-item matching already found a close full-string dish match
        # (e.g. "egg dosai" vs "egg dosa" has fuzz.ratio ~94, whereas "rice dal curd" vs "cooked rice" is ~42).
        top_cand_ratio = (
            fuzz.ratio(norm, normalize_food_text(cands[0]["name"]))
            if cands
            else 0.0
        )
        if norm not in exact_map and not (status == "resolved" and score >= AUTO_MATCH_SCORE) and top_cand_ratio < 85.0:
            split_tokens = _split_compound(raw_name, exact_map, keys)
            if split_tokens:
                had_qty_or_unit = qty is not None or unit is not None
                note = (
                    f"Split from '{raw_name}' (original qty={qty}, unit={unit}) — please confirm per-item quantity."
                    if had_qty_or_unit
                    else None
                )
                split_items: list[dict[str, Any]] = []
                for tok in split_tokens:
                    s_status, s_food, s_score, s_cands = _match_single(tok, exact_map, keys)
                    split_items.append(
                        ResolvedMealItem(
                            name_as_said=tok,
                            qty=None,
                            unit=None,
                            slot=slot,
                            status=s_status,
                            food_id=s_food.id if s_food else None,
                            food_name=s_food.name if s_food else None,
                            confidence=round(s_score, 1),
                            candidates=s_cands,
                            needs_clarification=had_qty_or_unit,
                            clarification_note=note,
                        ).__dict__
                    )
                return True, split_items
        return False, (status, food, score, cands)

    for item in meal_items:
        raw_name = str(item.get("name_as_said") or "").strip()
        qty = item.get("qty")
        unit = item.get("unit")
        slot = item.get("slot")

        was_split, payload = await run_in_threadpool(_resolve_initial, raw_name, qty, unit, slot)
        if was_split:
            assert isinstance(payload, list)
            resolved_out.extend(payload)
            continue

        assert isinstance(payload, tuple)
        status, food, score, cands = payload

        # Lazy cached Tamil -> Latin transliteration fallback (only if < AMBIGUOUS_FLOOR)
        if status == "unresolved" and allow_transliterate and has_tamil_script(raw_name):
            latin = await transliterate_to_latin(raw_name, transport=transport)
            if latin:
                t_status, t_food, t_score, t_cands = await run_in_threadpool(_match_single, latin, exact_map, keys)
                if t_status != "unresolved":
                    status, food, score, cands = t_status, t_food, t_score, t_cands

        resolved_out.append(
            ResolvedMealItem(
                name_as_said=raw_name,
                qty=qty,
                unit=unit,
                slot=slot,
                status=status,
                food_id=food.id if food else None,
                food_name=food.name if food else None,
                confidence=round(score, 1),
                candidates=cands,
            ).__dict__
        )

    return resolved_out


def search_foods(db: Session, query: str, limit: int = 12) -> list[dict[str, Any]]:
    norm = normalize_food_text(query)
    safe_limit = max(1, min(int(limit), 50))
    foods, exact_map, keys = _load_alias_index(db)
    if not norm:
        return [
            {
                "id": f.id,
                "name": f.name,
                "category": f.category,
                "serving_unit": f.serving_unit,
                "grams_per_unit": f.grams_per_unit,
                "approx_price_inr": f.approx_price_inr,
                "source_name": f.source_name,
                "source_version": f.source_version,
            }
            for f in list(foods.values())[:safe_limit]
        ]

    scorer = fuzz.ratio if len(norm) <= SHORT_QUERY_MAX_LEN else fuzz.WRatio
    matches = process.extract(norm, keys, scorer=scorer, limit=safe_limit * 2)
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    min_score = 72 if len(norm) <= SHORT_QUERY_MAX_LEN else 58
    for key, score, _ in matches:
        if score < min_score and norm not in key:
            continue
        for f in exact_map[key]:
            if f.id in seen:
                continue
            seen.add(f.id)
            out.append(
                {
                    "id": f.id,
                    "name": f.name,
                    "category": f.category,
                    "serving_unit": f.serving_unit,
                    "grams_per_unit": f.grams_per_unit,
                    "approx_price_inr": f.approx_price_inr,
                    "source_name": f.source_name,
                    "source_version": f.source_version,
                    "score": round(float(score), 1),
                }
            )
            if len(out) >= safe_limit:
                return out
    return out
