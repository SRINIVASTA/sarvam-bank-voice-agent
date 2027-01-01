import sys
from pathlib import Path

# Ensure repository root is in sys.path so config/, agent/, and backend/ import cleanly on Streamlit Cloud
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import base64
import json
import tempfile
from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st

from config.bank_settings import DEFAULT_SARVAM_API_KEY, VOICE_LANGUAGES
from agent.voice_runner import run_local_voice_turn
from backend.emi_dialer import trigger_emi_campaign

st.set_page_config(page_title="Coastal India Bank · Sarvam Voice Ops", page_icon="🏦", layout="wide")

DB_PATH = ROOT_DIR / "data" / "mock_customers.json"
CSV_PATH = ROOT_DIR / "data" / "emi_outbound_list.csv"
AUDIT_DIR = ROOT_DIR / "audit_logs"


def load_customers() -> dict:
    if DB_PATH.exists():
        return json.loads(DB_PATH.read_text(encoding="utf-8"))
    return {}


def save_customers(data: dict):
    try:
        DB_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def log_event(event_type: str, phone: str, language: str, details: dict):
    masked_phone = f"{phone[:5]}XXXXX" if len(phone) >= 8 else "UNKNOWN"
    entry = {
        "timestamp": datetime.now().isoformat(),
        "event_type": event_type,
        "caller": masked_phone,
        "language": language,
        "details": details,
    }
    if "audit_records" not in st.session_state:
        st.session_state["audit_records"] = []
    st.session_state["audit_records"].append(entry)

    try:
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        log_file = AUDIT_DIR / f"audit_{datetime.now().strftime('%Y%m%d')}.jsonl"
        with log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def get_secret_safe(key: str, default: str = "") -> str:
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default


# Sidebar: Password-masked API key only (no secrets.toml required)
st.sidebar.header("🔑 Sarvam AI Credentials")
sarvam_api_key = st.sidebar.text_input(
    "Sarvam API Key",
    value=get_secret_safe("SARVAM_API_KEY", DEFAULT_SARVAM_API_KEY),
    type="password",
    help="Enter your key from dashboard.sarvam.ai",
)

st.sidebar.divider()
st.sidebar.subheader("🗣️ Active 11 Voice Languages")
st.sidebar.write(", ".join(VOICE_LANGUAGES.values()))

st.title("🏦 Coastal India Bank — Multilingual AI Call Center")
st.caption("Powered by Sarvam Saaras v4 (STT) · Sarvam 105B (LLM) · Bulbul v3 (TTS)")

tab_live, tab_cbs, tab_outbound, tab_audit = st.tabs([
    "🎙️ Live Multilingual Voice Test",
    "💳 Core Banking Mock DB & Actions",
    "📞 Outbound EMI Dialer",
    "📊 RBI Audit Logs & ₹ Spend",
])

with tab_live:
    st.subheader("Speak in Any of the 11 Indian Languages (Auto-Detect)")
    st.info("Try saying in Telugu, Hindi, Tamil, Kannada, or English: *'Check my balance for +919848012345, DOB 1988-05-14'* or *'Block my debit card'*.")

    audio_clip = st.audio_input("Record your voice query")
    if audio_clip and st.button("Process Voice Turn", type="primary"):
        if not sarvam_api_key:
            st.error("Please enter your Sarvam API Key in the sidebar password box first.")
        else:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
                tmp.write(audio_clip.getvalue())
                tmp_path = tmp.name

            with st.spinner("Running Saaras v4 → Sarvam 105B → Bulbul v3..."):
                res = run_local_voice_turn(tmp_path, api_key=sarvam_api_key)

            if "error" in res:
                st.error(res["error"])
            else:
                detected_lang = res.get("detected_language", "en-IN")
                transcript = res.get("caller_transcript", "")
                reply = res.get("agent_reply", "")
                audio_b64 = res.get("tts_audio_base64")

                log_event("VOICE_TURN", "+9198480XXXXX", detected_lang, {"transcript": transcript})

                st.success(f"Detected Language: **{VOICE_LANGUAGES.get(detected_lang, detected_lang)} (`{detected_lang}`)**")
                st.markdown(f"**Caller Said:** {transcript}")
                st.markdown(f"**Vani (Agent):** {reply}")

                if res.get("tts_warning"):
                    st.warning(res["tts_warning"])

                if audio_b64:
                    st.audio(base64.b64decode(audio_b64), format="audio/wav", autoplay=True)

with tab_cbs:
    st.subheader("Live Customer Accounts & Card Statuses (`data/mock_customers.json`)")
    if "customers_db" not in st.session_state:
        st.session_state["customers_db"] = load_customers()
    raw_db = st.session_state["customers_db"]

    if raw_db:
        rows = []
        for phone, c in raw_db.items():
            rows.append({
                "Phone": phone,
                "ID": c["customer_id"],
                "Name": c["name"],
                "DOB": c["dob"],
                "Balance (₹)": c["balance"],
                "Debit Card": c["cards"].get("DEBIT", {}).get("status", "N/A"),
                "Credit Card": c["cards"].get("CREDIT", {}).get("status", "N/A"),
                "EMI Status": (c.get("loan_emi") or {}).get("status", "NONE"),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True)

        st.divider()
        st.subheader("⚡ Quick CBS Simulator (Verify Balance or Block Debit/Credit Card)")
        col1, col2, col3 = st.columns(3)
        with col1:
            sel_phone = st.selectbox("Customer Mobile", list(raw_db.keys()))
        with col2:
            dob_input = st.text_input("Verify DOB (YYYY-MM-DD)", value=raw_db[sel_phone]["dob"])
        with col3:
            card_choice = st.selectbox("Card Type to Block", ["DEBIT", "CREDIT"])

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Check Account Summary"):
                cust = raw_db[sel_phone]
                if cust["dob"] == dob_input:
                    log_event("ACCOUNT_SUMMARY_VIEWED", sel_phone, "en-IN", {"customer_id": cust["customer_id"]})
                    st.success(f"**{cust['name']}** ({cust['account_number']}) — Savings Balance: **₹{cust['balance']:,.2f}**")
                    if cust.get("loan_emi"):
                        st.info(f"Loan EMI: {cust['loan_emi']['loan_type']} · ₹{cust['loan_emi']['emi_amount']} due on {cust['loan_emi']['next_due_date']} ({cust['loan_emi']['status']})")
                else:
                    st.error("Date of Birth verification failed.")
        with b2:
            if st.button("Block Selected Card", type="primary"):
                cust = raw_db[sel_phone]
                if card_choice not in cust.get("cards", {}):
                    st.warning(f"{cust['name']} does not hold a {card_choice} card.")
                elif cust["cards"][card_choice]["status"] == "BLOCKED":
                    st.info(f"{card_choice} card ending in {cust['cards'][card_choice]['last4']} is already blocked.")
                else:
                    cust["cards"][card_choice]["status"] = "BLOCKED"
                    save_customers(raw_db)
                    ref_id = f"BLK-{card_choice[:3]}-{datetime.now().strftime('%H%M%S')}"
                    log_event("CARD_BLOCKED", sel_phone, "en-IN", {"card_type": card_choice, "ref_id": ref_id})
                    st.success(f"{card_choice} card ending in {cust['cards'][card_choice]['last4']} blocked! Ref: `{ref_id}`")
                    st.rerun()

with tab_outbound:
    st.subheader("Automated EMI Reminder Queue (`data/emi_outbound_list.csv`)")
    if CSV_PATH.exists():
        st.dataframe(pd.read_csv(CSV_PATH), use_container_width=True)
    dry_run = st.checkbox("Dry Run Mode (Preview payloads without dialing real phones)", value=True)
    if st.button("Run Outbound EMI Campaign"):
        out = trigger_emi_campaign(api_key=sarvam_api_key, dry_run=dry_run)
        st.json(out)

with tab_audit:
    st.subheader("Masked Call Events & Estimated Sarvam INR Spend")
    records = list(st.session_state.get("audit_records", []))
    if AUDIT_DIR.exists():
        for lf in sorted(AUDIT_DIR.glob("*.jsonl")):
            for line in lf.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    records.append(json.loads(line))

    if records:
        df_logs = pd.DataFrame(records).drop_duplicates(subset=["timestamp", "event_type"])
        st.dataframe(df_logs, use_container_width=True)
        fig = px.histogram(df_logs, x="event_type", color="language", title="Call Center Actions by Language")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No audit logs yet. Record a voice query or run a CBS action to see live metrics.")
