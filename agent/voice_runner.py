from pathlib import Path
import httpx
from sarvamai import SarvamAI
from config.bank_settings import DEFAULT_SARVAM_API_KEY
from agent.bank_prompts import BANK_SYSTEM_PROMPT

ALLOWED_TTS_LANGS = {
    "en-IN", "hi-IN", "te-IN", "ta-IN", "kn-IN",
    "ml-IN", "mr-IN", "gu-IN", "bn-IN", "pa-IN", "or-IN",
}
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "mock_customers.json"
SARVAM_V2_CHAT_URL = "https://sarvam.ai"


def run_local_voice_turn(audio_file_path: str, api_key: str | None = None) -> dict:
    key = (api_key or DEFAULT_SARVAM_API_KEY).strip()
    if not key:
        return {"error": "Missing SARVAM_API_KEY. Please enter it in the sidebar."}

    client = SarvamAI(api_subscription_key=key)

    # 1. Speech-to-Text (Saaras v4 auto-detects across 11 Indian languages)
    try:
        with open(audio_file_path, "rb") as audio_f:
            stt_res = client.speech_to_text.transcribe(
                file=("recording.wav", audio_f, "audio/wav"),
                model="saaras:v4",
                mode="transcribe",
            )
    except Exception as e:
        return {"error": f"STT failed: {type(e).__name__}: {e}"}

    user_text = (getattr(stt_res, "transcript", None) or "").strip()
    detected_lang = getattr(stt_res, "language_code", None) or "en-IN"
    tts_lang = detected_lang if detected_lang in ALLOWED_TTS_LANGS else "en-IN"

    cbs_context = DB_PATH.read_text(encoding="utf-8") if DB_PATH.exists() else "{}"

    combined_prompt = (
        f"{BANK_SYSTEM_PROMPT}\n\n"
        f"Detected caller language: {tts_lang}. Reply strictly in {tts_lang} in 2 short spoken sentences.\n"
        f"CORE BANKING RECORDS (verify phone + DOB before revealing figures):\n{cbs_context}\n\n"
        f"Caller said: {user_text or 'Hello'}"
    )

    # 2. Banking Reasoning on Sarvam V2 Chat Completions
    reply_text = "Namaskaram! Welcome to Coastal India Bank. Please share your registered mobile number and date of birth."
    try:
        with httpx.Client(timeout=30.0) as http:
            resp = http.post(
                SARVAM_V2_CHAT_URL,
                headers={
                    "Authorization": f"Bearer {key}",
                    "api-subscription-key": key,
                    "Content-Type": "application/json",
                },
                json={
                    "model": "sarvam-105b-conversations",
                    "messages": [{"role": "user", "content": combined_prompt}],
                    "temperature": 0.2,
                    "max_tokens": 1024,
                },
            )
        if resp.status_code != 200:
            return {"error": f"LLM HTTP {resp.status_code}: {resp.text[:300]}"}

        payload = resp.json() if resp.content else {}
        if isinstance(payload, dict):
            choices = payload.get("choices")
            if isinstance(choices, list) and len(choices) > 0 and isinstance(choices[0], dict):
                message = choices[0].get("message")
                if isinstance(message, dict):
                    content = message.get("content")
                    if isinstance(content, str) and content.strip():
                        reply_text = content.strip()
    except Exception as e:
        return {"error": f"LLM failed: {type(e).__name__}: {e}"}

    # 3. Text-to-Speech in the caller's exact detected language
    audio_b64 = None
    try:
        tts_res = client.text_to_speech.convert(
            text=reply_text[:500],
            target_language_code=tts_lang,
            model="bulbul:v3",
            speaker="priya",
        )
        audios = getattr(tts_res, "audios", None)
        if isinstance(audios, list) and len(audios) > 0:
            audio_b64 = audios[0]
    except Exception as e:
        return {
            "detected_language": tts_lang,
            "caller_transcript": user_text,
            "agent_reply": reply_text,
            "tts_audio_base64": None,
            "tts_warning": f"TTS failed ({type(e).__name__}: {e}), showing text reply above.",
        }

    return {
        "detected_language": tts_lang,
        "caller_transcript": user_text,
        "agent_reply": reply_text,
        "tts_audio_base64": audio_b64,
    }
