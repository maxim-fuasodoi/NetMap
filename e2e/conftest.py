# Браузер и тестовая база

import pytest
from django.core.cache import cache
from django.core.management import call_command
from playwright.sync_api import sync_playwright


@pytest.fixture
def page(live_server, monkeypatch):
    cache.clear()
    monkeypatch.setenv("NETMAP_DEMO_PASSWORD", "demo-pass-123")
    call_command("seed_demo")
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            base_url=live_server.url, viewport={"width": 1280, "height": 720}, locale="ru-RU"
        )
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(7000)
        page.goto("/")
        yield page
        browser.close()
    cache.clear()
    assert not errors


@pytest.fixture
def maps(page):
    page.fill("#login-user", "demo")
    page.fill("#login-password", "demo-pass-123")
    page.click("#login [type=submit]")
    page.wait_for_selector(".map-name")
    return page


@pytest.fixture
def editor(maps):
    maps.click(".library-head button")
    maps.fill("#map-form [name=name]", "Офис №1")
    maps.click("#map-form [type=submit]")
    maps.get_by_role("link", name="Офис №1", exact=True).click()
    maps.wait_for_selector("#add-first")
    return maps
