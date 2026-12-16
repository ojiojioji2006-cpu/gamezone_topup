import re
from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, SupportMessage
from utils.helpers import get_current_user
from routes.main import DEFAULT_FAQS

support_bp = Blueprint("support", __name__)
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

SUPPORT_CATEGORIES = [
    "Kendala Pembayaran",
    "Pesanan Belum Masuk",
    "Salah Input User ID / Server",
    "Kendala Kode Voucher",
    "Akun & Keamanan",
    "Pertanyaan Umum",
]


@support_bp.route("/bantuan", methods=["GET", "POST"])
def help_center():
    current_user = get_current_user()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        invoice_number = request.form.get("invoice_number", "").strip().upper()
        category = request.form.get("category", "").strip()
        message = request.form.get("message", "").strip()

        errors = []
        if len(name) < 2:
            errors.append("Nama wajib diisi.")
        if not EMAIL_REGEX.match(email):
            errors.append("Format email tidak valid.")
        if category not in SUPPORT_CATEGORIES:
            errors.append("Pilih kategori masalah yang tersedia.")
        if len(message) < 10:
            errors.append("Pesan minimal 10 karakter agar tim kami dapat membantu dengan jelas.")

        if errors:
            for err in errors:
                flash(err, "danger")
        else:
            msg = SupportMessage(
                user_id=current_user.id if current_user else None,
                name=name,
                email=email,
                invoice_number=invoice_number or None,
                category=category,
                message=message,
                status="Baru",
            )
            db.session.add(msg)
            db.session.commit()
            flash(
                "Pesan bantuan Anda berhasil dikirim! Tim Customer Service akan segera menindaklanjuti.",
                "success",
            )
            return redirect(url_for("support.help_center"))

    return render_template(
        "support.html",
        categories=SUPPORT_CATEGORIES,
        faqs=DEFAULT_FAQS,
    )