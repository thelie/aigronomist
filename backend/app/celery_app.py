from celery import Celery

from app.config import settings

celery = Celery(
    "aigronomist",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.tasks.satellite",
        "app.tasks.weather",
        "app.tasks.soil",
        "app.tasks.prediction",
        "app.tasks.prescription",
    ],
)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)
