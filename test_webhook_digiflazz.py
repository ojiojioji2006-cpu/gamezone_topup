"""
Skrip uji lokal untuk menembak endpoint /webhook/digiflazz dengan signature HMAC-SHA1 yang sah.
Cara pakai:
  python test_webhook_digiflazz.py <NOMOR_INVOICE> [Sukses|Pending|Gagal]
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
    print("Penggunaan: python test_webhook_digiflazz.py <NOMOR_INVOICE> [Sukses|Pending|Gagal]")
    sys.exit(1)

invoice = sys.argv[1].strip()
status = (sys.argv[2] if len(sys.argv) > 2 else "Sukses").strip()
secret = os.environ.get("DIGIFLAZZ_WEBHOOK_SECRET") or "dev-digiflazz-webhook-secret"

payload = {
    "data": {
        "ref_id": invoice,
        "customer_no": "123456781234",
        "buyer_sku_code": "ML86",
        "message": "Transaksi Sukses" if status == "Sukses" else f"Status {status}",
        "status": status,
        "rc": "00" if status == "Sukses" else "03",
        "sn": f"SN-DF-{invoice}/86DM-OK" if status == "Sukses" else "",
    }
}

raw_body = json.dumps(payload).encode("utf-8")
sig = "sha1=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha1).hexdigest()

resp = requests.post(
    "http://127.0.0.1:5000/webhook/digiflazz",
    data=raw_body,
    headers={
        "Content-Type": "application/json",
        "X-Hub-Signature": sig,
        "X-Digiflazz-Event": "update",
    },
    timeout=10,
)

print(f"HTTP {resp.status_code} -> {resp.text}")