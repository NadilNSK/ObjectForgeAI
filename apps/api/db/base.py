"""
apps/api/db/base.py

SQLAlchemy database session, engine, and declarative base definition.
Supports PostgreSQL (with psycopg) as well as SQLite for standalone local testing.
"""

from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from apps.api.core.config import settings

# Engine configuration
connect_args = {}
db_url = settings.get_effective_db_url()
if db_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(
    db_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """FastAPI route dependency yielding database session with automatic closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all_tables():
    """Idempotently ensures all database tables exist in the target engine."""
    Base.metadata.create_all(bind=engine)
