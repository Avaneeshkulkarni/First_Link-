from celery import Celery
from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "disastermind",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "monitor-regions-every-15m": {
            "task": "disastermind.monitor_all_regions",
            "schedule": 900.0,
        },
        "ingest-active-incidents-every-15m": {
            "task": "disastermind.ingest_active_incidents",
            "schedule": 900.0,
        },
    },
)
