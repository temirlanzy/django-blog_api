"""Celery app. Start the worker with: celery -A settings worker --loglevel=info"""

import os

from celery import Celery

from settings.conf import BLOG_ENV_ID

# Choose the settings module the same way as manage.py does.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"settings.{BLOG_ENV_ID}")

app = Celery("settings")
# Every setting with the CELERY_ prefix in Django settings is a Celery setting.
app.config_from_object("django.conf:settings", namespace="CELERY")
# Finds tasks.py in every app from INSTALLED_APPS.
app.autodiscover_tasks()
