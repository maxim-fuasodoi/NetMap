# Локальная разработка

import secrets

from .base import *
from .base import env, env_bool, env_list

DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
SECRET_KEY = env("DJANGO_SECRET_KEY") or secrets.token_urlsafe(56)
INTERNAL_IPS = ["127.0.0.1"]
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
