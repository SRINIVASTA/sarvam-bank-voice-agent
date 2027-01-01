import csv
import os
from pathlib import Path
import requests
from config.bank_settings import DEFAULT_SARVAM_API_KEY, SARVAM_AGENT_ID

CSV_PATH = Path("data/emi_outbound_list.csv")
SARVAM_OUTBOUND_ENDPOINT = "https://sarvam.ai"


def trigger_emi_campaign(api_key: str | None = None, dry_run: bool = True) -> list[dict]:
    key = api_key or DEFAULT_SARVAM_API_KEY
    results = []

    with CSV_PATH.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            payload = {
                "agent_id": SARVAM_AGENT_ID,
                "to_number": row["phone_number"],
                "dynamic_variables": {
                    "customer_name": row["customer_name"],
                    "loan_type": row["loan_type"],
                    "emi_amount_inr": row["emi_amount"],
                    "due_date": row["due_date"],
                    "emi_status": row["status"],
                },
            }

            if dry_run or not key or not SARVAM_AGENT_ID:
                results.append({"customer": row["customer_name"], "phone": row["phone_number"], "mode": "DRY_RUN", "payload": payload})
            else:
                resp = requests.post(
                    SARVAM_OUTBOUND_ENDPOINT,
                    headers={"api-subscription-key": key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=15,
                )
                results.append({"customer": row["customer_name"], "phone": row["phone_number"], "status_code": resp.status_code, "response": resp.text})

    return results


if __name__ == "__main__":
    for item in trigger_emi_campaign(dry_run=True):
        print(item)
