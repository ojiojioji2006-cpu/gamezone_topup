import re
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db, User
from utils.helpers import get_current_user, create_notification

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user():
        return redirect(url_for("user.dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        if not identifier or not password:
            flash("Email/username dan password wajib diisi.", "danger")
            return render_template("login.html", identifier=identifier)

        user = User.query.filter(
            (User.email.ilike(identifier)) | (User.username.ilike(identifier))
        ).first()

        if not user or not user.check_password(password):
            flash("Email/username atau password salah.", "danger")
            return render_template("login.html", identifier=identifier)

        if not user.is_active:
            flash("Akun Anda sedang dinonaktifkan. Hubungi Customer Service.", "danger")
            return render_template("login.html", identifier=identifier)

        session.clear()
        session["user_id"] = user.id
        session["user_role"] = user.role
        session.permanent = remember

        flash(f"Selamat datang kembali, {user.full_name}!", "success")

        next_url = request.args.get("next") or request.form.get("next")
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)

        if user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("user.dashboard"))

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_user():
        return redirect(url_for("user.dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        whatsapp = request.form.get("whatsapp", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        agree = request.form.get("agree") == "on"

        form_data = {
            "full_name": full_name,
            "username": username,
            "email": email,
            "whatsapp": whatsapp,
        }

        errors = []
        if len(full_name) < 3:
            errors.append("Nama lengkap minimal 3 karakter.")
        if not USERNAME_REGEX.match(username):
            errors.append("Username harus 3-40 karakter (huruf, angka, titik, garis bawah, atau strip).")
        if not EMAIL_REGEX.match(email):
            errors.append("Format email tidak valid.")
        if whatsapp and not re.match(r"^[0-9+\-\s]{8,20}$", whatsapp):
            errors.append("Nomor WhatsApp tidak valid.")
        if len(password) < 8:
            errors.append("Password minimal 8 karakter.")
        if password != confirm_password:
            errors.append("Konfirmasi password tidak cocok.")
        if not agree:
            errors.append("Anda harus menyetujui Syarat & Ketentuan terlebih dahulu.")

        if not errors:
            if User.query.filter(User.email.ilike(email)).first():
                errors.append("Email sudah terdaftar. Silakan gunakan email lain.")
            if User.query.filter(User.username.ilike(username)).first():
                errors.append("Username sudah digunakan. Silakan pilih username lain.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        new_user = User(
            full_name=full_name,
            username=username,
            email=email,
            whatsapp=whatsapp,
            role="user",
            is_active=True,
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.flush()

        create_notification(
            new_user.id,
            "Selamat Datang di GAMEZONE TOPUP!",
            "Akun Anda berhasil dibuat. Nikmati kemudahan top-up game favorit dan cek menu Promo untuk klaim voucher diskon.",
            "success",
        )
        db.session.commit()

        session.clear()
        session["user_id"] = new_user.id
        session["user_role"] = new_user.role
        flash("Pendaftaran berhasil! Selamat datang di GAMEZONE TOPUP.", "success")
        return redirect(url_for("user.dashboard"))

    return render_template("register.html", form_data={})


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Anda berhasil keluar dari akun.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/lupa-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        if not email or not EMAIL_REGEX.match(email):
            flash("Masukkan alamat email yang valid.", "danger")
        else:
            flash(
                "Permintaan reset password telah dicatat. Karena layanan email SMTP belum terhubung pada versi lokal, silakan hubungi Customer Service untuk bantuan pemulihan akun.",
                "info",
            )
            return redirect(url_for("auth.login"))
    return render_template("login.html", show_forgot=True)