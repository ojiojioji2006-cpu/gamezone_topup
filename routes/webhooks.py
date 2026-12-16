from datetime import datetime
from flask import Blueprint, request, jsonify, current_app

from models import db, Transaction
from services.payment_service import TripayPaymentAdapter
from services.supplier_service import SupplierService, DigiflazzSupplierAdapter
from services.notification_service import NotificationService
from utils.helpers import create_notification

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/webhook")


def apply_paid_transition(tx: Transaction, source_label: str = "Tripay Webhook") -> dict:
    """
    Transisi atomik & idempoten saat pembayaran sah diterima.
    Mencegah double-order apabila webhook masuk lebih dari 1 kali.
    """
    if tx.payment_status in ("Dibayar", "Diproses", "Berhasil"):
        return {"already_processed": True, "message": "Transaksi sudah pernah diproses sebelumnya."}

    now = datetime.now()
    tx.payment_status = "Dibayar"
    tx.delivery_status = "Antrian Proses"

    if tx.payment:
        tx.payment.status = "Dibayar"
        tx.payment.verified_at = now
        tx.payment.payer_note = f"Terverifikasi otomatis via {source_label}."

    if tx.user_id:
        create_notification(
            tx.user_id,
            f"Pembayaran Diterima ({tx.invoice_number})",
            f"Pembayaran sebesar Rp {tx.total_amount:,}".replace(",", ".")
            + " telah terverifikasi otomatis. Pesanan sedang diteruskan ke proses pengiriman.",
            "success",
        )

    db.session.commit()
    NotificationService().notify_payment_paid(tx)

    # Teruskan ke Supplier Service (Manual antrean atau Auto-Dispatch Digiflazz)
    dispatch_result = SupplierService().queue_fulfillment(tx)
    return {"already_processed": False, "dispatch": dispatch_result}


@webhooks_bp.route("/tripay", methods=["POST"])
def tripay_callback():
    callback_event = request.headers.get("X-Callback-Event", "")
    callback_signature = request.headers.get("X-Callback-Signature", "")
    raw_body = request.get_data()

    private_key = current_app.config.get("TRIPAY_PRIVATE_KEY", "")
    if not TripayPaymentAdapter.verify_callback_signature(raw_body, callback_signature, private_key):
        return jsonify({"success": False, "message": "Invalid callback signature"}), 403

    if callback_event and callback_event != "payment_status":
        return jsonify({"success": False, "message": "Unsupported callback event"}), 400

    payload = request.get_json(silent=True) or {}
    merchant_ref = (payload.get("merchant_ref") or "").strip()
    gateway_status = (payload.get("status") or "").strip().upper()
    is_closed = payload.get("is_closed_payment", 1)

    if not merchant_ref:
        return jsonify({"success": False, "message": "Missing merchant_ref"}), 400

    tx = (
        Transaction.query.filter_by(invoice_number=merchant_ref)
        .with_for_update()
        .first()
    )
    if not tx:
        return jsonify({"success": False, "message": "Invoice not found"}), 404

    if int(is_closed) != 1:
        return jsonify({"success": True, "message": "Ignored non-closed payment"})

    if gateway_status == "PAID":
        result = apply_paid_transition(tx, source_label="Tripay Webhook")
        return jsonify({"success": True, "data": result})

    if gateway_status == "EXPIRED":
        if tx.payment_status == "Menunggu Pembayaran":
            tx.payment_status = "Kedaluwarsa"
            tx.delivery_status = "Dibatalkan"
            if tx.payment:
                tx.payment.status = "Kedaluwarsa"
            db.session.commit()
        return jsonify({"success": True, "message": "Transaction marked as expired"})

    if gateway_status in ("FAILED", "REFUND"):
        if tx.payment_status not in ("Berhasil",):
            tx.payment_status = "Gagal"
            tx.delivery_status = "Dibatalkan"
            if tx.payment:
                tx.payment.status = "Gagal"
            db.session.commit()
        return jsonify({"success": True, "message": f"Transaction marked as {gateway_status}"})

    return jsonify({"success": True, "message": f"Status '{gateway_status}' acknowledged"})


@webhooks_bp.route("/digiflazz", methods=["POST"])
def digiflazz_callback():
    """Menerima update otomatis status pengiriman (Sukses / Pending / Gagal + SN) dari Digiflazz."""
    raw_body = request.get_data()
    event_name = (request.headers.get("X-Digiflazz-Event") or "").strip().lower()
    sig_header = request.headers.get("X-Hub-Signature", "")
    webhook_secret = current_app.config.get("DIGIFLAZZ_WEBHOOK_SECRET", "")

    print(
        "[Webhook Digiflazz]",
        f"event={event_name}",
        f"sig={sig_header}",
        raw_body[:300],
        flush=True,
    )

    if not DigiflazzSupplierAdapter.verify_webhook_signature(raw_body, sig_header, webhook_secret):
        return jsonify({"success": False, "message": "Invalid Digiflazz webhook signature"}), 403

    payload = request.get_json(silent=True) or {}
    data = payload.get("data") or {}

    if event_name == "ping" or "hook_id" in data:
        return jsonify({"success": True, "message": "Pong! Webhook Digiflazz aktif."}), 200

    ref_id = (data.get("ref_id") or "").strip()
    df_status = (data.get("status") or "").strip()
    sn = (data.get("sn") or "").strip() or None
    rc = (data.get("rc") or "").strip()
    message = (data.get("message") or "").strip()
    full_msg = f"[{rc}] {message}" if rc else message

    if not ref_id:
        return jsonify({"success": False, "message": "Missing ref_id"}), 400

    tx = (
        Transaction.query.filter_by(invoice_number=ref_id)
        .with_for_update()
        .first()
    )
    if not tx:
        return jsonify({"success": False, "message": "Transaction not found"}), 404

    result = SupplierService.apply_supplier_result(
        tx,
        supplier_status=df_status,
        sn=sn,
        message=full_msg,
    )
    return jsonify({"success": True, "data": result})