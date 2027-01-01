# 🏦 Coastal India Bank — Multilingual AI Voice Agent (Sarvam AI)

An interactive, AI-powered Indian banking call center built with **Streamlit**, **Sarvam AI** (`Saaras v4` STT, `Indus` LLM, and `Bulbul v4 Flash` TTS), **FastAPI**, and **Plotly**. Callers can speak naturally in any of **11 Indian languages**—with zero IVR menus—to verify savings balances, check loan EMIs, or immediately block lost Debit and Credit cards.

---

## ✨ Key Features

- **11-Language Two-Way Voice Pipeline (`Saaras v4` + `Indus` + `Bulbul v4 Flash`):**
  - Automatically detects the caller's language across **English, Hindi, Telugu, Tamil, Kannada, Malayalam, Marathi, Gujarati, Bengali, Punjabi, and Odia** (`language_code="unknown"`) and replies out loud in that exact same language.
  - Handles natural Indian code-switching (e.g., mixing English banking terms like *balance*, *credit card*, *EMI*, or *block* into Telugu, Hindi, or Tamil).
- **RBI & BFSI Security Guardrails:**
  - Never requests sensitive credentials (ATM PIN, CVV, NetBanking password, or SMS OTP).
  - Enforces registered mobile number + Date of Birth (`YYYY-MM-DD`) verification before disclosing account balances or loan dues.
  - Automatically masks caller phone numbers (`+91984XXXXX`) in `audit_logs/`.
- **Debit & Credit Card Hotlisting:**
  - Supports instant emergency blocking for both **Debit** and **Credit** cards (`POST /cbs/block-card` and in-app CBS simulator), generating unique reference IDs (`BLK-DEB-...` / `BLK-CRE-...`).
- **Bring Your Own Sarvam API Key:**
  - Secure sidebar password input (`type="password"`) so anyone visiting the deployed Streamlit app can test it with their own Sarvam API key—no `.streamlit/secrets.toml` required.
- **Outbound EMI Reminder Dialer & Plotly Ops Monitor:**
  - Includes a CSV-driven outbound reminder queue (`data/emi_outbound_list.csv`) and live Plotly charts tracking call center actions across Indian languages.

---

## 📂 Repository Structure

```text
sarvam-bank-voice-agent/
├── .gitignore                  # Excludes secrets, cache, and runtime audit logs
├── requirements.txt            # Python dependencies (sarvamai, streamlit, fastapi, plotly, pandas)
├── README.md                   # Setup and deployment guide
│
├── config/
│   ├── __init__.py
│   └── bank_settings.py        # 11 voice language codes, Sarvam v4 model configs, and BFSI keyterms
│
├── agent/
│   ├── __init__.py
│   ├── bank_prompts.py         # Multilingual persona ('Vani') and BFSI security instructions
│   └── voice_runner.py         # Async Saaras v4 -> Indus -> Bulbul v4 Flash voice turn runner
│
├── backend/
│   ├── __init__.py
│   ├── webhook_server.py       # Optional FastAPI CBS webhooks (/cbs/account-summary, /cbs/block-card)
│   └── emi_dialer.py           # Batch outbound EMI reminder runner
│
├── data/
│   ├── mock_customers.json     # 10 Indian banking customer profiles (balances, cards, loan EMIs)
│   └── emi_outbound_list.csv   # Sample outbound EMI reminder schedule
│
├── dashboard/
│   └── bank_ops_monitor.py     # Main Streamlit UI, live mic voice tester, CBS simulator, and Plotly charts
│
└── audit_logs/                 # Auto-generated masked JSONL audit trail
