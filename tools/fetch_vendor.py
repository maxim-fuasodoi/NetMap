from __future__ import annotations

import argparse
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = BASE_DIR / "static"
CDN = "https://cdn.jsdelivr.net"
TIMEOUT = 30

BOOTSTRAP_VERSION = "5.3.3"
CYTOSCAPE_VERSION = "3.30.2"


@dataclass(frozen=True)
class Asset:
    url: str
    target: str
    min_bytes: int
    required: bool = True


def font_assets(family: str, weights: tuple[int, ...]) -> tuple[Asset, ...]:
    return tuple(
        Asset(
            url=f"{CDN}/fontsource/fonts/{family}@latest/{subset}-{weight}-normal.woff2",
            target=f"fonts/{family}-{weight}-{subset}.woff2",
            min_bytes=3_000,
        )
        for weight in weights
        for subset in ("cyrillic", "latin")
    )


CORE_ASSETS: tuple[Asset, ...] = (
    Asset(
        url=f"{CDN}/npm/bootstrap@{BOOTSTRAP_VERSION}/dist/css/bootstrap.min.css",
        target="vendor/bootstrap/bootstrap.min.css",
        min_bytes=150_000,
    ),
    Asset(
        url=f"{CDN}/npm/bootstrap@{BOOTSTRAP_VERSION}/dist/js/bootstrap.bundle.min.js",
        target="vendor/bootstrap/bootstrap.bundle.min.js",
        min_bytes=60_000,
    ),
    Asset(
        url=f"{CDN}/npm/cytoscape@{CYTOSCAPE_VERSION}/dist/cytoscape.min.js",
        target="vendor/cytoscape/cytoscape.min.js",
        min_bytes=200_000,
    ),
)


LICENSE_ASSETS: tuple[Asset, ...] = (
    Asset(
        url=f"{CDN}/npm/bootstrap@{BOOTSTRAP_VERSION}/LICENSE",
        target="vendor/bootstrap/LICENSE",
        min_bytes=500,
        required=False,
    ),
    Asset(
        url=f"{CDN}/npm/cytoscape@{CYTOSCAPE_VERSION}/LICENSE",
        target="vendor/cytoscape/LICENSE",
        min_bytes=200,
        required=False,
    ),
    Asset(
        url=f"{CDN}/npm/@fontsource/onest/LICENSE",
        target="fonts/onest-LICENSE.txt",
        min_bytes=500,
        required=False,
    ),
    Asset(
        url=f"{CDN}/npm/@fontsource/jetbrains-mono/LICENSE",
        target="fonts/jetbrains-mono-LICENSE.txt",
        min_bytes=500,
        required=False,
    ),
)

ASSETS: tuple[Asset, ...] = (
    CORE_ASSETS
    + font_assets("onest", (400, 500, 600, 700))
    + font_assets("jetbrains-mono", (400, 500))
    + LICENSE_ASSETS
)


def download(asset: Asset) -> bytes:
    request = urllib.request.Request(asset.url, headers={"User-Agent": "NetMap/1.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def is_present(asset: Asset) -> bool:
    target = STATIC_DIR / asset.target
    return target.exists() and target.stat().st_size >= asset.min_bytes


def store(asset: Asset, force: bool) -> bool:
    target = STATIC_DIR / asset.target
    if is_present(asset) and not force:
        print(f"[skip] {asset.target}")
        return True
    try:
        payload = download(asset)
    except (urllib.error.URLError, OSError) as error:
        print(f"[fail] {asset.target}: {error}")
        return False
    if len(payload) < asset.min_bytes:
        print(f"[fail] {asset.target}: получено {len(payload)} байт, ожидалось больше")
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    print(f"[ok]   {asset.target} ({len(payload) // 1024} КБ)")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Загрузка вендорных файлов")
    parser.add_argument("--force", action="store_true", help="перекачать существующие файлы")
    args = parser.parse_args()

    failed_required: list[str] = []
    for asset in ASSETS:
        if not store(asset, args.force) and asset.required:
            failed_required.append(asset.target)

    if failed_required:
        print("\nНе загружены обязательные файлы:")
        for target in failed_required:
            print(f"  - {target}")
        print("Проверь интернет и запусти скрипт повторно.")
        return 1
    print("\nВендорные файлы готовы.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
