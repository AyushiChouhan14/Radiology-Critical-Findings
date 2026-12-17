"""SQLAlchemy declarative base and engine/session for Postgres."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from app.config import settings

def get_engine():
    url = getattr(settings, "database_url", None) or ""
    if not url:
        return None
    return create_engine(url, pool_pre_ping=True, echo=getattr(settings, "debug", False))

engine = get_engine()

class Base(DeclarativeBase):
    pass

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) if engine else None

def get_db() -> Session:
    if not SessionLocal:
        raise RuntimeError("Database not configured (DATABASE_URL missing)")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
