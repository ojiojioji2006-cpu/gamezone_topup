import re
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from sqlalchemy import func
from models import db, Transaction, Voucher, Notification, Game
from utils.helpers import login_required, get_current_user, create_notification

user_bp = Blueprint("user", __name__, url_prefix="/dashboard")


@user_bp.route("/")
@login_required
def dashboard():
    user = get_current_user()
    base_query = Transaction.query.filter_by(user_id=user.id)

    total_transactions = base_query.count()
    success_transactions = base_query.filter_by(payment_status="Berhasil").count()
    total_spent = (
        db.session.query(func.coalesce(func.sum(Transaction.total_amount), 0))
        .filter(
            Transaction.user_id == user.id,
            Transaction.payment_status.in_(["Dibayar", "Diproses", "Berhasil"]),
        )
        .scalar()
    )
    recent_transactions = base_query.order_by(Transaction.created_at.desc()).limit(6).all()

    return render_template(
        "dashboard.html",
        active_section="overview",
        total_transactions=total_transactions,
        success_transactions=success_transactions,
        total_spent=total_spent,
        recent_transactions=recent_transactions,
    )


@user_bp.route("/profil", methods=["GET", "POST"])
@login_required
def profile():
    user = get_current_user()

    if request.method == "POST":
        form_type = request.form.get("form_type", "update_profile")

        if form_type == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            whatsapp = request.form.get("whatsapp", "").strip()

            if len(full_name) < 3:
                flash("Nama lengkap minimal 3 karakter.", "danger")
            elif whatsapp and not re.match(r"^[0-9+\-\s]{8,20}$", whatsapp):
                flash("Format nomor WhatsApp tidak valid.", "danger")
            else:
                user.full_name = full_name
                user.whatsapp = whatsapp
                db.session.commit()
                flash("Profil berhasil diperbarui.", "success")
                return redirect(url_for("user.profile"))

        elif form_type == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not user.check_password(current_pw):
                flash("Password saat ini tidak sesuai.", "danger")
            elif len(new_pw) < 8:
                flash("Password baru minimal 8 karakter.", "danger")
            elif new_pw != confirm_pw:
                flash("Konfirmasi password baru tidak cocok.", "danger")
            else:
                user.set_password(new_pw)
                create_notification(
                    user.id,
                    "Password Diperbarui",
                    "Password akun Anda baru saja diubah. Jika bukan Anda, segera hubungi CS.",
                    "warning",
                )
                db.session.commit()
                flash("Password berhasil diubah.", "success")
                return redirect(url_for("user.profile"))

    return render_template("profile.html", user=user)


@user_bp.route("/riwayat")
@login_required
def history():
    user = get_current_user()
    status_filter = request.args.get("status", "").strip()
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Transaction.query.filter_by(user_id=user.id)

    if status_filter:
        query = query.filter(Transaction.payment_status == status_filter)

    if q:
        query = query.join(Game).filter(
            (Transaction.invoice_number.ilike(f"%{q}%"))
            | (Game.name.ilike(f"%{q}%"))
            | (Transaction.game_user_id.ilike(f"%{q}%"))
        )

    pagination = query.order_by(Transaction.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )

    return render_template(
        "history.html",
        transactions=pagination.items,
        pagination=pagination,
        status_filter=status_filter,
        q=q,
    )


@user_bp.route("/voucher")
@login_required
def vouchers():
    now = datetime.now()
    active_vouchers = (
        Voucher.query.filter(Voucher.is_active.is_(True), Voucher.end_date >= now)
        .order_by(Voucher.end_date.asc())
        .all()
    )
    return render_template(
        "dashboard.html",
        active_section="vouchers",
        active_vouchers=active_vouchers,
    )


@user_bp.route("/notifikasi")
@login_required
def notifications():
    user = get_current_user()
    notif_list = (
        Notification.query.filter_by(user_id=user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return render_template(
        "dashboard.html",
        active_section="notifications",
        notifications=notif_list,
    )


@user_bp.route("/notifikasi/baca-semua", methods=["POST"])
@login_required
def mark_notifications_read():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("Semua notifikasi ditandai sudah dibaca.", "success")
    return redirect(url_for("user.notifications"))