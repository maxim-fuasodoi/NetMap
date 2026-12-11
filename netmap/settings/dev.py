# Настройки Dev режима

from .base import *
from .base import env, env_bool, env_list

DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
# Запасной ключ только для локалки: без .env сервер и тесты всё равно поднимутся.
SECRET_KEY = env("DJANGO_SECRET_KEY") or "netmap-dev-insecure-key"
INTERNAL_IPS = ["127.0.0.1"]
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
