import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Load backend/.env only outside managed Render runtime so platform env vars govern production
BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"

if os.getenv("RENDER", "").strip().lower() not in ("1", "true", "yes"):
    load_dotenv(dotenv_path=ENV_FILE, override=False)


LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1"}


def normalize_database_url(raw_url: str | None) -> str:
    """
    Normalize PostgreSQL URLs for SQLAlchemy + psycopg (v3) compatibility while
    preserving explicitly specified drivers and SQLite URLs.
    """
    if not raw_url or not str(raw_url).strip():
        raise RuntimeError(
            "DATABASE_URL is missing. Set DATABASE_URL in Render Environment Variables "
            "or backend/.env."
        )

    url = str(raw_url).strip()

    if url.startswith("postgres://"):
        url = f"postgresql+psycopg://{url[len('postgres://'):]}"
    elif url.startswith("postgresql://"):
        url = f"postgresql+psycopg://{url[len('postgresql://'):]}"

    if not url.startswith("sqlite"):
        parsed = urlparse(url)
        host = (parsed.hostname or "").strip().lower()
        if not host:
            raise RuntimeError(
                "DATABASE_URL is missing a database host. Check your PostgreSQL connection string."
            )
        if (
            os.getenv("RENDER", "").strip().lower() in ("1", "true", "yes")
            and host in LOCAL_DB_HOSTS
        ):
            raise RuntimeError(
                "DATABASE_URL on Render points to localhost/127.0.0.1. "
                "Configure your Neon PostgreSQL connection string in Render Environment Variables."
            )

    return url


def build_postgres_connect_args(database_url: str) -> dict:
    """
    Compute safe psycopg v3 connection arguments for Neon pooled PostgreSQL
    while keeping local PostgreSQL connections unchanged.
    """
    parsed = urlparse(database_url)
    host = (parsed.hostname or "").strip().lower()
    query_params = parse_qs(parsed.query)
    connect_args: dict = {}

    if host and host not in LOCAL_DB_HOSTS:
        if "sslmode" not in query_params:
            connect_args["sslmode"] = "require"
        if "-pooler" in host or "neon.tech" in host:
            connect_args["prepare_threshold"] = None

    return connect_args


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
    pg_connect_args = build_postgres_connect_args(DATABASE_URL)
    if pg_connect_args:
        engine_kwargs["connect_args"] = pg_connect_args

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
