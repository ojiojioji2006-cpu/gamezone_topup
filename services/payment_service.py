import hashlib
import hmac
import secrets
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta

import requests
from flask import current_app


PAYMENT_METHODS = [
    {
        "code": "QRIS",
        "tripay_code": "QRIS",
        "name": "QRIS (Semua E-Wallet & Mobile Banking)",
        "category": "QRIS",
        "fee": 750,
        "badge": "Populer",
        "account_setting_key": "ewallet_number",
        "default_account": "NMID: ID1026000012345 a.n. GAMEZONE TOPUP",
        "instructions": [
            "Buka aplikasi e-wallet (DANA, OVO, GoPay, ShopeePay) atau Mobile Banking yang mendukung QRIS.",
            "Pilih menu Scan / Bayar QRIS.",
            "Arahkan kamera ke kode QR di halaman ini.",
            "Periksa kesesuaian nominal total pembayaran lalu selesaikan transaksi.",
        ],
    },
    {
        "code": "DANA",
        "tripay_code": "DANA",
        "name": "DANA",
        "category": "E-Wallet",
        "fee": 1000,
        "badge": "Cepat",
        "account_setting_key": "ewallet_number",
        "default_account": "0812-3456-7890 a.n. GAMEZONE TOPUP",
        "instructions": [
            "Buka aplikasi DANA atau klik tombol halaman pembayaran jika memakai gateway otomatis.",
            "Pastikan nominal pembayaran sesuai dengan tagihan invoice.",
            "Selesaikan pembayaran sebelum batas waktu habis.",
        ],
    },
    {
        "code": "OVO",
        "tripay_code": "OVO",
        "name": "OVO",
        "category": "E-Wallet",
        "fee": 1000,
        "badge": "",
        "account_setting_key": "ewallet_number",
        "default_account": "0812-3456-7890 a.n. GAMEZONE TOPUP",
        "instructions": [
            "Buka aplikasi OVO atau ikuti instruksi pembayaran pada halaman invoice.",
            "Periksa total tagihan sebelum konfirmasi PIN OVO.",
            "Status pesanan diperbarui setelah pembayaran terverifikasi.",
        ],
    },
    {
        "code": "GoPay",
        "tripay_code": "QRIS",
        "name": "GoPay (via QRIS)",
        "category": "E-Wallet",
        "fee": 750,
        "badge": "",
        "account_setting_key": "ewallet_number",
        "default_account": "0812-3456-7890 a.n. GAMEZONE TOPUP",
        "instructions": [
            "Buka aplikasi Gojek / GoPay lalu pilih menu Bayar / Scan QR.",
            "Scan kode QR yang muncul di halaman ini.",
            "Konfirmasi nominal dan masukkan PIN GoPay Anda.",
        ],
    },
    {
        "code": "ShopeePay",
        "tripay_code": "SHOPEEPAY",
        "name": "ShopeePay",
        "category": "E-Wallet",
        "fee": 1000,
        "badge": "",
        "account_setting_key": "ewallet_number",
        "default_account": "0812-3456-7890 a.n. GAMEZONE TOPUP",
        "instructions": [
            "Buka aplikasi Shopee lalu pilih menu ShopeePay.",
            "Lakukan pembayaran sesuai nominal tagihan atau tautan pembayaran.",
            "Tunggu sistem memverifikasi transaksi Anda.",
        ],
    },
    {
        "code": "Transfer BCA",
        "tripay_code": "BCAVA",
        "name": "Virtual Account / Transfer BCA",
        "category": "Transfer Bank",
        "fee": 4000,
        "badge": "Bank",
        "account_setting_key": "bank_bca",
        "default_account": "1234567890 a.n. PT Gamezone Digital Nusantara",
        "instructions": [
            "Masuk ke m-BCA, myBCA, KlikBCA, atau ATM BCA.",
            "Pilih menu Transfer BCA Virtual Account (gateway) atau Transfer Rekening BCA (manual).",
            "Masukkan nomor tujuan dan nominal pembayaran secara tepat.",
            "Simpan bukti pembayaran hingga status berubah menjadi Dibayar.",
        ],
    },
    {
        "code": "Transfer BRI",
        "tripay_code": "BRIVA",
        "name": "Virtual Account / Transfer BRI",
        "category": "Transfer Bank",
        "fee": 4000,
        "badge": "Bank",
        "account_setting_key": "bank_bri",
        "default_account": "001201009988501 a.n. PT Gamezone Digital Nusantara",
        "instructions": [
            "Buka aplikasi BRImo atau ATM BRI.",
            "Pilih menu BRIVA (gateway) atau Transfer Sesama BRI (manual).",
            "Masukkan nomor tujuan dan konfirmasi nominal tagihan.",
        ],
    },
    {
        "code": "Transfer Mandiri",
        "tripay_code": "MANDIRIVA",
        "name": "Virtual Account / Transfer Mandiri",
        "category": "Transfer Bank",
        "fee": 4000,
        "badge": "Bank",
        "account_setting_key": "bank_mandiri",
        "default_account": "1330099887766 a.n. PT Gamezone Digital Nusantara",
        "instructions": [
            "Buka aplikasi Livin' by Mandiri atau ATM Mandiri.",
            "Pilih menu Bayar / Virtual Account (gateway) atau Transfer Rekening (manual).",
            "Masukkan nomor tujuan dan selesaikan transaksi sesuai total tagihan.",
        ],
    },
]


def get_payment_methods():
    return PAYMENT_METHODS


def get_payment_method_detail(method_code: str, settings_map: dict | None = None):
    settings_map = settings_map or {}
    for item in PAYMENT_METHODS:
        if item["code"] == method_code:
            detail = dict(item)
            setting_key = item.get("account_setting_key")
            detail["account_display"] = settings_map.get(setting_key) or item["default_account"]
            return detail
    return None


class BasePaymentAdapter(ABC):
    @abstractmethod
    def create_payment_session(self, transaction, settings_map: dict) -> dict:
        pass

    @abstractmethod
    def check_payment_status(self, reference: str) -> dict:
        pass

    @abstractmethod
    def get_mode_notice(self) -> str:
        pass


class ManualSimulationPaymentAdapter(BasePaymentAdapter):
    """Mode lokal/semi-otomatis: konfirmasi manual & verifikasi oleh admin."""

    def create_payment_session(self, transaction, settings_map: dict) -> dict:
        detail = get_payment_method_detail(transaction.payment_method, settings_map)
        account_display = detail["account_display"] if detail else "-"
        reference = f"SIM-{datetime.now().strftime('%y%m%d')}-{secrets.token_hex(4).upper()}"
        expired_at = datetime.now() + timedelta(hours=2)

        return {
            "ok": True,
            "mode": "manual_simulation",
            "payment_reference": reference,
            "account_number": account_display,
            "account_name": settings_map.get("site_name", "GAMEZONE TOPUP"),
            "pay_code": None,
            "checkout_url": None,
            "qr_url": None,
            "expired_at": expired_at,
            "gateway_connected": False,
        }

    def check_payment_status(self, reference: str) -> dict:
        return {
            "ok": True,
            "status": "MANUAL",
            "message": "Mode pembayaran manual: status diperbarui setelah diverifikasi oleh admin.",
        }

    def get_mode_notice(self) -> str:
        return (
            "Mode Simulasi & Konfirmasi Manual aktif. Untuk mengaktifkan QRIS dinamis dan "
            "Virtual Account otomatis, atur PAYMENT_PROVIDER=tripay beserta kredensial Tripay di file .env."
        )


class TripayPaymentAdapter(BasePaymentAdapter):
    """Adapter resmi ke Tripay Closed Payment API (Sandbox & Production)."""

    def __init__(self, api_key: str, private_key: str, merchant_code: str, mode: str = "sandbox", base_url: str = "http://127.0.0.1:5000"):
        self.api_key = api_key
        self.private_key = private_key
        self.merchant_code = merchant_code
        self.mode = mode
        self.site_base_url = base_url.rstrip("/")
        self.api_base = (
            "https://tripay.co.id/api"
            if mode == "production"
            else "https://tripay.co.id/api-sandbox"
        )

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"}

    def generate_signature(self, merchant_ref: str, amount: int) -> str:
        raw = f"{self.merchant_code}{merchant_ref}{amount}".encode("utf-8")
        return hmac.new(self.private_key.encode("utf-8"), raw, hashlib.sha256).hexdigest()

    @staticmethod
    def verify_callback_signature(raw_body: bytes, received_signature: str, private_key: str) -> bool:
        if not private_key or not received_signature:
            return False
        expected = hmac.new(private_key.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, received_signature.strip())

    def create_payment_session(self, transaction, settings_map: dict) -> dict:
        if not (self.api_key and self.private_key and self.merchant_code):
            return {
                "ok": False,
                "message": "Kredensial Tripay (TRIPAY_API_KEY, TRIPAY_PRIVATE_KEY, TRIPAY_MERCHANT_CODE) belum lengkap di .env.",
            }

        detail = get_payment_method_detail(transaction.payment_method, settings_map)
        tripay_channel = detail["tripay_code"] if detail else "QRIS"
        amount = int(transaction.total_amount)
        merchant_ref = transaction.invoice_number
        expired_unix = int(time.time()) + (2 * 3600)

        customer_name = (
            transaction.user.full_name
            if transaction.user
            else transaction.buyer_email.split("@")[0]
        )

        payload = {
            "method": tripay_channel,
            "merchant_ref": merchant_ref,
            "amount": amount,
            "customer_name": customer_name,
            "customer_email": transaction.buyer_email,
            "customer_phone": transaction.buyer_whatsapp or "081234567890",
            "order_items": [
                {
                    "sku": (
                        transaction.items[0].product.sku_code
                        if transaction.items and transaction.items[0].product and transaction.items[0].product.sku_code
                        else f"GAME-{transaction.game_id}"
                    ),
                    "name": f"{transaction.game.name} - {transaction.primary_item_name}",
                    "price": amount,
                    "quantity": 1,
                }
            ],
            "callback_url": f"{self.site_base_url}/webhook/tripay",
            "return_url": f"{self.site_base_url}/transaksi/{merchant_ref}",
            "expired_time": expired_unix,
            "signature": self.generate_signature(merchant_ref, amount),
        }

        try:
            resp = requests.post(
                f"{self.api_base}/transaction/create",
                headers=self._headers(),
                json=payload,
                timeout=15,
            )
            body = resp.json()
        except (requests.RequestException, ValueError) as exc:
            return {
                "ok": False,
                "message": f"Gagal terhubung ke server Tripay: {exc}",
            }

        if not body.get("success"):
            return {
                "ok": False,
                "message": body.get("message") or "Tripay menolak pembuatan tagihan pembayaran.",
            }

        data = body.get("data") or {}
        exp_ts = data.get("expired_time") or expired_unix
        expired_at = datetime.fromtimestamp(exp_ts)

        return {
            "ok": True,
            "mode": "tripay",
            "payment_reference": data.get("reference") or merchant_ref,
            "account_number": data.get("pay_code") or data.get("payment_name") or tripay_channel,
            "account_name": data.get("payment_name") or settings_map.get("site_name", "GAMEZONE TOPUP"),
            "pay_code": data.get("pay_code"),
            "checkout_url": data.get("checkout_url"),
            "qr_url": data.get("qr_url"),
            "expired_at": expired_at,
            "gateway_connected": True,
        }

    def check_payment_status(self, reference: str) -> dict:
        if not self.api_key or not reference:
            return {"ok": False, "message": "Referensi pembayaran atau API key Tripay tidak tersedia."}

        try:
            resp = requests.get(
                f"{self.api_base}/transaction/detail",
                headers=self._headers(),
                params={"reference": reference},
                timeout=12,
            )
            body = resp.json()
        except (requests.RequestException, ValueError) as exc:
            return {"ok": False, "message": f"Gagal mengecek status ke Tripay: {exc}"}

        if not body.get("success"):
            return {"ok": False, "message": body.get("message") or "Transaksi tidak ditemukan di Tripay."}

        data = body.get("data") or {}
        return {
            "ok": True,
            "status": (data.get("status") or "UNPAID").upper(),
            "reference": data.get("reference"),
            "amount": data.get("amount"),
            "message": f"Status di Tripay: {data.get('status')}",
        }

    def get_mode_notice(self) -> str:
        env_label = "PRODUCTION (Transaksi Nyata)" if self.mode == "production" else "SANDBOX (Uji Coba)"
        return (
            f"Terhubung ke Payment Gateway Tripay — Mode {env_label}. "
            "Pembayaran terverifikasi otomatis oleh sistem segera setelah dana diterima."
        )


class PaymentService:
    """Facade utama pemilihan adapter payment gateway berdasarkan konfigurasi .env."""

    def __init__(self, adapter: BasePaymentAdapter | None = None):
        if adapter is not None:
            self.adapter = adapter
            return

        provider = current_app.config.get("PAYMENT_PROVIDER", "manual")
        if provider == "tripay":
            self.adapter = TripayPaymentAdapter(
                api_key=current_app.config.get("TRIPAY_API_KEY", ""),
                private_key=current_app.config.get("TRIPAY_PRIVATE_KEY", ""),
                merchant_code=current_app.config.get("TRIPAY_MERCHANT_CODE", ""),
                mode=current_app.config.get("TRIPAY_MODE", "sandbox"),
                base_url=current_app.config.get("BASE_URL", "http://127.0.0.1:5000"),
            )
        else:
            self.adapter = ManualSimulationPaymentAdapter()

    def initialize_payment(self, transaction, settings_map: dict) -> dict:
        return self.adapter.create_payment_session(transaction, settings_map)

    def check_status(self, reference: str) -> dict:
        return self.adapter.check_payment_status(reference)

    def notice(self) -> str:
        return self.adapter.get_mode_notice()