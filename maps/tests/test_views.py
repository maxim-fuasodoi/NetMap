# Проверки страниц карт и доступа

import uuid

import pytest
from django.test import Client
from django.urls import reverse

from maps import services
from maps.models import Link, Map, Node

pytestmark = pytest.mark.django_db


def test_list_requires_login(client):
    response = client.get(reverse("maps:list"))
    assert response.status_code == 302
    assert reverse("login") in response.url


def test_login_redirects_to_maps(client, user):
    response = client.post(reverse("login"), {"username": "tester", "password": "pass-12345"})
    assert response.status_code == 302
    assert response.url == reverse("maps:list")


def test_logout_requires_post(auth_client):
    assert auth_client.get(reverse("logout")).status_code == 405


@pytest.mark.parametrize("route", ["maps:new", "maps:edit", "maps:delete"])
def test_post_only_routes_reject_get(auth_client, network_map, route):
    args = [] if route == "maps:new" else [network_map.id]
    response = auth_client.get(reverse(route, args=args))
    assert response.status_code == 405


def test_list_shows_only_own_maps(auth_client, network_map, other_map):
    response = auth_client.get(reverse("maps:list"))
    assert response.status_code == 200
    assert [item.id for item in response.context["maps"]] == [network_map.id]


def test_list_shows_node_count(auth_client, nodes):
    response = auth_client.get(reverse("maps:list"))
    assert list(response.context["maps"])[0].nodes_count == 3


def test_create_map_via_post(auth_client, user):
    response = auth_client.post(
        reverse("maps:new"), {"name": "  Новая  ", "description": " Этаж 3 "}
    )
    assert response.status_code == 302
    map_obj = Map.objects.get()
    assert map_obj.name == "Новая"
    assert map_obj.description == "Этаж 3"
    assert map_obj.owner == user


def test_create_map_rejects_blank_name(auth_client):
    response = auth_client.post(reverse("maps:new"), {"name": "   ", "description": ""})
    assert response.status_code == 200
    assert response.context["form"].errors["name"]
    assert response.context["modal_open"] is True
    assert not Map.objects.exists()


def test_edit_map_via_post(auth_client, network_map):
    response = auth_client.post(
        reverse("maps:edit", args=[network_map.id]), {"name": "Склад", "description": "Готово"}
    )
    assert response.status_code == 302
    network_map.refresh_from_db()
    assert network_map.name == "Склад"
    assert network_map.description == "Готово"


@pytest.mark.parametrize("name", ["Взлом", ""])
def test_edit_foreign_map_returns_404(auth_client, other_map, name):
    response = auth_client.post(
        reverse("maps:edit", args=[other_map.id]), {"name": name, "description": ""}
    )
    assert response.status_code == 404
    other_map.refresh_from_db()
    assert other_map.name == "Чужая карта"


def test_delete_map_via_post(auth_client, network_map, other_map, nodes):
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[0], node_b=nodes[1])
    foreign = Node.objects.create(id=uuid.uuid4(), map=other_map, name="Чужой", x=0, y=0)

    response = auth_client.post(reverse("maps:delete", args=[network_map.id]))

    assert response.status_code == 302
    assert not Map.objects.filter(id=network_map.id).exists()
    assert not Node.objects.filter(map_id=network_map.id).exists()
    assert not Link.objects.filter(map_id=network_map.id).exists()
    assert Node.objects.filter(id=foreign.id).exists()


def test_delete_foreign_map_returns_404(auth_client, other_map):
    response = auth_client.post(reverse("maps:delete", args=[other_map.id]))
    assert response.status_code == 404
    assert Map.objects.filter(id=other_map.id).exists()


def test_post_requires_csrf(user):
    strict_client = Client(enforce_csrf_checks=True)
    strict_client.force_login(user)
    response = strict_client.post(reverse("maps:new"), {"name": "Без токена"})
    assert response.status_code == 403
    assert not Map.objects.exists()


def test_user_text_is_escaped(auth_client, user):
    services.create_map(user, name="<b>Офис</b>")
    content = auth_client.get(reverse("maps:list")).content.decode()
    assert "<b>Офис</b>" not in content
    assert "&lt;b&gt;Офис&lt;/b&gt;" in content
