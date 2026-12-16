from datetime import datetime
from models import db


class Voucher(db.Model):
    __tablename__ = "vouchers"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    discount_type = db.Column(db.String(20), nullable=False, default="percent")  # 'percent' | 'fixed'
    discount_value = db.Column(db.Integer, nullable=False)
    min_purchase = db.Column(db.Integer, nullable=False, default=0)
    max_discount = db.Column(db.Integer, nullable=True)
    usage_limit = db.Column(db.Integer, nullable=True)
    used_count = db.Column(db.Integer, nullable=False, default=0)
    start_date = db.Column(db.DateTime, nullable=False, default=datetime.now)
    end_date = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    usages = db.relationship(
        "VoucherUsage", back_populates="voucher", lazy="dynamic", cascade="all, delete-orphan"
    )
    transactions = db.relationship("Transaction", back_populates="voucher", lazy="dynamic")

    @property
    def status_label(self) -> str:
        now = datetime.now()
        if not self.is_active:
            return "Nonaktif"
        if now < self.start_date:
            return "Belum Mulai"
        if now > self.end_date:
            return "Kedaluwarsa"
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return "Kuota Habis"
        return "Aktif"

    def calculate_discount(self, subtotal: int):
        """Validasi aturan voucher di backend dan hitung nominal potongan."""
        now = datetime.now()
        if not self.is_active:
            return False, 0, "Kode voucher sedang tidak aktif."
        if now < self.start_date:
            return False, 0, "Kode voucher belum memasuki masa berlaku."
        if now > self.end_date:
            return False, 0, "Kode voucher sudah kedaluwarsa."
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return False, 0, "Kuota penggunaan kode voucher sudah habis."
        if subtotal < self.min_purchase:
            min_str = f"Rp {self.min_purchase:,}".replace(",", ".")
            return False, 0, f"Minimal pembelian untuk voucher ini adalah {min_str}."

        if self.discount_type == "percent":
            discount = int(subtotal * (self.discount_value / 100.0))
            if self.max_discount is not None and discount > self.max_discount:
                discount = self.max_discount
        else:
            discount = int(self.discount_value)

        discount = min(discount, subtotal)
        return True, discount, "Voucher berhasil diterapkan."

    def __repr__(self) -> str:
        return f"<Voucher {self.code}>"


class VoucherUsage(db.Model):
    __tablename__ = "voucher_usages"

    id = db.Column(db.Integer, primary_key=True)
    voucher_id = db.Column(
        db.Integer, db.ForeignKey("vouchers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    transaction_id = db.Column(
        db.Integer, db.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    discount_applied = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    voucher = db.relationship("Voucher", back_populates="usages")
    user = db.relationship("User", back_populates="voucher_usages")
    transaction = db.relationship("Transaction", back_populates="voucher_usage")