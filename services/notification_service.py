import re
import smtplib
import threading
from email.message import EmailMessage

import requests
from flask import current_app


def _format_rupiah(value) -> str:
    try:
        return f"Rp {int(round(float(value or 0))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "Rp 0"


def _normalize_wa_number(phone: str) -> str:
    digits = re.sub(r"[^0-9]", "", phone or "")
    if not digits:
        return ""
    if digits.startswith("0"):
        return "62" + digits[1:]
    if digits.startswith("8"):
        return "62" + digits
    return digits


class NotificationService:
    """
    Pengiriman notifikasi WhatsApp (Fonnte) & Email (SMTP).
    Mengambil konfigurasi sebelum masuk thread agar aman tanpa Flask app context di background.
    """

    def __init__(self):
        cfg = current_app.config
        self.base_url = cfg.get("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
        self.wa_provider = cfg.get("WA_PROVIDER", "none").lower()
        self.fonnte_token = cfg.get("FONNTE_TOKEN", "").strip()
        self.smtp_host = cfg.get("SMTP_HOST", "").strip()
        self.smtp_port = int(cfg.get("SMTP_PORT", 587) or 587)
        self.smtp_user = cfg.get("SMTP_USER", "").strip()
        self.smtp_password = cfg.get("SMTP_PASSWORD", "").strip()
        self.smtp_from = (cfg.get("SMTP_FROM") or self.smtp_user or "noreply@gamezonetopup.id").strip()

    @property
    def wa_enabled(self) -> bool:
        return self.wa_provider == "fonnte" and bool(self.fonnte_token)

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)

    def send_whatsapp_sync(self, phone: str, message: str) -> dict:
        target = _normalize_wa_number(phone)
        if not target:
            return {"ok": False, "message": "Nomor WhatsApp tujuan kosong."}
        if not self.wa_enabled:
            return {
                "ok": False,
                "skipped": True,
                "message": "WhatsApp Gateway belum aktif (atur WA_PROVIDER=fonnte & FONNTE_TOKEN di .env).",
            }

        try:
            resp = requests.post(
                "https://api.fonnte.com/send",
                headers={"Authorization": self.fonnte_token},
                data={"target": target, "message": message, "countryCode": "62"},
                timeout=12,
            )
            body = resp.json()
            if body.get("status"):
                return {"ok": True, "message": f"WhatsApp terkirim ke {target}."}
            return {"ok": False, "message": body.get("reason") or "Fonnte menolak pengiriman pesan."}
        except (requests.RequestException, ValueError) as exc:
            return {"ok": False, "message": f"Error koneksi Fonnte: {exc}"}

    def send_email_sync(self, to_email: str, subject: str, body_text: str) -> dict:
        recipient = (to_email or "").strip()
        if not recipient:
            return {"ok": False, "message": "Alamat email tujuan kosong."}
        if not self.smtp_enabled:
            return {
                "ok": False,
                "skipped": True,
                "message": "Email SMTP belum aktif (atur SMTP_HOST, SMTP_USER, SMTP_PASSWORD di .env).",
            }

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.smtp_from
        msg["To"] = recipient
        msg.set_content(body_text)

        try:
            if self.smtp_port == 465:
                with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=12) as server:
                    server.login(self.smtp_user, self.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=12) as server:
                    server.ehlo()
                    server.starttls()
                    server.login(self.smtp_user, self.smtp_password)
                    server.send_message(msg)
            return {"ok": True, "message": f"Email terkirim ke {recipient}."}
        except Exception as exc:
            return {"ok": False, "message": f"Error SMTP: {exc}"}

    def _dispatch_async(self, phone: str, email: str, subject: str, message: str) -> None:
        if not self.wa_enabled and not self.smtp_enabled:
            return

        def _worker():
            if phone and self.wa_enabled:
                self.send_whatsapp_sync(phone, message)
            if email and self.smtp_enabled:
                self.send_email_sync(email, subject, message)

        threading.Thread(target=_worker, daemon=True).start()

    def notify_order_created(self, tx) -> None:
        pay_link = f"{self.base_url}/payment/{tx.invoice_number}"
        nick_line = f"Nickname : {tx.game_nickname}\n" if tx.game_nickname else ""
        uid_full = f"{tx.game_user_id} ({tx.game_server_id})" if tx.game_server_id else tx.game_user_id

        subject = f"[GAMEZONE TOPUP] Menunggu Pembayaran - {tx.invoice_number}"
        msg = (
            f"*GAMEZONE TOPUP — PESANAN DIBUAT*\n\n"
            f"Invoice  : {tx.invoice_number}\n"
            f"Game     : {tx.game.name}\n"
            f"Produk   : {tx.primary_item_name}\n"
            f"Akun ID  : {uid_full}\n"
            f"{nick_line}"
            f"Metode   : {tx.payment_method}\n"
            f"Total    : {_format_rupiah(tx.total_amount)}\n\n"
            f"Selesaikan pembayaran melalui tautan berikut:\n{pay_link}\n\n"
            f"Terima kasih telah bertransaksi di GAMEZONE TOPUP."
        )
        self._dispatch_async(tx.buyer_whatsapp, tx.buyer_email, subject, msg)

    def notify_payment_paid(self, tx) -> None:
        track_link = f"{self.base_url}/transaksi/{tx.invoice_number}"
        subject = f"[GAMEZONE TOPUP] Pembayaran Diterima - {tx.invoice_number}"
        msg = (
            f"*GAMEZONE TOPUP — PEMBAYARAN TERVERIFIKASI*\n\n"
            f"Invoice : {tx.invoice_number}\n"
            f"Produk  : {tx.game.name} - {tx.primary_item_name}\n"
            f"Total   : {_format_rupiah(tx.total_amount)}\n"
            f"Status  : Pembayaran diterima, pesanan sedang diproses.\n\n"
            f"Pantau status pesanan:\n{track_link}"
        )
        self._dispatch_async(tx.buyer_whatsapp, tx.buyer_email, subject, msg)

    def notify_order_completed(self, tx) -> None:
        track_link = f"{self.base_url}/transaksi/{tx.invoice_number}"
        sn_line = f"SN / Ref : {tx.supplier_sn}\n" if tx.supplier_sn else ""
        uid_full = f"{tx.game_user_id} ({tx.game_server_id})" if tx.game_server_id else tx.game_user_id

        subject = f"[GAMEZONE TOPUP] Top Up Berhasil! - {tx.invoice_number}"
        msg = (
            f"*GAMEZONE TOPUP — TRANSAKSI BERHASIL*\n\n"
            f"Invoice  : {tx.invoice_number}\n"
            f"Game     : {tx.game.name}\n"
            f"Produk   : {tx.primary_item_name}\n"
            f"Akun ID  : {uid_full}\n"
            f"{sn_line}"
            f"Total    : {_format_rupiah(tx.total_amount)}\n"
            f"Status   : BERHASIL / TERKIRIM\n\n"
            f"Detail struk digital:\n{track_link}\n\n"
            f"Terima kasih sudah top up di GAMEZONE TOPUP!"
        )
        self._dispatch_async(tx.buyer_whatsapp, tx.buyer_email, subject, msg)