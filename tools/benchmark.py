# Время открытия демо-карты

import argparse
import os
from statistics import median
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


def measure(browser, url, local):
    context = browser.new_context(
        base_url=url,
        viewport={"width": 1280, "height": 720},
        ignore_https_errors=local,
    )
    page = context.new_page()
    page.goto("/")
    page.fill("#login-user", "demo")
    page.fill("#login-password", os.environ.get("NETMAP_DEMO_PASSWORD", "demo-pass-123"))
    page.click("#login [type=submit]")
    link = page.get_by_role("link", name="Демо-карта", exact=True).first
    page.add_init_script("""
        function measure() {
          const cy = window.NetMapCanvas?.cy;
          if (!cy || !cy.nodes().every(n => !n.backgrounding())) {
            requestAnimationFrame(measure);
            return;
          }
          document.fonts.ready.then(() => requestAnimationFrame(() => {
            requestAnimationFrame(() => {
              cy.container().dataset.readyMs = performance.now();
            });
          }));
        }
        requestAnimationFrame(measure);
    """)
    link.click()
    elapsed = page.locator("#cy[data-ready-ms]").get_attribute("data-ready-ms", timeout=10000)
    counts = page.evaluate("[NetMapCanvas.cy.nodes().length, NetMapCanvas.cy.edges().length]")
    if counts != [100, 150]:
        raise ValueError("Нужна карта на 100 устройств и 150 связей.")
    context.close()
    return round(float(elapsed))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="https://127.0.0.1:8443")
    parser.add_argument("--local", action="store_true", help="Самоподписанный локальный сертификат")
    args = parser.parse_args()
    url = urlparse(args.url)
    if args.local and (url.scheme != "https" or url.hostname not in ("127.0.0.1", "localhost")):
        parser.error("--local доступен только на локальном сервере")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        print(f"Chromium {browser.version} / 1280 x 720")
        runs = [measure(browser, args.url, args.local) for _ in range(3)]
        print(f"Открытие, мс: {runs}. Медиана: {median(runs)} мс.")
        browser.close()
    if max(runs) > 3000:
        raise SystemExit("Превышено время открытия.")


if __name__ == "__main__":
    main()
