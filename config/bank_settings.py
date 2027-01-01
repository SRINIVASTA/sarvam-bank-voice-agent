import os
import tomllib
from pathlib import Path

SECRETS_PATH = Path(".streamlit/secrets.toml")


def load_toml_secrets() -> dict:
    """Reads .streamlit/secrets.toml so both FastAPI and Streamlit share one config file."""
    if SECRETS_PATH.exists():
        with SECRETS_PATH.open("rb") as f:
            return tomllib.load(f)
    return {}


_SECRETS = load_toml_secrets()

# Optional fallback from secrets; primary entry is via Streamlit password sidebar
DEFAULT_SARVAM_API_KEY = os.getenv("SARVAM_API_KEY") or _SECRETS.get("SARVAM_API_KEY", "")
SARVAM_AGENT_ID = os.getenv("SARVAM_AGENT_ID") or _SECRETS.get("SARVAM_AGENT_ID", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET") or _SECRETS.get("WEBHOOK_SECRET", "coastal-bank-sec-9821")
PORT = int(os.getenv("PORT") or _SECRETS.get("PORT", 8000))

SARVAM_BASE_URL = "https://sarvam.ai"

# Exact 11 languages supporting two-way voice (Saaras v4 STT + Bulbul v4 Flash TTS)
VOICE_LANGUAGES = {
    "en-IN": "English (India)",
    "hi-IN": "Hindi",
    "te-IN": "Telugu",
    "ta-IN": "Tamil",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "gu-IN": "Gujarati",
    "bn-IN": "Bengali",
    "pa-IN": "Punjabi",
    "or-IN": "Odia",
}

VOICE_PIPELINE = {
    "stt_model": "saaras:v4",          # ₹0.49/min with auto language detection
    "llm_model": "indus",              # ₹0 free tier
    "tts_model": "bulbul:v4-flash",    # ₹2/1K chars WebSocket streaming
    "language_code": "unknown",        # Auto-detects any of the 11 languages mid-call
    "keyterms": [
        "Visakhapatnam",
        "UPI",
        "NEFT",
        "RTGS",
        "IMPS",
        "IFSC",
        "EMI",
        "KYC",
        "CIBIL",
        "RuPay",
    ],
}
