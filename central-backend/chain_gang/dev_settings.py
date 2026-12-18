"""
Local development settings (used by the Codespace / dev container).

Same as settings.py but with a local SQLite database and a dev secret key, so
Central runs without the production MySQL database or a .env file. Never use
these settings in a deployment.
"""
import os

from .settings import *  # noqa: F401,F403
from .settings import BASE_DIR

SECRET_KEY = os.getenv("SECRET_KEY") or "local-dev-only-not-secret"
DEBUG = True
ALLOWED_HOSTS = ["*"]

# Codespaces serves forwarded ports on *.app.github.dev over HTTPS.
CSRF_TRUSTED_ORIGINS = ["https://*.app.github.dev", "http://localhost:8000"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "dev.sqlite3",
    }
}
