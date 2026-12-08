import base64
import os

# Settings must exist before app.config is imported.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://kito_app:x@localhost:5432/kito")
os.environ.setdefault("DATABASE_URL_SYNC", "postgresql+psycopg://kito_worker:x@localhost:5432/kito")
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-bytes-long!!")
os.environ.setdefault("CREDENTIALS_KEY", base64.b64encode(b"k" * 32).decode())
