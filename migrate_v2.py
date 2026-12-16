"""
Migrasi aman SQLite untuk menambahkan kolom komersial (Nickname, Gateway, Supplier H2H)
tanpa menghapus data yang sudah ada di instance/gamezone_topup.db.
"""

from sqlalchemy import text
from app import create_app
from models import db

MIGRATIONS = [
    ("products", "cost_price", "INTEGER"),
    ("transactions", "game_nickname", "VARCHAR(120)"),
    ("transactions", "is_dispatched", "BOOLEAN NOT NULL DEFAULT 0"),
    ("transactions", "supplier_ref", "VARCHAR(100)"),
    ("transactions", "supplier_sn", "VARCHAR(255)"),
    ("transactions", "supplier_message", "TEXT"),
    ("payments", "gateway_name", "VARCHAR(50) NOT NULL DEFAULT 'manual_simulation'"),
    ("payments", "pay_code", "VARCHAR(120)"),
    ("payments", "checkout_url", "VARCHAR(500)"),
    ("payments", "qr_url", "VARCHAR(500)"),
]


def run_migration():
    app = create_app()
    with app.app_context():
        db.create_all()
        added = 0
        for table_name, col_name, col_type in MIGRATIONS:
            existing_cols = [
                row[1]
                for row in db.session.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            ]
            if col_name not in existing_cols:
                db.session.execute(
                    text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")
                )
                print(f"[ADDED] {table_name}.{col_name} ({col_type})")
                added += 1
            else:
                print(f"[SKIP]  {table_name}.{col_name} sudah ada.")

        db.session.commit()
        print(f"\n[OK] Migrasi v2 selesai! ({added} kolom baru ditambahkan).")


if __name__ == "__main__":
    run_migration()