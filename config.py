import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    APP_NAME = "SevaSetu AI"
    APP_TAGLINE = "Smarter Validation. Better Public Services."
    PROBLEM_STATEMENT = "PS-INFRA-03: AI-Based Detection of Errors in Public-Service Applications"

    SECRET_KEY = os.getenv("SECRET_KEY", "sevasetu-ai-dev-secret-change-in-production-9f8e7d6c5b4a")
    ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")

    # Database: Supports MySQL (production) and SQLite (zero-config local run)
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'instance' / 'sevasetu_ai.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 280}
        if SQLALCHEMY_DATABASE_URI.startswith("mysql")
        else {}
    )

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # Uploads
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "instance" / "uploads")))
    if not UPLOAD_DIR.is_absolute():
        UPLOAD_DIR = BASE_DIR / UPLOAD_DIR
    ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
    DOCUMENT_RETENTION_DAYS = int(os.getenv("DOCUMENT_RETENTION_DAYS", "180"))

    # OCR
    TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip()

    # External Bank Verification
    BANK_VERIFY_MODE = os.getenv("BANK_VERIFY_MODE", "simulated").strip().lower()
    BANK_VERIFY_API_URL = os.getenv("BANK_VERIFY_API_URL", "").strip()
    BANK_VERIFY_API_KEY = os.getenv("BANK_VERIFY_API_KEY", "").strip()
    BANK_VERIFY_API_SECRET = os.getenv("BANK_VERIFY_API_SECRET", "").strip()
    BANK_VERIFY_TIMEOUT_SECONDS = float(os.getenv("BANK_VERIFY_TIMEOUT_SECONDS", "8"))

    # Razorpay Test Mode (Optional)
    RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
    RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()
    RAZORPAY_SIMULATE_TEST_UI = os.getenv("RAZORPAY_SIMULATE_TEST_UI", "true").lower() == "true"

    # Rate Limiting
    RATE_LIMIT_REQUESTS_PER_MIN = int(os.getenv("RATE_LIMIT_REQUESTS_PER_MIN", "180"))
    AUTH_RATE_LIMIT_PER_MIN = int(os.getenv("AUTH_RATE_LIMIT_PER_MIN", "30"))

    SUPPORTED_LANGUAGES = ("en", "hi", "te")
    DEFAULT_LANGUAGE = "en"


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    UPLOAD_DIR = BASE_DIR / "instance" / "test_uploads"
    SESSION_COOKIE_SECURE = False
    BANK_VERIFY_MODE = "simulated"
    RAZORPAY_SIMULATE_TEST_UI = True
    RATE_LIMIT_REQUESTS_PER_MIN = 10000
    AUTH_RATE_LIMIT_PER_MIN = 10000
