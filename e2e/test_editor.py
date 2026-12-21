# Приёмка в Chromium

from urllib.parse import parse_qs

from playwright.sync_api import expect


def graph(page, expression):
    return page.evaluate(f"() => {{ const cy = NetMapCanvas.cy; return {expression}; }}")


def ready(page):
    expect(page.locator("#map-loading")).to_be_hidden()
    expect(page.locator(".tool-node").first).to_be_enabled()


def node(page, index):
    return graph(page, f"cy.nodes()[{index}].id()")


def point(page, index):
    pos = graph(page, f"cy.nodes()[{index}].renderedPosition()")
    box = page.locator("#cy").bounding_box()
    return box["x"] + pos["x"], box["y"] + pos["y"]


def drag(page, start, end, button="left"):
    page.mouse.move(*start)
    page.mouse.down(button=button)
    page.mouse.move(*end, steps=8)
    page.mouse.up(button=button)


def add(page, kind, x, y):
    before = graph(page, "cy.nodes().length")
    page.click(f'[data-device-type="{kind}"]')
    page.locator("#cy").click(position={"x": x, "y": y})
    expect(page.locator("#node-count")).to_have_text(str(before + 1))
    expect(page.locator("#node-device-type")).to_have_value(kind)


def connect(page, first, second):
    page.click('[data-connection-type="wired"]')
    page.mouse.click(*point(page, first))
    page.mouse.click(*point(page, second))
    page.wait_for_selector("#link-form")


def test_login_maps_logout(page):
    page.fill("#login-user", "demo")
    page.fill("#login-password", "demo-pass-123")
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/accounts/login/" in r.url
    ) as response:
        page.click("#login [type=submit]")
    request = response.value.request
    body = parse_qs(request.post_data)
    assert "password" not in body and "username" not in body
    assert "demo-pass-123" not in request.post_data
    assert len(body["credentials"][0].split(".")) == 5
    page.wait_for_selector(".map-name")
    page.click(".library-head button")
    page.fill("#map-form [name=name]", "Тест")
    page.click("#map-form [type=submit]")
    card = page.locator(".map-card").filter(has_text="Тест")
    card.locator("[data-map-url]").click()
    page.fill("#map-form [name=name]", "Переименована")
    page.fill("#map-form [name=description]", "<i>Стойка</i>")
    page.click("#map-form [type=submit]")
    card = page.locator(".map-card").filter(has_text="Переименована")
    expect(card.locator(".map-description")).to_have_text("<i>Стойка</i>")
    expect(card.locator("i")).to_have_count(0)
    card.locator("[data-confirm-url]").click()
    expect(page.locator("#confirm-text")).to_contain_text("все её узлы")
    page.click("#confirm-submit")
    expect(page.locator(".map-name")).to_have_count(1)
    demo = page.locator(".map-name").get_attribute("href")
    page.click(".account button")
    page.fill("#login-user", "demo2")
    page.fill("#login-password", "demo-pass-123")
    page.click("#login [type=submit]")
    page.wait_for_selector(".library-empty")
    assert page.goto(demo).status == 404


def test_properties_links_and_undo(editor):
    page = editor
    page.click("#add-first")
    page.wait_for_selector("#node-form")
    page.fill("#node-name", "Узел А")
    page.fill("#node-ip", "123")
    page.click("#node-form [type=submit]")
    page.wait_for_selector("#node-ip.is-invalid")
    expect(page.locator("#node-ip")).to_be_focused()
    page.fill("#node-ip", "2001:db8::1")
    page.fill("#node-description", "Стойка 5")
    page.select_option("#node-device-type", "nas")
    page.click("#node-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    assert graph(page, "cy.nodes()[0].data('record').device_type") == "nas"
    add(page, "printer", 165, 170)
    add(page, "camera", 175, 450)
    connect(page, 0, 1)
    page.fill("#link-label", "Основная линия")
    page.fill("#link-description", "Сегмент A")
    page.select_option("#link-type", "wireless")
    change = "#node-a" if page.input_value("#node-a") == node(page, 1) else "#node-b"
    page.select_option(change, node(page, 2))
    page.click("#link-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    assert graph(page, "cy.edges()[0].data('record').connection_type") == "wireless"
    page.reload()
    ready(page)
    link = graph(page, "cy.edges()[0].data('record')")
    assert {link["node_a"], link["node_b"]} == {node(page, 0), node(page, 2)}
    assert link["label"] == "Основная линия" and link["description"] == "Сегмент A"
    a, b = point(page, 0), point(page, 2)
    page.mouse.click((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    expect(page.locator("#link-label")).to_have_value("Основная линия")
    page.click("#link-delete")
    page.click("#confirm-submit")
    expect(page.locator("#link-count")).to_have_text("0")
    assert graph(page, "cy.nodes().length") == 3
    page.keyboard.press("Control+z")
    expect(page.locator("#link-count")).to_have_text("1")
    page.keyboard.press("Escape")
    expect(page.locator("#props-card")).to_be_hidden()
    page.mouse.click(*point(page, 2))
    expect(page.locator("#node-device-type")).to_have_value("camera")
    page.keyboard.press("Delete")
    expect(page.locator("#confirm-modal")).to_be_visible()
    expect(page.locator("#confirm-text")).to_contain_text("удалено: 1")
    page.click("#confirm-submit")
    expect(page.locator("#node-count")).to_have_text("2")
    assert graph(page, "cy.edges().length") == 0
    page.keyboard.press("Control+z")
    expect(page.locator("#node-count")).to_have_text("3")
    assert graph(page, "cy.edges().length") == 1


def test_repeat_brush_and_finish(editor):
    page = editor
    brush = page.locator('[data-device-type="computer"]')
    brush.click()
    page.evaluate("""() => {
      const request = window.fetch;
      window.fetch = async (...args) => {
        window.fetch = request;
        await new Promise(resolve => { window.releaseNode = resolve; });
        return request(...args);
      };
    }""")
    for x in (160, 320, 480):
        page.locator("#cy").click(position={"x": x, "y": 180}, modifiers=["Control"])
    page.evaluate("window.releaseNode()")
    expect(page.locator("#node-count")).to_have_text("3")
    expect(brush).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#props-card")).to_be_hidden()
    page.locator("#cy").click(position={"x": 180, "y": 370})
    expect(page.locator("#node-count")).to_have_text("4")
    expect(brush).to_have_attribute("aria-pressed", "false")
    expect(page.locator("#node-name")).to_have_value("Компьютер 4")
    page.keyboard.press("Control+z")
    expect(page.locator("#node-count")).to_have_text("3")
    brush.click()
    page.locator("#cy").click(position={"x": 320, "y": 370}, modifiers=["Control"])
    expect(page.locator("#node-count")).to_have_text("4")
    page.keyboard.press("Escape")
    expect(page.locator("#brush-hint")).to_be_hidden()
    page.reload()
    ready(page)
    assert len({n["name"] for n in graph(page, "NetMapCanvas.graph().nodes")}) == 4


def test_copy_node_repeat_and_text_fields(editor):
    page = editor
    add(page, "printer", 165, 165)
    page.fill("#node-ip", "192.168.10.20")
    page.fill("#node-description", "Стойка 5")
    page.click("#node-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    page.mouse.click(*point(page, 0))
    page.keyboard.press("Control+c")
    page.locator("#node-description").focus()
    page.keyboard.press("Control+a")
    page.keyboard.press("Control+c")
    page.locator("#node-name").focus()
    page.keyboard.press("Control+a")
    page.keyboard.press("Control+v")
    expect(page.locator("#node-name")).to_have_value("Стойка 5")
    page.keyboard.press("Escape")
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.keyboard.press("Control+v")
    expect(page.locator("#node-name")).to_have_value("Стойка 5")
    page.click("#node-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    for count in (2, 3):
        page.keyboard.press("Control+v")
        expect(page.locator("#node-count")).to_have_text(str(count))
    nodes = graph(page, "NetMapCanvas.graph().nodes")
    assert len({n["id"] for n in nodes}) == len({(n["x"], n["y"]) for n in nodes}) == 3
    assert nodes[0]["name"] == "Стойка 5"
    for copy in nodes[1:]:
        assert copy["name"] == "Принтер 1"
        assert copy["description"] == "Стойка 5"
        assert copy["ip_address"] == "192.168.10.20"
    assert graph(page, "cy.$('.picked').map(n => n.id())") == [nodes[2]["id"]]
    page.reload()
    ready(page)
    assert graph(page, "NetMapCanvas.graph().nodes") == nodes
    page.keyboard.press("Control+v")
    expect(page.locator("#node-count")).to_have_text("3")


def test_copy_group_links_and_history(editor):
    page = editor
    add(page, "computer", 150, 150)
    add(page, "switch", 415, 165)
    add(page, "router", 640, 165)
    connect(page, 1, 2)
    connect(page, 0, 1)
    page.fill("#link-label", "Порт 5")
    page.click("#link-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    page.mouse.click(*point(page, 0))
    page.keyboard.down("Control")
    page.mouse.click(*point(page, 1))
    page.keyboard.up("Control")
    before = graph(page, "NetMapCanvas.graph()")
    page.keyboard.press("Control+c")
    page.keyboard.press("Escape")
    page.keyboard.press("Control+v")
    expect(page.locator("#node-count")).to_have_text("5")
    after = graph(page, "NetMapCanvas.graph()")
    a, b = before["nodes"][:2]
    c, d = after["nodes"][3:]
    assert (b["x"] - a["x"], b["y"] - a["y"]) == (d["x"] - c["x"], d["y"] - c["y"])
    assert c["device_type"] == a["device_type"] and d["device_type"] == b["device_type"]
    assert len(after["links"]) == 3
    link = after["links"][-1]
    assert link["label"] == "Порт 5"
    assert link["id"] not in {item["id"] for item in before["links"]}
    selected = set(graph(page, "cy.$('.picked').map(n => n.id())"))
    assert selected == {c["id"], d["id"]} == {link["node_a"], link["node_b"]}
    page.keyboard.press("Control+z")
    expect(page.locator("#node-count")).to_have_text("3")
    assert graph(page, "NetMapCanvas.graph()") == before
    page.keyboard.press("Control+y")
    expect(page.locator("#node-count")).to_have_text("5")
    page.reload()
    ready(page)
    assert graph(page, "NetMapCanvas.graph()") == after


def test_paste_retry_after_failure(editor):
    page = editor
    add(page, "switch", 250, 190)
    page.keyboard.press("Control+c")
    page.route("**/restore-nodes/", lambda route: route.abort(), times=1)
    page.keyboard.press("Control+v")
    expect(page.locator(".app-toast[data-level=error]")).to_be_visible()
    expect(page.locator("#node-count")).to_have_text("1")
    page.keyboard.press("Control+z")
    expect(page.locator("#node-count")).to_have_text("0")
    page.keyboard.press("Control+v")
    expect(page.locator("#node-count")).to_have_text("1")
    expect(page.locator("#node-device-type")).to_have_value("switch")
    expect(page.locator("#redo-button")).to_be_disabled()


def test_mouse_groups_and_save(editor):
    page = editor
    add(page, "laptop", 190, 160)
    add(page, "phone", 400, 200)
    add(page, "firewall", 470, 370)
    page.keyboard.press("Escape")
    a, b = point(page, 0), point(page, 1)
    original = graph(page, "cy.nodes().map(n => n.position())")
    drag(page, (a[0] - 50, a[1] - 50), (b[0] + 45, b[1] + 45))
    assert graph(page, "cy.$('.picked').length") == 2
    page.keyboard.down("Control")
    page.mouse.click(*point(page, 2))
    assert graph(page, "cy.$('.picked').length") == 3
    page.mouse.click(*point(page, 2))
    page.keyboard.up("Control")
    assert graph(page, "cy.$('.picked').length") == 2
    drag(page, a, (a[0] + 62, a[1] + 89))
    assert graph(page, "NetMapCanvas.dirtyCount()") == 2
    changed = [{"x": p["x"] + 62, "y": p["y"] + 89} if i < 2 else p for i, p in enumerate(original)]
    assert graph(page, "cy.nodes().map(n => n.position())") == changed
    page.keyboard.press("Control+z")
    expect(page.locator("#save-status")).to_have_text("Сохранено")
    page.keyboard.press("Control+y")
    expect(page.locator("#save-status")).to_have_text("Не сохранено: 2")
    page.keyboard.press("Control+s")
    expect(page.locator("#save-status")).to_have_text("Сохранено")
    pan = graph(page, "cy.pan()")
    drag(page, (560, 490), (480, 430), "right")
    assert graph(page, "cy.pan()") == {"x": pan["x"] - 80, "y": pan["y"] - 60}
    page.mouse.move(600, 360)
    old = graph(page, "NetMapCanvas.modelPosition(600, 360)")
    page.mouse.wheel(0, -180)
    expect(page.locator("#zoom-level")).not_to_have_text("100%")
    assert graph(page, "cy.zoom()") > 1
    new = graph(page, "NetMapCanvas.modelPosition(600, 360)")
    assert abs(old["x"] - new["x"]) < 0.1 and abs(old["y"] - new["y"]) < 0.1
    page.reload()
    ready(page)
    assert graph(page, "cy.nodes().map(n => n.position())") == changed
    page.keyboard.press("Control+a")
    page.keyboard.press("Delete")
    page.click("#confirm-submit")
    page.wait_for_selector("#canvas-empty")
    page.keyboard.press("Control+z")
    expect(page.locator("#node-count")).to_have_text("3")


def test_search_filter_and_fit(maps):
    page = maps
    page.click(".map-name")
    ready(page)
    assert graph(page, "cy.nodes().length") == 100
    assert graph(page, "cy.edges().length") == 150
    before = graph(page, "NetMapCanvas.graph()")
    pan = graph(page, "cy.pan()")
    drag(page, (560, 400), (730, 510), "right")
    assert abs(graph(page, "cy.pan().x") - pan["x"] - 170) < 0.1
    zoom = page.locator("#zoom-level").inner_text()
    page.mouse.wheel(0, -200)
    expect(page.locator("#zoom-level")).not_to_have_text(zoom)
    page.click("#zoom-fit")
    assert graph(
        page,
        "cy.nodes().every(n => {const p=n.renderedPosition();"
        "return p.x>0&&p.x<cy.width()&&p.y>0&&p.y<cy.height()})",
    )
    page.click("#legend-toggle")
    page.uncheck('[data-filter-type="computer"]')
    assert graph(page, "cy.nodes(':visible').length") < 100
    assert graph(
        page, "cy.edges(':visible').every(e => e.source().visible() && e.target().visible())"
    )
    page.keyboard.press("Control+f")
    page.keyboard.type("192.168.1.12")
    page.keyboard.press("Enter")
    expect(page.locator("#node-ip")).to_have_value("192.168.1.12")
    assert graph(page, "cy.nodes(':visible').length") == 100
    assert graph(page, "cy.zoom()") >= 1
    page.fill("#node-search", "кАмЕрА")
    page.click("#search-results button")
    expect(page.locator("#node-device-type")).to_have_value("camera")
    page.keyboard.press("Escape")
    page.keyboard.press("f")
    assert graph(page, "cy.zoom()") < 1
    assert graph(page, "NetMapCanvas.dirtyCount()") == 0
    page.keyboard.press("m")
    expect(page.locator("#overview-map")).to_be_visible()
    page.click("#legend-toggle")
    page.keyboard.press("f")
    expect(page.locator("#legend")).to_be_hidden()
    expect(page.locator("#overview-map")).to_be_hidden()
    assert graph(page, "NetMapCanvas.graph()") == before
    page.keyboard.press("Shift+/")
    expect(page.locator("#shortcuts")).to_be_visible()


def test_autosave_failure_and_removed_node(editor):
    page = editor
    add(page, "server", 185, 140)
    add(page, "router", 440, 220)
    page.keyboard.press("Escape")
    old = graph(page, "cy.nodes()[0].position()")
    for i in range(2):
        x, y = point(page, i)
        drag(page, (x, y), (x + 40, y + 20))
    page.click("#node-delete")
    page.click("#confirm-submit")
    expect(page.locator("#save-status")).to_have_text("Не сохранено: 1")
    page.route("**/positions/", lambda route: route.fulfill(status=200, body="<html>"))
    page.check("#autosave-toggle")
    expect(page.locator("#save-status")).to_have_text("Ошибка записи")
    assert graph(page, "NetMapCanvas.dirtyCount()") == 1
    page.unroute("**/positions/")
    page.click("#save-positions")
    expect(page.locator("#save-status")).to_have_text("Сохранено")
    page.reload()
    ready(page)
    assert graph(page, "cy.nodes()[0].position()") == {"x": old["x"] + 40, "y": old["y"] + 20}


def test_drop_and_move_during_save(editor):
    page = editor
    page.drag_and_drop(
        '[data-device-type="access_point"]', "#cy", target_position={"x": 180, "y": 260}
    )
    page.wait_for_selector("#node-form")
    expect(page.locator("#node-device-type")).to_have_value("access_point")
    x, y = point(page, 0)
    page.mouse.move(x, y)
    expect(page.locator("#object-tip")).to_contain_text("Wi-Fi")
    page.evaluate("""() => {
      const request = window.fetch;
      window.writes = 0;
      window.fetch = async (url, options) => {
        if (url.endsWith('/positions/') && ++window.writes === 1) {
          await new Promise(resolve => { window.releaseWrite = resolve; });
        }
        return request(url, options);
      };
    }""")
    drag(page, (x, y), (x + 50, y))
    page.keyboard.press("Control+s")
    expect(page.locator("#save-status")).to_have_text("Сохраняю…")
    drag(page, (x + 50, y), (x + 100, y + 20))
    expected = graph(page, "cy.nodes()[0].position()")
    page.keyboard.press("Control+s")
    page.evaluate("window.releaseWrite()")
    expect(page.locator("#save-status")).to_have_text("Сохранено")
    assert page.evaluate("window.writes") == 2
    page.reload()
    ready(page)
    assert graph(page, "cy.nodes()[0].position()") == expected


def test_undo_after_lost_save_response(editor):
    page = editor
    add(page, "server", 220, 210)
    original = graph(page, "cy.nodes()[0].position()")
    x, y = point(page, 0)
    drag(page, (x, y), (x + 80, y + 110))

    def lose_response(route):
        response = route.fetch()
        assert response.json() == {"saved": 1}
        route.fulfill(status=200, json={"saved": 0})

    page.route("**/positions/", lose_response, times=1)
    page.keyboard.press("Control+s")
    expect(page.locator("#save-status")).to_have_text("Ошибка записи")
    page.keyboard.press("Control+z")
    expect(page.locator("#save-positions")).to_be_enabled()
    assert graph(page, "cy.nodes()[0].position()") == original
    assert graph(page, "NetMapCanvas.dirtyCount()") == 1
    page.click("#save-positions")
    expect(page.locator("#save-status")).to_have_text("Сохранено")
    page.reload()
    ready(page)
    assert graph(page, "cy.nodes()[0].position()") == original


def test_link_errors_and_safe_text(editor):
    page = editor
    add(page, "switch", 140, 180)
    add(page, "router", 475, 280)
    page.fill("#node-name", "<b>Маршрутизатор</b>")
    page.keyboard.press("Control+a")
    assert graph(page, "cy.$('.picked').length") == 1
    page.click("#node-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    assert graph(page, "cy.nodes()[1].data('name')") == "<b>Маршрутизатор</b>"
    page.fill("#node-search", "маршрутизатор")
    expect(page.locator("#search-results b")).to_have_count(0)
    page.keyboard.press("Escape")
    connect(page, 0, 1)
    page.click('[data-connection-type="wireless"]')
    page.mouse.click(*point(page, 1))
    page.mouse.click(*point(page, 1))
    expect(page.locator(".app-toast[data-level=error]").last).to_contain_text("другое устройство")
    page.mouse.click(*point(page, 0))
    expect(page.locator(".app-toast[data-level=error]").last).to_contain_text("уже существует")
    assert graph(page, "cy.edges().length") == 1
    page.keyboard.press("Escape")
    expect(page.locator("#brush-hint")).to_be_hidden()


def test_two_filled_maps_and_cascade(editor):
    page = editor
    add(page, "server", 175, 150)
    add(page, "switch", 415, 180)
    connect(page, 0, 1)
    first = graph(page, "NetMapCanvas.graph()")
    page.click(".back-link")
    page.click(".library-head button")
    page.fill("#map-form [name=name]", "Офис №2")
    page.click("#map-form [type=submit]")
    page.get_by_role("link", name="Офис №2", exact=True).click()
    page.wait_for_selector("#canvas-empty")
    assert graph(page, "cy.elements().length") == 0
    add(page, "cloud", 260, 310)
    add(page, "other", 440, 130)
    connect(page, 0, 1)
    second = graph(page, "NetMapCanvas.graph()")
    for kind in ("nodes", "links"):
        assert {obj["id"] for obj in first[kind]}.isdisjoint(obj["id"] for obj in second[kind])
    page.click(".back-link")
    page.get_by_role("link", name="Офис №1", exact=True).click()
    ready(page)
    assert graph(page, "NetMapCanvas.graph()") == first
    page.click(".back-link")
    card = page.locator(".map-card").filter(has_text="Офис №1")
    card.locator("[data-confirm-url]").click()
    expect(page.locator("#confirm-text")).to_contain_text("узлы (2) и связи (1)")
    page.click("#confirm-submit")
    expect(card).to_have_count(0)
    page.get_by_role("link", name="Офис №2", exact=True).click()
    ready(page)
    assert graph(page, "NetMapCanvas.graph()") == second


def test_draft_warning_and_save_after_edit(editor):
    page = editor
    add(page, "router", 235, 190)
    x, y = point(page, 0)
    drag(page, (x, y), (x + 80, y - 10))
    after = graph(page, "cy.nodes()[0].position()")
    page.keyboard.press("F2")
    expect(page.locator("#node-name")).to_be_focused()
    page.keyboard.insert_text("Шлюз")
    page.fill("#node-ip", "10.0.0.3")
    page.click("#node-form [type=submit]")
    expect(page.locator("#props-card.changed")).to_have_count(0)
    expect(page.locator("#save-status")).to_have_text("Не сохранено: 1")
    assert graph(page, "cy.nodes()[0].position()") == after
    dialogs = []

    def stay(dialog):
        dialogs.append(dialog.type)
        dialog.dismiss()

    page.once("dialog", stay)
    page.locator(".back-link").click()
    assert dialogs == ["beforeunload"]
    expect(page.locator("#node-form")).to_be_visible()
    page.keyboard.press("Control+s")
    expect(page.locator("#save-status")).to_have_text("Сохранено")
    page.reload()
    ready(page)
    assert graph(page, "cy.nodes()[0].position()") == after
    page.mouse.click(*point(page, 0))
    expect(page.locator("#node-ip")).to_have_value("10.0.0.3")
    expect(page.locator("#node-name")).to_have_value("Шлюз")


def test_group_including_hidden_links(maps):
    page = maps
    page.click(".map-name")
    ready(page)
    initial = graph(page, "NetMapCanvas.graph()")
    kinds = {item["device_type"] for item in initial["nodes"]}
    assert len(kinds) == 13
    expect(page.locator("[data-device-type]")).to_have_count(13)
    expect(page.locator("[data-filter-type]")).to_have_count(13)
    expect(page.locator("#node-device-type option")).to_have_count(13)
    page.click("#legend-toggle")
    page.uncheck('[data-filter-type="computer"]')
    page.keyboard.press("Escape")
    page.keyboard.press("Control+a")
    selected = set(graph(page, "cy.$('.picked').map(n => n.id())"))
    assert selected == {n["id"] for n in initial["nodes"] if n["device_type"] != "computer"}
    remaining = [
        edge
        for edge in initial["links"]
        if not {edge["node_a"], edge["node_b"]}.intersection(selected)
    ]
    page.keyboard.press("Delete")
    expect(page.locator("#confirm-text")).to_contain_text(f"удалено: {150 - len(remaining)}")
    page.click("#confirm-submit")
    page.wait_for_selector("#no-visible")
    assert graph(page, "cy.edges().length") == len(remaining)
    page.keyboard.press("Control+z")
    expect(page.locator("#no-visible")).to_be_hidden()
    page.click("#legend-toggle")
    page.click("#filter-reset")
    page.keyboard.press("Escape")
    page.keyboard.press("f")
    assert graph(
        page,
        "cy.nodes().every(n => {const p=n.renderedPosition();"
        "return p.x>0&&p.x<cy.width()-320&&p.y>0&&p.y<cy.height()})",
    )
    page.reload()
    ready(page)
    restored = graph(page, "NetMapCanvas.graph()")
    for kind in ("nodes", "links"):
        assert {v["id"]: v for v in initial[kind]} == {v["id"]: v for v in restored[kind]}


def test_second_session_cannot_access_graph(maps, live_server):
    maps.click(".map-name")
    ready(maps)
    graph_url = maps.locator("#canvas-config").evaluate("el => JSON.parse(el.textContent).graphUrl")
    before = maps.request.get(graph_url).json()
    ctx = maps.context.browser.new_context(base_url=live_server.url)
    try:
        second = ctx.new_page()
        second.goto("/")
        second.fill("#login-user", "demo2")
        second.fill("#login-password", "demo-pass-123")
        second.click("#login [type=submit]")
        second.wait_for_selector(".library-empty")
        headers = {"X-CSRFToken": second.locator("[name=csrf-token]").get_attribute("content")}
        assert ctx.request.get(maps.url).status == 404
        assert ctx.request.get(graph_url).status == 404
        node_url = f"/api/nodes/{before['nodes'][0]['id']}/"
        link_url = f"/api/links/{before['links'][0]['id']}/"
        for url in (node_url, link_url):
            change = ctx.request.patch(url, headers=headers, data={"description": "Чужая правка"})
            assert change.status == 404
            assert ctx.request.delete(url, headers=headers).status == 404
    finally:
        ctx.close()
    assert maps.request.get(graph_url).json() == before
