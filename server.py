# HTTPS и подготовка базы

import os
import secrets
import signal

from cheroot.ssl.builtin import BuiltinSSLAdapter
from cheroot.wsgi import Server
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from whitenoise import WhiteNoise

from netmap.settings.base import BASE_DIR, DATA_DIR, env, env_bool, env_int
from netmap.tls import certificate_files, fingerprint, save_private


def secret() -> str:
    if value := env("DJANGO_SECRET_KEY"):
        return value
    path = DATA_DIR / "django.key"
    if not path.exists():
        save_private(path, secrets.token_urlsafe(56).encode())
    return path.read_text().strip()


def shutdown(signum, frame):
    raise SystemExit(0)


def main() -> None:
    os.environ["DJANGO_SETTINGS_MODULE"] = "netmap.settings.prod"
    os.environ["DJANGO_SECRET_KEY"] = secret()
    os.environ["DJANGO_ALLOWED_HOSTS"] = env("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
    cert, key = certificate_files(DATA_DIR, env("NETMAP_TLS_CERT"), env("NETMAP_TLS_KEY"))
    app = get_wsgi_application()
    call_command("migrate", interactive=False, verbosity=0)
    if env_bool("NETMAP_DEMO", True):
        call_command("seed_demo")

    host = env("NETMAP_BIND", "127.0.0.1")
    port = env_int("NETMAP_PORT", 8443)
    static = WhiteNoise(app, root=BASE_DIR / "static", prefix="static/", max_age=0)
    server = Server((host, port), static, numthreads=8)
    server.ssl_adapter = BuiltinSSLAdapter(str(cert), str(key))
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    print(f"TLS SHA-256: {fingerprint(cert)}", flush=True)
    print(f"NetMapX · https://{host}:{port}", flush=True)
    try:
        server.start()
    finally:
        server.stop()


if __name__ == "__main__":
    main()
