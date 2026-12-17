"""FastAPI app for Radiology Critical Findings Escalation."""
from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api import reports, tasks, communications, critical_findings, audit
from app.services.store import seed_demo_data
from app.services.time_based_escalation import start_background_escalation_check


@asynccontextmanager
async def lifespan(app: FastAPI):
    if getattr(settings, "database_url", None):
        from app.db.init_db import init_db
        init_db()
    seed_demo_data()
    start_background_escalation_check(interval_seconds=60)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reports.router)
app.include_router(tasks.router)
app.include_router(communications.router)
app.include_router(critical_findings.router)
app.include_router(audit.router)


@app.get("/")
def root():
    return {"service": settings.app_name, "docs": "/docs"}
