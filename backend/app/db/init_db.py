"""Create tables if they do not exist (Phase 2)."""
from app.db.base import Base, engine

def init_db():
    if engine is None:
        return
    Base.metadata.create_all(bind=engine)
