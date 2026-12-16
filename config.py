import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-change-secret-key-in-env-file"
    BASE_URL = (os.environ.get("BASE_URL") or "http://127.0.0.1:5000").rstrip("/")

    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
    os.makedirs(INSTANCE_DIR, exist_ok=True)

    DB_PATH = os.path.join(INSTANCE_DIR, "gamezone_topup.db")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or f"sqlite:///{DB_PATH}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    if SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"check_same_thread": False}}
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Keamanan Session & Cookie
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=14)

    # CSRF Protection (Flask-WTF)
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Konfigurasi Upload File
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    UPLOAD_GAMES_FOLDER = os.path.join(UPLOAD_FOLDER, "games")
    UPLOAD_BANNERS_FOLDER = os.path.join(UPLOAD_FOLDER, "banners")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Pagination
    ITEMS_PER_PAGE = 10

    # Konfigurasi Integrasi Eksternal (Pilar 1 - 4)
    NICKNAME_PROVIDER = os.environ.get("NICKNAME_PROVIDER", "mock").lower()
    APIGAMES_MERCHANT_ID = os.environ.get("APIGAMES_MERCHANT_ID", "")
    APIGAMES_SECRET_KEY = os.environ.get("APIGAMES_SECRET_KEY", "")

    PAYMENT_PROVIDER = os.environ.get("PAYMENT_PROVIDER", "manual").lower()
    TRIPAY_MODE = os.environ.get("TRIPAY_MODE", "sandbox").lower()
    TRIPAY_API_KEY = os.environ.get("TRIPAY_API_KEY", "")
    TRIPAY_PRIVATE_KEY = os.environ.get("TRIPAY_PRIVATE_KEY", "")
    TRIPAY_MERCHANT_CODE = os.environ.get("TRIPAY_MERCHANT_CODE", "")

    SUPPLIER_PROVIDER = os.environ.get("SUPPLIER_PROVIDER", "manual").lower()
    DIGIFLAZZ_USERNAME = os.environ.get("DIGIFLAZZ_USERNAME", "")
    DIGIFLAZZ_API_KEY = os.environ.get("DIGIFLAZZ_API_KEY", "")
    DIGIFLAZZ_WEBHOOK_SECRET = os.environ.get("DIGIFLAZZ_WEBHOOK_SECRET", "")
    DIGIFLAZZ_TESTING = os.environ.get("DIGIFLAZZ_TESTING", "1") == "1"

    WA_PROVIDER = os.environ.get("WA_PROVIDER", "none").lower()
    FONNTE_TOKEN = os.environ.get("FONNTE_TOKEN", "")

    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587") or 587)
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_FROM = os.environ.get("SMTP_FROM", "")