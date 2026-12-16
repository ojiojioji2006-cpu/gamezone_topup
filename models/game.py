from datetime import datetime
from models import db


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)
    icon = db.Column(db.String(40), nullable=False, default="gamepad")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    games = db.relationship("Game", back_populates="category", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Category {self.name}>"


class Game(db.Model):
    __tablename__ = "games"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    publisher = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    id_guide = db.Column(db.Text, nullable=True)
    user_id_label = db.Column(db.String(60), nullable=False, default="User ID")
    user_id_placeholder = db.Column(
        db.String(100), nullable=False, default="Masukkan User ID"
    )
    requires_server_id = db.Column(db.Boolean, nullable=False, default=False)
    server_label = db.Column(db.String(60), nullable=False, default="Server ID / Zone ID")
    server_placeholder = db.Column(db.String(100), nullable=False, default="Contoh: 1234")
    image = db.Column(db.String(255), nullable=True)
    accent_gradient = db.Column(
        db.String(120),
        nullable=False,
        default="linear-gradient(135deg, #2563EB 0%, #7C3AED 100%)",
    )
    is_popular = db.Column(db.Boolean, nullable=False, default=False)
    is_new = db.Column(db.Boolean, nullable=False, default=False)
    is_bestseller = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    rating = db.Column(db.Float, nullable=False, default=4.9)
    total_sales = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    category = db.relationship("Category", back_populates="games")
    products = db.relationship(
        "Product",
        back_populates="game",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="Product.sort_order.asc(), Product.price.asc()",
    )
    transactions = db.relationship("Transaction", back_populates="game", lazy="dynamic")

    @property
    def min_price(self) -> int:
        active_products = [p.price for p in self.products if p.is_active]
        return min(active_products) if active_products else 0

    @property
    def image_url(self) -> str:
        if not self.image:
            return ""
        if self.image.startswith(("http://", "https://", "/")):
            return self.image
        return f"/uploads/games/{self.image}"

    def __repr__(self) -> str:
        return f"<Game {self.name}>"