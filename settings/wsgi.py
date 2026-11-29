"""WSGI config."""

import os

from django.core.wsgi import get_wsgi_application

from settings.conf import BLOG_ENV_ID

os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"settings.{BLOG_ENV_ID}")

application = get_wsgi_application()
