import json
from datetime import datetime
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from config.bank_settings import WEBHOOK_SECRET

app = FastAPI(title="Coastal India Bank CBS Webhook")
DB_PATH = Path("data/mock_customers.json")
AUDIT_DIR = Path("audit_logs")
AUDIT_DIR.mkdir(exist_ok=True)


def verify_secret(x_api_secret: str | None):
    if x_api_secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized webhook call")


def load_db() -> dict:
    return json.loads(DB_PATH.read_text(encoding="utf-8"))


def save_db(data: dict):
    DB_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def write_audit_log(event_type: str, phone: str, language: str, details: dict):
    masked_phone = f"{phone[:5]}XXXXX" if len(phone) >= 8 else "UNKNOWN"
    entry = {
        "timestamp": datetime.now().isoformat(),
        "event_type": event_type,
        "caller": masked_phone,
        "language": language,
        "details": details,
    }
    log_file = AUDIT_DIR / f"audit_{datetime.now().strftime('%Y%m%d')}.jsonl"
    with log_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


class AccountSummaryRequest(BaseModel):
    phone_number: str
    dob: str
    detected_language: str = "auto"


class BlockCardRequest(BaseModel):
    phone_number: str
    card_type: Literal["DEBIT", "CREDIT"]
    reason: str = "LOST_OR_STOLEN"
    detected_language: str = "auto"


class CallEndedWebhook(BaseModel):
    call_id: str
    phone_number: str = "UNKNOWN"
    duration_seconds: float = 0.0
    detected_language: str = "en-IN"
    tts_characters: int = 0
    outcome: str = "COMPLETED"
    transcript_summary: str = ""


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "Coastal India Bank CBS Webhook"}


@app.post("/cbs/account-summary")
def get_account_summary(req: AccountSummaryRequest, x_api_secret: str = Header(None)):
    verify_secret(x_api_secret)
    customers = load_db()
    cust = customers.get(req.phone_number)

    if not cust:
        write_audit_log("AUTH_NOT_FOUND", req.phone_number, req.detected_language, {})
        return {"status": "not_found", "message": "Registered mobile number not found."}

    if cust["dob"] != req.dob:
        write_audit_log("AUTH_DOB_MISMATCH", req.phone_number, req.detected_language, {"customer_id": cust["customer_id"]})
        return {"status": "verification_failed", "message": "Date of birth did not match."}

    write_audit_log("ACCOUNT_SUMMARY_VIEWED", req.phone_number, req.detected_language, {"customer_id": cust["customer_id"]})
    return {
        "status": "success",
        "customer_name": cust["name"],
        "branch": cust["branch"],
        "account_number": cust["account_number"],
        "savings_balance_inr": cust["balance"],
        "credit_card": cust["cards"].get("CREDIT"),
        "loan_emi": cust.get("loan_emi"),
    }


@app.post("/cbs/block-card")
def block_customer_card(req: BlockCardRequest, x_api_secret: str = Header(None)):
    verify_secret(x_api_secret)
    customers = load_db()
    cust = customers.get(req.phone_number)

    if not cust or req.card_type not in cust.get("cards", {}):
        return {"status": "not_found", "message": f"No {req.card_type} card found for this number."}

    card = cust["cards"][req.card_type]
    if card["status"] == "BLOCKED":
        return {
            "status": "already_blocked",
            "card_type": req.card_type,
            "last4": card["last4"],
            "message": f"{req.card_type} card ending in {card['last4']} is already blocked.",
        }

    card["status"] = "BLOCKED"
    save_db(customers)
    ref_id = f"BLK-{req.card_type[:3]}-{datetime.now().strftime('%H%M%S')}"
    write_audit_log(
        "CARD_BLOCKED",
        req.phone_number,
        req.detected_language,
        {"customer_id": cust["customer_id"], "card_type": req.card_type, "last4": card["last4"], "ref_id": ref_id},
    )

    return {
        "status": "blocked_success",
        "card_type": req.card_type,
        "last4": card["last4"],
        "reference_id": ref_id,
        "message": f"{req.card_type} card ending in {card['last4']} is now permanently blocked.",
    }


@app.post("/events/call-ended")
def log_completed_call(event: CallEndedWebhook, x_api_secret: str = Header(None)):
    """Receives post-call analytics from Sarvam Voice Agents to display in Streamlit."""
    verify_secret(x_api_secret)
    stt_cost = (event.duration_seconds / 60.0) * 0.49
    tts_cost = (event.tts_characters / 1000.0) * 2.00
    total_inr = round(stt_cost + tts_cost, 4)

    write_audit_log(
        "CALL_COMPLETED",
        event.phone_number,
        event.detected_language,
        {
            "call_id": event.call_id,
            "duration_seconds": event.duration_seconds,
            "tts_characters": event.tts_characters,
            "estimated_cost_inr": total_inr,
            "outcome": event.outcome,
            "summary": event.transcript_summary,
        },
    )
    return {"status": "logged", "estimated_cost_inr": total_inr}
