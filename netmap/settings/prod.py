# HTTPS-сервер

from django.core.exceptions import ImproperlyConfigured

from .base import *
from .base import env, env_list

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY and (DATA_DIR / "django.key").exists():
    SECRET_KEY = (DATA_DIR / "django.key").read_text().strip()
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")

if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set in production.")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be set in production.")

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 0 if set(ALLOWED_HOSTS) <= {"127.0.0.1", "localhost"} else 31_536_000
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
