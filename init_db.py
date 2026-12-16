"""
Skrip inisialisasi database SQLite GAMEZONE TOPUP dan pembuatan akun Admin secara aman.
Penggunaan:
  1. Membuat tabel database:
       python init_db.py
  2. Membuat akun admin secara interaktif (tanpa menyimpan password plaintext di kode):
       python init_db.py --create-admin
"""

import argparse
import getpass
import re
from sqlalchemy import inspect

from app import create_app
from models import db, User

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def init_database():
    app = create_app()
    with app.app_context():
        db.create_all()
        inspector = inspect(db.engine)
        tables = sorted(inspector.get_table_names())
        print(f"[OK] Database SQLite berhasil diinisialisasi di: {app.config['DB_PATH']}")
        print(f"[OK] Total tabel tersedia ({len(tables)}): {', '.join(tables)}")


def create_admin_interactive():
    app = create_app()
    with app.app_context():
        db.create_all()
        print("=== Pembuatan Akun Admin GAMEZONE TOPUP ===")

        full_name = input("Nama Lengkap Admin : ").strip()
        username = input("Username Admin     : ").strip().lower()
        email = input("Email Admin        : ").strip().lower()
        whatsapp = input("Nomor WhatsApp     : ").strip()

        if len(full_name) < 3:
            print("[ERROR] Nama lengkap minimal 3 karakter.")
            return
        if len(username) < 3:
            print("[ERROR] Username minimal 3 karakter.")
            return
        if not EMAIL_REGEX.match(email):
            print("[ERROR] Format email tidak valid.")
            return

        existing_user = User.query.filter(
            (User.email.ilike(email)) | (User.username.ilike(username))
        ).first()

        password = getpass.getpass("Password Admin (min 8 karakter): ")
        confirm = getpass.getpass("Konfirmasi Password Admin      : ")

        if len(password) < 8:
            print("[ERROR] Password minimal 8 karakter.")
            return
        if password != confirm:
            print("[ERROR] Konfirmasi password tidak cocok.")
            return

        if existing_user:
            print(f"[INFO] Akun '{existing_user.username}' sudah ada. Memperbarui role menjadi admin & memperbarui password.")
            existing_user.full_name = full_name
            existing_user.role = "admin"
            existing_user.is_active = True
            existing_user.set_password(password)
            db.session.commit()
            print(f"[OK] Akun '{existing_user.username}' berhasil dipromosikan menjadi Admin.")
            return

        admin = User(
            full_name=full_name,
            username=username,
            email=email,
            whatsapp=whatsapp or None,
            role="admin",
            is_active=True,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print(f"[OK] Akun Admin '{admin.username}' ({admin.email}) berhasil dibuat dengan password ter-hash.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inisialisasi database GAMEZONE TOPUP")
    parser.add_argument(
        "--create-admin",
        action="store_true",
        help="Buat atau promosikan akun admin secara interaktif",
    )
    args = parser.parse_args()

    if args.create_admin:
        create_admin_interactive()
    else:
        init_database()