import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")

# Hosted Postgres (e.g. Neon) gives URLs like postgresql://... or postgres://...
# SQLAlchemy needs the driver name, so use psycopg (v3) from requirements.txt.
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(prefix):]
        break

# Secret used to sign login tokens. Keep it private; changing it logs everyone out.
JWT_SECRET = os.getenv("JWT_SECRET")

if not JWT_SECRET:
    raise ValueError("JWT_SECRET is missing from .env")

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_DAYS = int(os.getenv("ACCESS_TOKEN_DAYS", "30"))

# Where uploaded resumes are stored (a Docker volume on the server)
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(Path(__file__).resolve().parents[1] / "uploads")))

# Comma-separated list of allowed web origins. The phone app doesn't need CORS;
# "*" is fine for development. Example: CORS_ORIGINS=https://hireapp.duckdns.org
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]

# Max login / sign-up attempts per IP address per 15 minutes
AUTH_RATE_LIMIT = int(os.getenv("AUTH_RATE_LIMIT", "20"))
