import asyncio
import json
import tempfile
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

from config.bank_settings import DEFAULT_SARVAM_API_KEY, SARVAM_AGENT_ID, VOICE_LANGUAGES
from agent.voice_runner import run_local_voice_turn
from backend.emi_dialer import trigger_emi_campaign

st.set_page_config(page_title="Coastal India Bank · Sarvam Voice Ops", page_icon="🏦", layout="wide")

# Sidebar: Password-masked API key (just like groq-agent-sandbox)
st.sidebar.header("🔑 Sarvam AI Credentials")
sarvam_api_key = st.sidebar.text_input(
    "Sarvam API Key",
    value=st.secrets.get("SARVAM_API_KEY", DEFAULT_SARVAM_API_KEY),
    type="password",
    help="Enter your key from dashboard.sarvam.ai",
)
agent_id = st.secrets.get("SARVAM_AGENT_ID", SARVAM_AGENT_ID)
st.sidebar.caption(f"Agent ID: `{agent_id or 'Set in .streamlit/secrets.toml'}`")

st.sidebar.divider()
st.sidebar.subheader("🗣️ Active 11 Voice Languages")
st.sidebar.write(", ".join(VOICE_LANGUAGES.values()))

st.title("🏦 Coastal India Bank — Multilingual AI Call Center")
st.caption("Powered by Sarvam Saaras v4 (STT) · Indus ₹0 (LLM) · Bulbul v4 Flash (TTS)")

tab_live, tab_cbs, tab_outbound, tab_audit = st.tabs([
    "🎙️ Live Multilingual Voice Test",
    "💳 Core Banking Mock DB",
    "📞 Outbound EMI Dialer",
    "📊 RBI Audit Logs & ₹ Spend",
])

with tab_live:
    st.subheader("Test Caller Audio in Any of the 11 Indian Languages")
    audio_clip = st.audio_input("Record a customer query (Telugu, Hindi, Tamil, Kannada, English, etc.)")
    if audio_clip and st.button("Process Voice Turn", type="primary"):
        if not sarvam_api_key:
            st.error("Please enter your Sarvam API Key in the sidebar first.")
        else:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
                tmp.write(audio_clip.getvalue())
                tmp_path = tmp.name
            with st.spinner("Running Saaras v4 → Indus → Bulbul v4 Flash..."):
                res = asyncio.run(run_local_voice_turn(tmp_path, api_key=sarvam_api_key))
            st.success(f"Detected Language: **{res['detected_language']}**")
            st.markdown(f"**Caller Said:** {res['caller_transcript']}")
            st.markdown(f"**Vani (Agent):** {res['agent_reply']}")

with tab_cbs:
    st.subheader("Live Customer Accounts & Card Statuses (`data/mock_customers.json`)")
    db_path = Path("data/mock_customers.json")
    if db_path.exists():
        raw_db = json.loads(db_path.read_text(encoding="utf-8"))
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

with tab_outbound:
    st.subheader("Automated EMI Reminder Queue (`data/emi_outbound_list.csv`)")
    csv_path = Path("data/emi_outbound_list.csv")
    if csv_path.exists():
        st.dataframe(pd.read_csv(csv_path), use_container_width=True)
    dry_run = st.checkbox("Dry Run Mode (Preview payloads without dialing real phones)", value=True)
    if st.button("Run Outbound EMI Campaign"):
        out = trigger_emi_campaign(api_key=sarvam_api_key, dry_run=dry_run)
        st.json(out)

with tab_audit:
    st.subheader("Masked Call Events & Estimated Sarvam INR Spend")
    log_files = sorted(Path("audit_logs").glob("*.jsonl"))
    records = []
    for lf in log_files:
        for line in lf.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    if records:
        df_logs = pd.DataFrame(records)
        st.dataframe(df_logs, use_container_width=True)
        fig = px.histogram(df_logs, x="event_type", color="language", title="Call Center Actions by Language")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No audit logs yet. Trigger `/cbs/account-summary` or `/cbs/block-card` to see live metrics.")
