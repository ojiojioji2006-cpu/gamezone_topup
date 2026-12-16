"""
Skrip uji lokal untuk menembak endpoint /webhook/tripay dengan signature HMAC-SHA256 yang sah.
Cara pakai:
  python test_webhook_tripay.py INV20261202XXXXXX
"""

import hashlib
import hmac
import json
import os
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

if len(sys.argv) < 2:
    print("Penggunaan: python test_webhook_tripay.py <NOMOR_INVOICE> [PAID|EXPIRED|FAILED]")
    sys.exit(1)

invoice = sys.argv[1].strip()
status = (sys.argv[2] if len(sys.argv) > 2 else "PAID").strip().upper()
private_key = os.environ.get("TRIPAY_PRIVATE_KEY") or "dev-tripay-private-key-test"

payload = {
    "reference": f"DEV-T123-{invoice}",
    "merchant_ref": invoice,
    "payment_method": "QRIS",
    "payment_method_code": "QRIS",
    "status": status,
    "is_closed_payment": 1,
}

raw_body = json.dumps(payload).encode("utf-8")
signature = hmac.new(private_key.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

resp = requests.post(
    "http://127.0.0.1:5000/webhook/tripay",
    data=raw_body,
    headers={
        "Content-Type": "application/json",
        "X-Callback-Event": "payment_status",
        "X-Callback-Signature": signature,
    },
    timeout=10,
)

print(f"HTTP {resp.status_code} -> {resp.text}")