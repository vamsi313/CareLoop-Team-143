import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin_notifications import router as admin_notifications_router
from app.api.auth import router as auth_router
from app.api.dashboards_eval import router as dashboards_eval_router
from app.api.detection_cases import router as detection_cases_router
from app.api.intake import router as intake_router
from app.api.parent_public import router as parent_public_router
from app.api.student_portal import router as student_portal_router
from app.api.students import router as students_router
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.integrations.servicenow_adapter import get_conceptual_mapping_payload
from app.services.care_service import check_and_escalate_slas

logger = logging.getLogger("careloop")


def _scheduled_sla_job() -> None:
    try:
        with SessionLocal() as db:
            check_and_escalate_slas(db)
            db.commit()
    except Exception as exc:
        logger.warning("Scheduled SLA check skipped: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("CareLoop API starting up")
    scheduler = BackgroundScheduler()
    scheduler.add_job(_scheduled_sla_job, "interval", minutes=5, id="sla_escalation_check")
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)
    logger.info("CareLoop API shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="CareLoop API",
        description="Early Warning and Closed-Loop Care Management Platform (Synthetic Demo)",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def safe_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected server error occurred. Please try again."},
        )

    @app.get("/api/v1/health")
    def health() -> dict:
        return {"status": "ok", "app": settings.APP_NAME, "environment": settings.ENVIRONMENT}

    @app.get("/api/v1/servicenow/mapping")
    def servicenow_mapping() -> dict:
        return get_conceptual_mapping_payload()

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(intake_router, prefix="/api/v1")
    app.include_router(students_router, prefix="/api/v1")
    app.include_router(student_portal_router, prefix="/api/v1")
    app.include_router(parent_public_router, prefix="/api/v1")
    app.include_router(detection_cases_router, prefix="/api/v1")
    app.include_router(dashboards_eval_router, prefix="/api/v1")
    app.include_router(admin_notifications_router, prefix="/api/v1")
    return app


app = create_app()
