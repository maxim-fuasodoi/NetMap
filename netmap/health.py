# Проверка HTTPS

from pathlib import Path
from urllib.request import urlopen

from netmap.settings.base import DATA_DIR, env, env_int
from netmap.tls import local_context

if __name__ == "__main__":
    cert = Path(env("NETMAP_TLS_CERT") or DATA_DIR / "localhost.crt")
    context = local_context(cert)
    port = env_int("NETMAP_PORT", 8443)
    with urlopen(f"https://127.0.0.1:{port}/accounts/login/", timeout=4, context=context) as page:
        if page.status != 200:
            raise SystemExit(1)
