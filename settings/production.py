"""Production settings. Needs BLOG_SECRET_KEY in the environment."""

import os

from .base import *  # noqa: F401,F403

DEBUG = False
SECRET_KEY = os.environ["BLOG_SECRET_KEY"]
ALLOWED_HOSTS = os.environ.get("BLOG_ALLOWED_HOSTS", "").split(",")
