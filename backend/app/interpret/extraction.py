from __future__ import annotations

import json
from typing import Any

import httpx
from pydantic import ValidationError

from app.interpret.schemas import RippleExtractionProposal
from app.sarvam.llm import chat_json

SCHEMA_STR = """{
  "intents": ["log_meal" | "set_constraint" | "report_readiness" | "ask_plan"],
  "meal_items": [{"name_as_said": string, "qty": number|null, "unit": string|null, "slot": "breakfast"|"lunch"|"dinner"|"snack"|null}],
  "constraints": [{"type": "time_min"|"budget_inr"|"gym_ok"|"equipment", "value": number|boolean|string|null, "scope": "today"|"this_week"|"standing", "applies_to": "breakfast"|"lunch"|"dinner"|"workout"|null}],
  "readiness": {"sleep_hours": number|null, "fatigue": integer|null, "soreness": [{"region": string, "level": integer}], "pain": [{"region": string}]},
  "workout_reference": {"muscle": string|null, "when": string|null},
  "needs_clarification": [string]
}"""

SYSTEM_PROMPT = f"""You extract structured fitness and nutrition data from Tamil, English, or code-mixed Tanglish messages.
Return ONLY a single JSON object matching this exact schema (include every top-level key):
{SCHEMA_STR}

Rules:
- intents: include every intent present ("log_meal", "set_constraint", "report_readiness", "ask_plan").
- Emit ONE separate meal_items object per distinct food (e.g. "rice dal curd" -> 3 separate items: "rice", "dal", "curd"; "moonu idli sambar" -> "idli" qty=3 and "sambar" qty=null). Never merge multiple dishes into one item.
- Do NOT put meal names like "Dinner" or rupee budgets into meal_items.
- Keep name_as_said verbatim. Never invent qty/unit; if vague (e.g. "some biryani"), set qty=null and add a short clarification question to needs_clarification.
- Parse Tamil/Tanglish numbers: oru/ஒரு/ஒண்ணு=1, rendu/ரெண்டு=2, moonu/மூணு=3, naalu/நாலு=4, anju/அஞ்சு=5, aaru/ஆறு=6.
- constraints: time limits -> type="time_min" (integer minutes); money limits -> type="budget_inr" (number rupees, set applies_to if a meal is mentioned); gym closed/no gym -> type="gym_ok", value=false; available gear -> type="equipment", value=string.
- workout_reference: past/today workout mention (e.g. "நேத்து chest workout" -> muscle="chest", when="yesterday"; "workout skip" -> when="today"). Do NOT put past workouts in readiness.pain.
- readiness: sleep_hours as number; clearly stated soreness goes in soreness (level 1-5 default 3 if unstated); injury/pain (like "hurts", "pain") or ambiguous pain-vs-soreness goes in pain. Leave empty arrays [] when not mentioned.
- needs_clarification: empty [] unless something genuinely needs asking (like vague food quantity).

Example 1:
User: "Morning moonu idli sambar, dinner-ku 70 rupees budget."
Output:
{{"intents":["log_meal","set_constraint"],"meal_items":[{{"name_as_said":"idli","qty":3,"unit":null,"slot":"breakfast"}},{{"name_as_said":"sambar","qty":null,"unit":null,"slot":"breakfast"}}],"constraints":[{{"type":"budget_inr","value":70,"scope":"today","applies_to":"dinner"}}],"readiness":{{"sleep_hours":null,"fatigue":null,"soreness":[],"pain":[]}},"workout_reference":{{"muscle":null,"when":null}},"needs_clarification":[]}}

Example 2:
User: "நேத்து legs பண்ணேன். இன்னைக்கு 25 mins தான், gym closed."
Output:
{{"intents":["set_constraint"],"meal_items":[],"constraints":[{{"type":"time_min","value":25,"scope":"today","applies_to":"workout"}},{{"type":"gym_ok","value":false,"scope":"today","applies_to":"workout"}}],"readiness":{{"sleep_hours":null,"fatigue":null,"soreness":[],"pain":[]}},"workout_reference":{{"muscle":"legs","when":"yesterday"}},"needs_clarification":[]}}"""


def strip_code_fences(text: str) -> str:
    s = text.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return s


def _parse_and_validate(raw_content: str) -> tuple[RippleExtractionProposal | None, str | None]:
    try:
        parsed = json.loads(strip_code_fences(raw_content))
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON: {exc}"
    try:
        return RippleExtractionProposal.model_validate(parsed), None
    except ValidationError as exc:
        return None, f"Schema validation failed: {exc.errors()}"


async def extract_proposal(
    user_text: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Run Sarvam 105B Conversations extraction with strict Pydantic v2 validation + 1 repair retry."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_text},
    ]

    total_latency_ms = 0.0
    last_error = ""

    for attempt in range(2):  # Initial + max 1 repair retry
        res = await chat_json(messages, transport=transport)
        total_latency_ms += float(res["latency_ms"])
        proposal, err = _parse_and_validate(res["content"])
        if proposal is not None:
            return {
                "ok": True,
                "proposal": proposal,
                "latency_ms": round(total_latency_ms, 1),
                "attempts": attempt + 1,
            }
        last_error = err or "Unknown extraction error"
        if attempt == 0:
            messages.append({"role": "assistant", "content": res["content"][:1000]})
            messages.append(
                {
                    "role": "user",
                    "content": f"Your JSON failed validation ({last_error[:300]}). Return ONLY a valid corrected JSON object matching the exact schema.",
                }
            )

    return {
        "ok": False,
        "proposal": None,
        "error": last_error,
        "latency_ms": round(total_latency_ms, 1),
        "attempts": 2,
    }
