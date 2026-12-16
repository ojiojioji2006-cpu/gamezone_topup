import os
import re
import secrets
from datetime import datetime
from functools import wraps
from PIL import Image, UnidentifiedImageError
from flask import session, redirect, url_for, flash, abort, request, current_app
from werkzeug.utils import secure_filename

from models import db, User, Notification, Setting


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        session.clear()
        return None
    return user


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("Silakan login terlebih dahulu untuk mengakses halaman tersebut.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view_func(*args, **kwargs)

    return wrapped


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("Silakan login menggunakan akun admin.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        if not user.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def generate_invoice_number() -> str:
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = secrets.token_hex(3).upper()
    return f"INV{date_part}{random_part}"


def slugify(text: str) -> str:
    text = (text or "").strip().lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def allowed_image_file(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]


def save_uploaded_image(file_storage, subfolder: str = "games"):
    """Validasi ekstensi & integritas file gambar menggunakan Pillow sebelum menyimpan."""
    if not file_storage or not file_storage.filename:
        return None, None

    if not allowed_image_file(file_storage.filename):
        return None, "Format file tidak didukung. Gunakan PNG, JPG, JPEG, atau WEBP."

    # Validasi tipe gambar sebenarnya dengan Pillow
    try:
        file_storage.stream.seek(0)
        img = Image.open(file_storage.stream)
        img.verify()
        file_storage.stream.seek(0)
    except (UnidentifiedImageError, OSError):
        return None, "File yang diunggah bukan file gambar yang valid."

    original = secure_filename(file_storage.filename)
    ext = original.rsplit(".", 1)[1].lower()
    new_filename = f"{subfolder}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(4)}.{ext}"

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)
    save_path = os.path.join(target_dir, new_filename)
    file_storage.save(save_path)

    return new_filename, None


def create_notification(user_id: int, title: str, message: str, notif_type: str = "info"):
    if not user_id:
        return
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notif_type=notif_type,
    )
    db.session.add(notif)


def get_settings_dict() -> dict:
    rows = Setting.query.all()
    return {row.key: row.value for row in rows}