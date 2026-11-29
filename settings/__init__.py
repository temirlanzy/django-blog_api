"""Project settings package. The Celery app is loaded together with Django."""

from .celery import app as celery_app

__all__ = ("celery_app",)
