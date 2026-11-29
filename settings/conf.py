"""Environment variables for the project: read from settings/.env (if it exists).

This module must not import Django or Celery, because manage.py, wsgi.py and
celery.py use it to choose the settings module before anything else starts.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

SETTINGS_DIR = Path(__file__).resolve().parent
BASE_DIR = SETTINGS_DIR.parent

DEFAULT_ENV_ID = "local"
DEFAULT_REDIS_URL = "redis://localhost:6379/0"
DEFAULT_SECRET_KEY = "dev-only-insecure-key-change-me"

# Real environment variables win over the values from the file.
load_dotenv(SETTINGS_DIR / ".env")

BLOG_ENV_ID: str = os.environ.get("BLOG_ENV_ID", DEFAULT_ENV_ID)
BLOG_REDIS_URL: str = os.environ.get("BLOG_REDIS_URL", DEFAULT_REDIS_URL)
BLOG_SECRET_KEY: str = os.environ.get("BLOG_SECRET_KEY", DEFAULT_SECRET_KEY)
