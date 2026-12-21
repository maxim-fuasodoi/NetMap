FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=netmap.settings.prod \
    DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
    NETMAP_BIND=0.0.0.0 \
    NETMAP_PORT=8443

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && useradd --system --uid 10001 --no-create-home netmap \
    && install -d -m 700 -o netmap -g netmap /app/data

COPY accounts accounts
COPY maps maps
COPY netmap netmap
COPY static static
COPY templates templates
COPY manage.py server.py ./

USER netmap
EXPOSE 8443
HEALTHCHECK --interval=20s --timeout=5s --start-period=15s --retries=3 \
  CMD ["python", "-m", "netmap.health"]
CMD ["python", "server.py"]
