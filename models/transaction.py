from datetime import datetime
from models import db

PAYMENT_STATUSES = [
    "Menunggu Pembayaran",
    "Menunggu Konfirmasi",
    "Dibayar",
    "Diproses",
    "Berhasil",
    "Gagal",
    "Kedaluwarsa",
]

DELIVERY_STATUSES = [
    "Menunggu Pembayaran",
    "Menunggu Verifikasi",
    "Antrian Proses",
    "Sedang Diproses",
    "Terkirim",
    "Gagal",
    "Dibatalkan",
]


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    buyer_email = db.Column(db.String(120), nullable=False, index=True)
    buyer_whatsapp = db.Column(db.String(30), nullable=True)
    game_id = db.Column(
        db.Integer, db.ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    game_user_id = db.Column(db.String(100), nullable=False)
    game_server_id = db.Column(db.String(100), nullable=True)
    game_nickname = db.Column(db.String(120), nullable=True)
    voucher_id = db.Column(
        db.Integer, db.ForeignKey("vouchers.id", ondelete="SET NULL"), nullable=True
    )
    voucher_code = db.Column(db.String(50), nullable=True)
    subtotal = db.Column(db.Integer, nullable=False)
    discount_amount = db.Column(db.Integer, nullable=False, default=0)
    admin_fee = db.Column(db.Integer, nullable=False, default=0)
    total_amount = db.Column(db.Integer, nullable=False)
    payment_method = db.Column(db.String(50), nullable=False)
    payment_status = db.Column(
        db.String(30), nullable=False, default="Menunggu Pembayaran", index=True
    )
    delivery_status = db.Column(
        db.String(30), nullable=False, default="Menunggu Pembayaran", index=True
    )
    # Tracking Supplier H2H & Idempotency Guard (Anti Double-Order)
    is_dispatched = db.Column(db.Boolean, nullable=False, default=False)
    supplier_ref = db.Column(db.String(100), nullable=True, index=True)
    supplier_sn = db.Column(db.String(255), nullable=True)
    supplier_message = db.Column(db.Text, nullable=True)
    admin_note = db.Column(db.Text, nullable=True)
    expired_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    user = db.relationship("User", back_populates="transactions")
    game = db.relationship("Game", back_populates="transactions")
    voucher = db.relationship("Voucher", back_populates="transactions")
    items = db.relationship(
        "TransactionItem",
        back_populates="transaction",
        lazy="joined",
        cascade="all, delete-orphan",
    )
    payment = db.relationship(
        "Payment",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )
    voucher_usage = db.relationship(
        "VoucherUsage",
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def primary_item_name(self) -> str:
        if self.items:
            return self.items[0].product_name
        return "-"

    @property
    def timeline_steps(self) -> list:
        p_status = self.payment_status
        d_status = self.delivery_status

        step1_done = True
        step2_done = p_status in ("Menunggu Konfirmasi", "Dibayar", "Diproses", "Berhasil")
        step3_done = p_status in ("Dibayar", "Diproses", "Berhasil")
        step4_done = d_status in ("Sedang Diproses", "Terkirim") or p_status in (
            "Diproses",
            "Berhasil",
        )
        step5_done = p_status == "Berhasil" and d_status == "Terkirim"
        is_failed = p_status in ("Gagal", "Kedaluwarsa") or d_status in (
            "Gagal",
            "Dibatalkan",
        )

        return [
            {
                "title": "Pesanan Dibuat",
                "desc": f"Invoice {self.invoice_number} tercatat di sistem.",
                "done": step1_done,
                "active": p_status == "Menunggu Pembayaran",
                "failed": False,
            },
            {
                "title": "Pembayaran Diterima",
                "desc": "Menunggu pembayaran atau konfirmasi dari pembeli.",
                "done": step2_done,
                "active": p_status == "Menunggu Konfirmasi",
                "failed": is_failed and not step2_done,
            },
            {
                "title": "Verifikasi Pembayaran",
                "desc": "Pembayaran terverifikasi oleh gateway / admin.",
                "done": step3_done,
                "active": p_status == "Dibayar" and not step4_done,
                "failed": is_failed and step2_done and not step3_done,
            },
            {
                "title": "Pesanan Diproses",
                "desc": f"Status pengiriman saat ini: {d_status}.",
                "done": step4_done,
                "active": p_status == "Diproses" or d_status == "Sedang Diproses",
                "failed": is_failed and step3_done and not step5_done,
            },
            {
                "title": "Selesai / Terkirim",
                "desc": (
                    f"SN: {self.supplier_sn}"
                    if self.supplier_sn
                    else "Item telah dikirim ke akun game tujuan."
                ),
                "done": step5_done,
                "active": step5_done,
                "failed": is_failed,
            },
        ]

    def __repr__(self) -> str:
        return f"<Transaction {self.invoice_number}>"


class TransactionItem(db.Model):
    __tablename__ = "transaction_items"

    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(
        db.Integer,
        db.ForeignKey("transactions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    product_name = db.Column(db.String(120), nullable=False)
    nominal = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Integer, nullable=False)
    subtotal = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    transaction = db.relationship("Transaction", back_populates="items")
    product = db.relationship("Product", back_populates="transaction_items")


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(
        db.Integer,
        db.ForeignKey("transactions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    gateway_name = db.Column(db.String(50), nullable=False, default="manual_simulation")
    payment_method = db.Column(db.String(50), nullable=False)
    payment_reference = db.Column(db.String(100), nullable=True)
    account_number = db.Column(db.String(255), nullable=True)
    account_name = db.Column(db.String(120), nullable=True)
    pay_code = db.Column(db.String(120), nullable=True)
    checkout_url = db.Column(db.String(500), nullable=True)
    qr_url = db.Column(db.String(500), nullable=True)
    amount = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Menunggu Pembayaran")
    payer_note = db.Column(db.String(255), nullable=True)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    transaction = db.relationship("Transaction", back_populates="payment")