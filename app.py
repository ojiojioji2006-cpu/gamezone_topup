import os
from datetime import datetime
from flask import Flask, render_template, session, send_from_directory, abort, jsonify
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from models import db, User, Notification, Setting

csrf = CSRFProtect()


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Aktifkan SQLite foreign key constraints khusus jika koneksi memakai SQLite."""
    if "sqlite" in dbapi_connection.__class__.__module__:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Dukungan reverse proxy (Nginx / Cloudflare Tunnel) agar HTTPS & IP asli terbaca benar
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Pastikan folder instance dan uploads tersedia
    os.makedirs(app.config["INSTANCE_DIR"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_GAMES_FOLDER"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_BANNERS_FOLDER"], exist_ok=True)

    # Inisialisasi ekstensi
    db.init_app(app)
    csrf.init_app(app)

    # Registrasi Blueprints (masing-masing tepat 1 kali)
    from routes.main import main_bp
    from routes.auth import auth_bp
    from routes.games import games_bp
    from routes.checkout import checkout_bp
    from routes.transactions import transactions_bp
    from routes.user import user_bp
    from routes.support import support_bp
    from routes.admin import admin_bp
    from routes.webhooks import webhooks_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(games_bp)
    app.register_blueprint(checkout_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(support_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(webhooks_bp)

    # Webhook eksternal memakai verifikasi signature HMAC, bukan CSRF cookie browser
    csrf.exempt(webhooks_bp)

    # Health check endpoint untuk monitoring VPS / uptime monitor
    @app.route("/health")
    def health_check():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ok", "database": "connected"}), 200
        except Exception as exc:
            return jsonify({"status": "error", "detail": str(exc)}), 500

    # Route untuk menyajikan file upload dengan aman
    @app.route("/uploads/<path:subfolder>/<path:filename>")
    def uploaded_file(subfolder, filename):
        if subfolder not in ("games", "banners"):
            abort(404)
        directory = os.path.join(app.config["UPLOAD_FOLDER"], subfolder)
        return send_from_directory(directory, filename)

    # Custom Jinja2 Filters
    @app.template_filter("rupiah")
    def format_rupiah(value):
        try:
            amount = int(round(float(value or 0)))
            return f"Rp {amount:,}".replace(",", ".")
        except (TypeError, ValueError):
            return "Rp 0"

    @app.template_filter("date_id")
    def format_date_id(dt, with_time=True):
        if not dt:
            return "-"
        bulan = [
            "", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
            "Jul", "Agu", "Sep", "Okt", "Nov", "Des"
        ]
        if isinstance(dt, str):
            try:
                dt = datetime.fromisoformat(dt)
            except ValueError:
                return dt
        tanggal = f"{dt.day:02d} {bulan[dt.month]} {dt.year}"
        if with_time:
            return f"{tanggal}, {dt.strftime('%H:%M')} WIB"
        return tanggal

    @app.template_filter("status_class")
    def status_badge_class(status):
        mapping = {
            "Berhasil": "badge-success",
            "Terkirim": "badge-success",
            "Dibayar": "badge-info",
            "Diproses": "badge-info",
            "Sedang Diproses": "badge-info",
            "Antrian Proses": "badge-info",
            "Menunggu Pembayaran": "badge-warning",
            "Menunggu Konfirmasi": "badge-purple",
            "Menunggu Verifikasi": "badge-purple",
            "Gagal": "badge-danger",
            "Kedaluwarsa": "badge-secondary",
            "Dibatalkan": "badge-secondary",
            "Selesai": "badge-success",
            "Baru": "badge-warning",
        }
        return mapping.get(status, "badge-secondary")

    # Context Processor Global untuk semua template
    @app.context_processor
    def inject_global_context():
        current_user = None
        unread_notif_count = 0
        user_id = session.get("user_id")
        if user_id:
            current_user = db.session.get(User, user_id)
            if current_user and not current_user.is_active:
                session.clear()
                current_user = None
            elif current_user:
                unread_notif_count = Notification.query.filter_by(
                    user_id=current_user.id, is_read=False
                ).count()

        settings_rows = Setting.query.all()
        site_settings = {row.key: row.value for row in settings_rows}
        defaults = {
            "site_name": "GAMEZONE TOPUP",
            "site_tagline": "Top Up All Game Lebih Mudah, Cepat & Aman",
            "contact_whatsapp": "6281234567890",
            "contact_email": "support@gamezonetopup.id",
            "promo_banner_title": "TOP UP ALL GAME LEBIH MUDAH, CEPAT & AMAN",
            "promo_banner_subtitle": "Diskon hingga 50% dengan kode voucher spesial hari ini.",
            "promo_banner_badge": "Diskon hingga 50%",
            "payment_info_note": "Pembayaran saat ini menggunakan mode simulasi & verifikasi manual admin.",
            "bank_bca": "1234567890 a.n. PT Gamezone Digital Nusantara",
            "bank_bri": "001201009988501 a.n. PT Gamezone Digital Nusantara",
            "bank_mandiri": "1330099887766 a.n. PT Gamezone Digital Nusantara",
            "ewallet_number": "0812-3456-7890 a.n. GAMEZONE TOPUP",
        }
        for key, default_val in defaults.items():
            site_settings.setdefault(key, default_val)

        return {
            "current_user": current_user,
            "unread_notif_count": unread_notif_count,
            "site_settings": site_settings,
            "now_year": datetime.now().year,
        }

    # Error Handlers
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug_mode)