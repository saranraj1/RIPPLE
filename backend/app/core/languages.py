from __future__ import annotations

SUPPORTED_LANGUAGES: list[dict[str, str]] = [
    {"code": "ta-IN", "label": "Tamil", "native": "தமிழ்"},
    {"code": "hi-IN", "label": "Hindi", "native": "हिन्दी"},
    {"code": "te-IN", "label": "Telugu", "native": "తెలుగు"},
    {"code": "kn-IN", "label": "Kannada", "native": "ಕನ್ನಡ"},
    {"code": "ml-IN", "label": "Malayalam", "native": "മലയാളം"},
    {"code": "bn-IN", "label": "Bengali", "native": "বাংলা"},
    {"code": "mr-IN", "label": "Marathi", "native": "मराठी"},
    {"code": "gu-IN", "label": "Gujarati", "native": "ગુજરાતી"},
    {"code": "pa-IN", "label": "Punjabi", "native": "ਪੰਜਾਬੀ"},
    {"code": "od-IN", "label": "Odia", "native": "ଓଡ଼ିଆ"},
    {"code": "en-IN", "label": "English (India)", "native": "English"},
]

SUPPORTED_LANGUAGE_CODES: set[str] = {item["code"] for item in SUPPORTED_LANGUAGES}


def normalize_language_code(raw: str | None) -> str:
    code = (raw or "ta-IN").strip()
    return code if code in SUPPORTED_LANGUAGE_CODES else "ta-IN"
