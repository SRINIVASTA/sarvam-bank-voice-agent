import json
from sarvamai import AsyncSarvamAI
from config.bank_settings import DEFAULT_SARVAM_API_KEY, SARVAM_AGENT_ID
from agent.bank_prompts import BANK_GREETING, BANK_SYSTEM_PROMPT

async def run_local_voice_turn(audio_file_path: str, api_key: str | None = None):
    """
    Processes one spoken customer audio turn through:
    1. Saaras v3 REST STT (Auto language detection across Indian languages)
    2. Indus / Sarvam-105B (BFSI reasoning)
    3. Bulbul TTS (Speaks back in the exact detected Indian language)
    """
    key = api_key or DEFAULT_SARVAM_API_KEY
    if not key:
        raise ValueError("Missing SARVAM_API_KEY. Enter it in the Streamlit sidebar.")

    client = AsyncSarvamAI(api_subscription_key=key)

    # 1. Speech-to-Text (saaras:v3 supports REST file upload + auto language detect)
    with open(audio_file_path, "rb") as audio_f:
        stt_res = await client.speech_to_text.transcribe(
            file=audio_f,
            model="saaras:v3",
            mode="transcribe",
            language_code="unknown",
        )

    user_text = getattr(stt_res, "transcript", "") or ""
    detected_lang = getattr(stt_res, "language_code", None) or "en-IN"

    # Fallback if detected language is outside the 11 TTS languages
    allowed_tts_langs = {
        "en-IN", "hi-IN", "te-IN", "ta-IN", "kn-IN",
        "ml-IN", "mr-IN", "gu-IN", "bn-IN", "pa-IN", "or-IN"
    }
    tts_lang = detected_lang if detected_lang in allowed_tts_langs else "en-IN"

    # 2. Banking Reasoning on Indus (₹0)
    chat_res = await client.chat.completions(
        model="indus",
        messages=[
            {
                "role": "system",
                "content": f"{BANK_SYSTEM_PROMPT}\nDetected caller language: {tts_lang}. Reply strictly in {tts_lang}.",
            },
            {"role": "user", "content": user_text or "Hello"},
        ],
        temperature=0.2,
    )
    reply_text = chat_res.choices[0].message.content

    # 3. Text-to-Speech in the caller's exact detected language
    tts_res = await client.text_to_speech.convert(
        text=reply_text[:500],
        target_language_code=tts_lang,
        model="bulbul:v3",
        speaker="priya",
    )

    return {
        "detected_language": tts_lang,
        "caller_transcript": user_text,
        "agent_reply": reply_text,
        "tts_audio_base64": tts_res.audios[0] if getattr(tts_res, "audios", None) else None,
    }
