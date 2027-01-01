import asyncio
import json
from sarvamai import AsyncSarvamAI
from config.bank_settings import DEFAULT_SARVAM_API_KEY, SARVAM_AGENT_ID, VOICE_PIPELINE
from agent.bank_prompts import BANK_GREETING, BANK_SYSTEM_PROMPT
from backend.webhook_server import get_account_summary, block_customer_card, AccountSummaryRequest, BlockCardRequest


async def run_local_voice_turn(audio_file_path: str, api_key: str | None = None):
    """
    Processes one spoken customer audio turn through:
    1. Saaras v4 (Auto language detection across 11 Indian languages)
    2. Indus by Sarvam (₹0 BFSI reasoning + tool routing)
    3. Bulbul v4 Flash (Speaks back in the exact detected Indian language)
    """
    key = api_key or DEFAULT_SARVAM_API_KEY
    if not key:
        raise ValueError("Missing SARVAM_API_KEY. Enter it in the Streamlit sidebar or .streamlit/secrets.toml.")

    client = AsyncSarvamAI(api_subscription_key=key)

    # 1. Speech-to-Text with automatic language detection
    with open(audio_file_path, "rb") as audio_f:
        stt_res = await client.speech_to_text.transcribe(
            file=audio_f,
            model=VOICE_PIPELINE["stt_model"],
            language_code=VOICE_PIPELINE["language_code"],
        )

    user_text = stt_res.transcript
    detected_lang = getattr(stt_res, "language_code", "en-IN") or "en-IN"

    # 2. Banking Reasoning on Indus (₹0)
    chat_res = await client.chat.completions(
        model=VOICE_PIPELINE["llm_model"],
        messages=[
            {"role": "system", "content": f"{BANK_SYSTEM_PROMPT}\nDetected caller language: {detected_lang}"},
            {"role": "user", "content": user_text},
        ],
        temperature=0.2,
    )
    reply_text = chat_res.choices[0].message.content

    # 3. Text-to-Speech in the caller's exact detected language
    tts_res = await client.text_to_speech.convert(
        text=reply_text,
        target_language_code=detected_lang,
        model=VOICE_PIPELINE["tts_model"],
    )

    return {
        "detected_language": detected_lang,
        "caller_transcript": user_text,
        "agent_reply": reply_text,
        "tts_audio_base64": tts_res.audios[0] if getattr(tts_res, "audios", None) else None,
    }


if __name__ == "__main__":
    print(f"Configured Sarvam Agent ID: {SARVAM_AGENT_ID or 'Not set in secrets.toml'}")
    print(f"Greeting: {BANK_GREETING}")
