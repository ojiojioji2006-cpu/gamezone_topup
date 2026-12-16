from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.user import User, Notification
from models.game import Category, Game
from models.product import Product
from models.voucher import Voucher, VoucherUsage
from models.transaction import Transaction, TransactionItem, Payment
from models.support import SupportMessage, Setting, Testimonial

__all__ = [
    "db",
    "User",
    "Notification",
    "Category",
    "Game",
    "Product",
    "Voucher",
    "VoucherUsage",
    "Transaction",
    "TransactionItem",
    "Payment",
    "SupportMessage",
    "Setting",
    "Testimonial",
]