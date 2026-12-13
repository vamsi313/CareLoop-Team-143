"""Vercel entry point for the synthetic demonstration API.

Temporary SQLite is intentionally disposable. Use managed PostgreSQL for a
persistent installation; no real student information belongs in this demo.
"""
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/careloop-demo.db")
os.environ.setdefault("SEED_DIR", str(ROOT / "seed"))
os.environ.setdefault("JWT_SECRET_KEY", secrets.token_urlsafe(48))
os.environ.setdefault("ENVIRONMENT", "synthetic-demo")
os.environ.setdefault("SMTP_ENABLED", "false")

from app.main import app
from app.db.session import Base, engine, SessionLocal
from app.services.seed_service import seed_database

Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    seed_database(db)
