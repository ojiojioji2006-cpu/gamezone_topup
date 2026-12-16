from datetime import datetime
from models import db


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(
        db.Integer, db.ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    nominal = db.Column(db.String(60), nullable=False)
    unit = db.Column(db.String(40), nullable=False, default="Diamonds")
    price = db.Column(db.Integer, nullable=False)
    cost_price = db.Column(db.Integer, nullable=True)  # Harga modal dari supplier H2H
    original_price = db.Column(db.Integer, nullable=True)
    sku_code = db.Column(db.String(80), nullable=True)
    badge = db.Column(db.String(40), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    game = db.relationship("Game", back_populates="products")
    transaction_items = db.relationship(
        "TransactionItem", back_populates="product", lazy="dynamic"
    )

    @property
    def margin(self) -> int:
        if self.cost_price is None:
            return 0
        return self.price - self.cost_price

    def __repr__(self) -> str:
        return f"<Product {self.name} - Rp {self.price}>"