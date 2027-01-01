from pathlib import Path
import httpx
from sarvamai import AsyncSarvamAI
from config.bank_settings import DEFAULT_SARVAM_API_KEY
from agent.bank_prompts import BANK_SYSTEM_PROMPT

ALLOWED_TTS_LANGS = {
    "en-IN", "hi-IN", "te-IN", "ta-IN", "kn-IN",
    "ml-IN", "mr-IN", "gu-IN", "bn-IN", "pa-IN", "or-IN",
}
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "mock_customers.json"

async def run_local_voice_turn(audio_file_path: str, api_key: str | None = None):
    key = (api_key or DEFAULT_SARVAM_API_KEY).strip()
    if not key:
        raise ValueError("Missing SARVAM_API_KEY. Enter it in the Streamlit sidebar.")

    client = AsyncSarvamAI(api_subscription_key=key)

    # 1. Speech-to-Text (Saaras v4 auto-detects across 11 Indian languages)
    try:
        with open(audio_file_path, "rb") as audio_f:
            stt_res = await client.speech_to_text.transcribe(
                file=("recording.wav", audio_f, "audio/wav"),
                model="saaras:v4",
                mode="transcribe",
            )
    except Exception as e:
        raise RuntimeError(f"Sarvam STT Error: {getattr(e, 'body', str(e))}") from e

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

    # 2. Banking Reasoning directly on Sarvam v2 /chat/completions (sarvam-105b)
    try:
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.post(
                "https://sarvam.ai",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "sarvam-105b",
                    "messages": [{"role": "user", "content": combined_prompt}],
                    "temperature": 0.2,
                    "max_tokens": 1024,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices") or []
            msg = choices[0].get("message", {}) if choices else {}
            raw_content = msg.get("content") or ""
            reply_text = (
                raw_content.strip()
                if raw_content.strip()
                else "Namaskaram! Welcome to Coastal India Bank. Please share your registered mobile number and date of birth so I can assist you."
            )
    except Exception as e:
        raise RuntimeError(f"Sarvam LLM Error: {str(e)}") from e

    # 3. Text-to-Speech in the caller's exact detected language
    safe_tts_text = str(reply_text)[:500]
    try:
        tts_res = await client.text_to_speech.convert(
            text=safe_tts_text,
            target_language_code=tts_lang,
            model="bulbul:v3",
            speaker="priya",
        )
    except Exception as e:
        raise RuntimeError(f"Sarvam TTS Error: {getattr(e, 'body', str(e))}") from e

    return {
        "detected_language": tts_lang,
        "caller_transcript": user_text,
        "agent_reply": reply_text,
        "tts_audio_base64": tts_res.audios[0] if getattr(tts_res, "audios", None) else None,
    }
