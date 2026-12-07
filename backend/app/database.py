import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

# Load backend/.env explicitly without overriding injected platform env vars
BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"

load_dotenv(dotenv_path=ENV_FILE, override=False)


def normalize_database_url(raw_url: str | None) -> str:
    """
    Normalize PostgreSQL URLs for SQLAlchemy + psycopg (v3) compatibility while
    preserving explicitly specified drivers and SQLite URLs.
    """
    if not raw_url or not str(raw_url).strip():
        raise RuntimeError(
            "DATABASE_URL is missing. Check your backend/.env configuration."
        )

    url = str(raw_url).strip()

    if url.startswith("postgres://"):
        return f"postgresql+psycopg://{url[len('postgres://'):]}"

    if url.startswith("postgresql://"):
        return f"postgresql+psycopg://{url[len('postgresql://'):]}"

    return url


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL"))

engine_kwargs: dict = {
    "pool_pre_ping": True,
    "echo": False,
}

if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10
    engine_kwargs["pool_recycle"] = 1800

engine = create_engine(DATABASE_URL, **engine_kwargs)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
