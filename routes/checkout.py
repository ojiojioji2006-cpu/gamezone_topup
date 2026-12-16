import re
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from models import (
    db,
    Game,
    Product,
    Voucher,
    VoucherUsage,
    Transaction,
    TransactionItem,
    Payment,
)
from services.payment_service import (
    PaymentService,
    get_payment_methods,
    get_payment_method_detail,
)
from services.nickname_service import NicknameService
from services.notification_service import NotificationService
from routes.webhooks import apply_paid_transition
from utils.helpers import (
    get_current_user,
    generate_invoice_number,
    create_notification,
    get_settings_dict,
)

checkout_bp = Blueprint("checkout", __name__)
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _evaluate_voucher(code: str, subtotal: int):
    code = (code or "").strip().upper()
    if not code:
        return None, 0, None

    voucher = Voucher.query.filter(Voucher.code.ilike(code)).first()
    if not voucher:
        return None, 0, "Kode voucher tidak ditemukan."

    is_valid, discount, msg = voucher.calculate_discount(subtotal)
    if not is_valid:
        return None, 0, msg

    return voucher, discount, msg


@checkout_bp.route("/api/check-nickname", methods=["POST"])
def check_nickname_api():
    data = request.get_json(silent=True) or {}
    game_id = data.get("game_id")
    user_id = (data.get("game_user_id") or "").strip()
    server_id = (data.get("game_server_id") or "").strip()

    if not game_id:
        return jsonify({"found": False, "message": "Game tidak valid."}), 400

    game = Game.query.filter_by(id=game_id, is_active=True).first()
    if not game:
        return jsonify({"found": False, "message": "Game tidak ditemukan."}), 404

    if not user_id:
        return jsonify({"found": False, "message": f"{game.user_id_label} wajib diisi."}), 400

    if game.requires_server_id and not server_id:
        return jsonify({"found": False, "message": f"{game.server_label} wajib diisi."}), 400

    result = NicknameService().check(game.slug, user_id, server_id)
    return jsonify(result)


@checkout_bp.route("/api/validate-voucher", methods=["POST"])
def validate_voucher_api():
    data = request.get_json(silent=True) or {}
    code = (data.get("voucher_code") or "").strip().upper()
    product_id = data.get("product_id")

    if not product_id:
        return jsonify({"valid": False, "message": "Pilih produk nominal terlebih dahulu."}), 400

    product = Product.query.filter_by(id=product_id, is_active=True).first()
    if not product:
        return jsonify({"valid": False, "message": "Produk tidak ditemukan atau tidak aktif."}), 404

    if not code:
        return jsonify(
            {
                "valid": False,
                "discount": 0,
                "subtotal": product.price,
                "total": product.price,
                "message": "Masukkan kode voucher terlebih dahulu.",
            }
        ), 400

    voucher, discount, msg = _evaluate_voucher(code, product.price)
    if not voucher:
        return jsonify(
            {
                "valid": False,
                "discount": 0,
                "subtotal": product.price,
                "total": product.price,
                "message": msg,
            }
        ), 200

    return jsonify(
        {
            "valid": True,
            "code": voucher.code,
            "title": voucher.title,
            "discount": discount,
            "subtotal": product.price,
            "total": max(0, product.price - discount),
            "message": msg,
        }
    )


@checkout_bp.route("/checkout", methods=["GET", "POST"])
def checkout_page():
    current_user = get_current_user()
    payment_methods = get_payment_methods()
    settings_map = get_settings_dict()

    action = request.form.get("action", "preview") if request.method == "POST" else "preview"
    source = request.form if request.method == "POST" else request.args

    game_id = source.get("game_id", type=int)
    product_id = source.get("product_id", type=int)
    game_user_id = (source.get("game_user_id") or "").strip()
    game_server_id = (source.get("game_server_id") or "").strip()
    game_nickname = (source.get("game_nickname") or "").strip()[:120]
    voucher_code = (source.get("voucher_code") or "").strip().upper()
    selected_method = (source.get("payment_method") or "QRIS").strip()
    buyer_email = (
        source.get("buyer_email") or (current_user.email if current_user else "")
    ).strip()
    buyer_whatsapp = (
        source.get("buyer_whatsapp") or (current_user.whatsapp if current_user else "")
    ).strip()

    if not game_id or not product_id:
        flash("Silakan pilih game dan nominal produk terlebih dahulu.", "warning")
        return redirect(url_for("games.catalog"))

    game = Game.query.filter_by(id=game_id, is_active=True).first()
    product = Product.query.filter_by(id=product_id, game_id=game_id, is_active=True).first()
    if not game or not product:
        flash("Game atau produk yang dipilih tidak tersedia.", "danger")
        return redirect(url_for("games.catalog"))

    if not game_user_id:
        flash(f"{game.user_id_label} wajib diisi.", "danger")
        return redirect(url_for("games.detail", slug=game.slug))

    if game.requires_server_id and not game_server_id:
        flash(f"{game.server_label} wajib diisi untuk game {game.name}.", "danger")
        return redirect(url_for("games.detail", slug=game.slug))

    if not game_nickname:
        nick_res = NicknameService().check(game.slug, game_user_id, game_server_id)
        if nick_res.get("found"):
            game_nickname = nick_res.get("nickname") or ""

    subtotal = product.price
    voucher_obj, discount_amount, voucher_message = _evaluate_voucher(voucher_code, subtotal)
    voucher_applied = voucher_obj is not None
    if voucher_code and not voucher_applied and action == "preview":
        flash(voucher_message, "warning")

    method_detail = get_payment_method_detail(selected_method, settings_map)
    if not method_detail:
        method_detail = get_payment_method_detail("QRIS", settings_map)
        selected_method = "QRIS"

    admin_fee = method_detail["fee"]
    total_amount = max(0, subtotal - discount_amount + admin_fee)

    if request.method == "POST" and action == "create_order":
        agree = request.form.get("agree") == "on"
        errors = []

        if not EMAIL_REGEX.match(buyer_email):
            errors.append("Alamat email pembeli wajib diisi dengan format yang benar.")
        if not agree:
            errors.append("Anda wajib mencentang persetujuan pesanan sebelum melanjutkan.")
        if voucher_code and not voucher_applied:
            errors.append(voucher_message or "Kode voucher tidak valid.")
        if not get_payment_method_detail(selected_method, settings_map):
            errors.append("Metode pembayaran tidak valid.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "checkout.html",
                game=game,
                product=product,
                game_user_id=game_user_id,
                game_server_id=game_server_id,
                game_nickname=game_nickname,
                voucher_code=voucher_code,
                voucher_obj=voucher_obj,
                voucher_message=voucher_message,
                subtotal=subtotal,
                discount_amount=discount_amount,
                admin_fee=admin_fee,
                total_amount=total_amount,
                payment_methods=payment_methods,
                selected_method=selected_method,
                buyer_email=buyer_email,
                buyer_whatsapp=buyer_whatsapp,
            )

        invoice_number = generate_invoice_number()
        while Transaction.query.filter_by(invoice_number=invoice_number).first():
            invoice_number = generate_invoice_number()

        tx = Transaction(
            invoice_number=invoice_number,
            user_id=current_user.id if current_user else None,
            buyer_email=buyer_email,
            buyer_whatsapp=buyer_whatsapp,
            game_id=game.id,
            game_user_id=game_user_id,
            game_server_id=game_server_id or None,
            game_nickname=game_nickname or None,
            voucher_id=voucher_obj.id if voucher_obj else None,
            voucher_code=voucher_obj.code if voucher_obj else None,
            subtotal=subtotal,
            discount_amount=discount_amount,
            admin_fee=admin_fee,
            total_amount=total_amount,
            payment_method=selected_method,
            payment_status="Menunggu Pembayaran",
            delivery_status="Menunggu Pembayaran",
        )
        db.session.add(tx)
        db.session.flush()

        tx_item = TransactionItem(
            transaction_id=tx.id,
            product_id=product.id,
            product_name=product.name,
            nominal=product.nominal,
            quantity=1,
            unit_price=product.price,
            subtotal=product.price,
        )
        db.session.add(tx_item)

        payment_service = PaymentService()
        pay_session = payment_service.initialize_payment(tx, settings_map)
        if not pay_session.get("ok", True):
            db.session.rollback()
            flash(pay_session.get("message") or "Gagal membuat tagihan pembayaran.", "danger")
            return redirect(url_for("games.detail", slug=game.slug))

        tx.expired_at = pay_session["expired_at"]

        payment_record = Payment(
            transaction_id=tx.id,
            gateway_name=pay_session.get("mode", "manual_simulation"),
            payment_method=selected_method,
            payment_reference=pay_session["payment_reference"],
            account_number=pay_session["account_number"],
            account_name=pay_session["account_name"],
            pay_code=pay_session.get("pay_code"),
            checkout_url=pay_session.get("checkout_url"),
            qr_url=pay_session.get("qr_url"),
            amount=total_amount,
            status="Menunggu Pembayaran",
        )
        db.session.add(payment_record)

        if voucher_obj and discount_amount > 0:
            voucher_obj.used_count += 1
            usage = VoucherUsage(
                voucher_id=voucher_obj.id,
                user_id=current_user.id if current_user else None,
                transaction_id=tx.id,
                discount_applied=discount_amount,
            )
            db.session.add(usage)

        if current_user:
            create_notification(
                current_user.id,
                f"Pesanan Dibuat ({invoice_number})",
                f"Pesanan {game.name} - {product.name} menunggu pembayaran melalui {selected_method}.",
                "info",
            )

        db.session.commit()
        NotificationService().notify_order_created(tx)
        flash(f"Pesanan {invoice_number} berhasil dibuat! Silakan selesaikan pembayaran.", "success")
        return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))

    return render_template(
        "checkout.html",
        game=game,
        product=product,
        game_user_id=game_user_id,
        game_server_id=game_server_id,
        game_nickname=game_nickname,
        voucher_code=voucher_code,
        voucher_obj=voucher_obj,
        voucher_message=voucher_message,
        subtotal=subtotal,
        discount_amount=discount_amount,
        admin_fee=admin_fee,
        total_amount=total_amount,
        payment_methods=payment_methods,
        selected_method=selected_method,
        buyer_email=buyer_email,
        buyer_whatsapp=buyer_whatsapp,
    )


@checkout_bp.route("/payment/<invoice_number>")
def payment_page(invoice_number):
    tx = Transaction.query.filter_by(invoice_number=invoice_number).first_or_404()
    settings_map = get_settings_dict()

    if (
        tx.payment_status == "Menunggu Pembayaran"
        and tx.expired_at
        and datetime.now() > tx.expired_at
    ):
        tx.payment_status = "Kedaluwarsa"
        tx.delivery_status = "Dibatalkan"
        if tx.payment:
            tx.payment.status = "Kedaluwarsa"
        db.session.commit()

    method_detail = get_payment_method_detail(tx.payment_method, settings_map)
    payment_methods = get_payment_methods()
    payment_notice = PaymentService().notice()

    remaining_seconds = 0
    if tx.expired_at and tx.payment_status == "Menunggu Pembayaran":
        diff = int((tx.expired_at - datetime.now()).total_seconds())
        remaining_seconds = max(0, diff)

    return render_template(
        "payment.html",
        tx=tx,
        method_detail=method_detail,
        payment_methods=payment_methods,
        payment_notice=payment_notice,
        remaining_seconds=remaining_seconds,
    )


@checkout_bp.route("/payment/<invoice_number>/change-method", methods=["POST"])
def change_payment_method(invoice_number):
    tx = Transaction.query.filter_by(invoice_number=invoice_number).first_or_404()
    if tx.payment_status != "Menunggu Pembayaran":
        flash("Metode pembayaran tidak dapat diubah untuk status transaksi saat ini.", "warning")
        return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))

    new_method = request.form.get("payment_method", "").strip()
    settings_map = get_settings_dict()
    detail = get_payment_method_detail(new_method, settings_map)
    if not detail:
        flash("Metode pembayaran tidak valid.", "danger")
        return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))

    tx.payment_method = new_method
    tx.admin_fee = detail["fee"]
    tx.total_amount = max(0, tx.subtotal - tx.discount_amount + tx.admin_fee)
    if tx.payment:
        tx.payment.payment_method = new_method
        tx.payment.account_number = detail["account_display"]
        tx.payment.amount = tx.total_amount

    db.session.commit()
    flash(f"Metode pembayaran diubah ke {new_method}.", "success")
    return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))


@checkout_bp.route("/payment/<invoice_number>/confirm", methods=["POST"])
def confirm_payment(invoice_number):
    tx = Transaction.query.filter_by(invoice_number=invoice_number).first_or_404()

    if tx.payment_status != "Menunggu Pembayaran":
        flash("Konfirmasi hanya tersedia untuk transaksi yang masih Menunggu Pembayaran.", "warning")
        return redirect(url_for("transactions.detail", invoice_number=invoice_number))

    payer_note = request.form.get("payer_note", "").strip()[:250]

    tx.payment_status = "Menunggu Konfirmasi"
    tx.delivery_status = "Menunggu Verifikasi"
    if tx.payment:
        tx.payment.status = "Menunggu Konfirmasi"
        tx.payment.payer_note = payer_note or "Konfirmasi simulasi pembayaran oleh pengguna."
        tx.payment.confirmed_at = datetime.now()

    if tx.user_id:
        create_notification(
            tx.user_id,
            f"Konfirmasi Pembayaran Diterima ({tx.invoice_number})",
            "Konfirmasi pembayaran Anda tercatat dan kini menunggu verifikasi admin sebelum pesanan diproses.",
            "info",
        )

    db.session.commit()
    flash(
        "Konfirmasi simulasi pembayaran diterima! Status berubah menjadi Menunggu Konfirmasi hingga diverifikasi admin.",
        "success",
    )
    return redirect(url_for("transactions.detail", invoice_number=tx.invoice_number))


@checkout_bp.route("/payment/<invoice_number>/check-status", methods=["POST"])
def check_payment_status(invoice_number):
    tx = Transaction.query.filter_by(invoice_number=invoice_number).first_or_404()

    if not tx.payment or tx.payment.gateway_name != "tripay":
        flash("Status transaksi telah diperbarui dari database.", "info")
        return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))

    result = PaymentService().check_status(tx.payment.payment_reference)
    if not result.get("ok"):
        flash(result.get("message") or "Gagal mengecek status pembayaran.", "warning")
        return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))

    gw_status = result.get("status", "")
    if gw_status == "PAID":
        apply_paid_transition(tx, source_label="Tripay Status Check")
        flash("Pembayaran terkonfirmasi LUNAS! Pesanan Anda sedang diproses.", "success")
        return redirect(url_for("transactions.detail", invoice_number=invoice_number))
    elif gw_status == "EXPIRED":
        tx.payment_status = "Kedaluwarsa"
        tx.delivery_status = "Dibatalkan"
        tx.payment.status = "Kedaluwarsa"
        db.session.commit()
        flash("Batas waktu pembayaran telah habis (Kedaluwarsa).", "warning")
    elif gw_status in ("FAILED", "REFUND"):
        tx.payment_status = "Gagal"
        tx.delivery_status = "Dibatalkan"
        tx.payment.status = "Gagal"
        db.session.commit()
        flash("Transaksi pembayaran gagal.", "danger")
    else:
        flash("Pembayaran belum diterima oleh Tripay. Silakan selesaikan pembayaran terlebih dahulu.", "info")

    return redirect(url_for("checkout.payment_page", invoice_number=invoice_number))