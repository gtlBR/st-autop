"""Configuração por variáveis de ambiente. Nenhum segredo fica no código."""
import os
import secrets


def _db_url() -> str:
    url = os.environ.get("DATABASE_URL", "sqlite:///st_autopr_dev.db")
    if url.startswith("postgres://"):  # Render/Heroku legado
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    ENV_NAME = os.environ.get("APP_ENV", "development")
    SECRET_KEY = os.environ.get("SECRET_KEY") or ("dev-" + secrets.token_hex(16))
    SQLALCHEMY_DATABASE_URI = _db_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_EXPIRES_HOURS = int(os.environ.get("JWT_EXPIRES_HOURS", "8"))
    CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080").split(",") if o.strip()]
    ALLOW_REGISTRATION = os.environ.get("ALLOW_REGISTRATION", "true").lower() == "true"
    # Limites de upload / XML / ZIP
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024
    MAX_XML_BYTES = int(os.environ.get("MAX_XML_KB", "2048")) * 1024
    MAX_ZIP_FILES = int(os.environ.get("MAX_ZIP_FILES", "1000"))
    MAX_ZIP_UNCOMPRESSED_MB = int(os.environ.get("MAX_ZIP_UNCOMPRESSED_MB", "200"))
    MAX_ZIP_RATIO = int(os.environ.get("MAX_ZIP_RATIO", "100"))
    MAX_FILES_PER_REQUEST = int(os.environ.get("MAX_FILES_PER_REQUEST", "200"))


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test-secret-key-not-for-production-use-1234567890"
