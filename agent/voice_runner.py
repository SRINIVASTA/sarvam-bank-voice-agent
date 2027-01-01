from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError
from config.bank_settings import DEFAULT_SARVAM_API_KEY
from agent.bank_prompts import BANK_SYSTEM_PROMPT

ALLOWED_TTS_LANGS = {
    "en-IN", "hi-IN", "te-IN", "ta-IN", "kn-IN",
    "ml-IN", "mr-IN", "gu-IN", "bn-IN", "pa-IN", "or-IN",
}

async def run_local_voice_turn(audio_file_path: str, api_key: str | None = None):
    key = (api_key or DEFAULT_SARVAM_API_KEY).strip()
    if not key:
        raise ValueError("Missing SARVAM_API_KEY. Enter it in the Streamlit sidebar.")

    client = AsyncSarvamAI(api_subscription_key=key)

    # 1. Speech-to-Text (Working!)
    try:
        with open(audio_file_path, "rb") as audio_f:
            stt_res = await client.speech_to_text.transcribe(
                file=("recording.wav", audio_f, "audio/wav"),
                model="saaras:v4",
                mode="transcribe",
            )
    except ApiError as e:
        raise RuntimeError(f"Sarvam STT Error ({e.status_code}): {e.body}") from e

    user_text = getattr(stt_res, "transcript", "") or ""
    detected_lang = getattr(stt_res, "language_code", None) or "en-IN"
    tts_lang = detected_lang if detected_lang in ALLOWED_TTS_LANGS else "en-IN"

    # 2. Banking Reasoning (Use valid Sarvam API model slug 'sarvam-m' with fallback to 'sarvam-105b')
    reply_text = None
    last_llm_err = None
    for candidate_model in ["sarvam-m", "sarvam-105b"]:
        try:
            chat_res = await client.chat.completions(
                model=candidate_model,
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
            break
        except ApiError as e:
            last_llm_err = e

    if reply_text is None:
        raise RuntimeError(f"Sarvam LLM Error ({last_llm_err.status_code}): {last_llm_err.body}")

    # 3. Text-to-Speech in the caller's exact detected language
    try:
        tts_res = await client.text_to_speech.convert(
            text=reply_text[:500],
            target_language_code=tts_lang,
            model="bulbul:v3",
            speaker="priya",
        )
    except ApiError as e:
        raise RuntimeError(f"Sarvam TTS Error ({e.status_code}): {e.body}") from e

    return {
        "detected_language": tts_lang,
        "caller_transcript": user_text,
        "agent_reply": reply_text,
        "tts_audio_base64": tts_res.audios[0] if getattr(tts_res, "audios", None) else None,
    }
