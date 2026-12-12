# Проверки JSON-эндпоинтов узлов

import json
import uuid

import pytest
from django.test import Client
from django.urls import reverse

from maps.models import Link, Node

pytestmark = pytest.mark.django_db


def node_body(**overrides):
    data = {"id": str(uuid.uuid4()), "name": "ПК-1", "device_type": "computer", "x": 10, "y": 20}
    data.update(overrides)
    return data


def create_url(network_map):
    return reverse("maps:api-node-create", args=[network_map.id])


def detail_url(node_id):
    return reverse("maps:api-node-detail", args=[node_id])


def post_json(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


def patch_json(client, url, data):
    return client.patch(url, data=json.dumps(data), content_type="application/json")


def foreign_node(other_map):
    return Node.objects.create(id=uuid.uuid4(), map=other_map, name="Чужой", x=0, y=0)


def test_anonymous_gets_401(client, network_map):
    response = post_json(client, create_url(network_map), node_body())
    assert response.status_code == 401
    assert response.json()["error"]
    assert not Node.objects.exists()


def test_wrong_method_gets_405(auth_client, network_map):
    assert auth_client.get(create_url(network_map)).status_code == 405


def test_create_node_returns_payload(auth_client, network_map):
    body = node_body(name="  Сервер  ", device_type="server", ip_address="10.0.0.1")
    response = post_json(auth_client, create_url(network_map), body)
    assert response.status_code == 201
    payload = response.json()
    assert payload["id"] == body["id"]
    assert payload["name"] == "Сервер"
    assert payload["device_type"] == "server"
    assert payload["ip_address"] == "10.0.0.1"
    assert Node.objects.get().map_id == network_map.id


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_coordinates_rejected(auth_client, network_map, value):
    response = post_json(auth_client, create_url(network_map), node_body(x=value))
    assert response.status_code == 400
    assert response.json()["error"]
    assert not Node.objects.exists()


def test_invalid_json_rejected(auth_client, network_map):
    response = auth_client.post(create_url(network_map), data="{", content_type="application/json")
    assert response.status_code == 400


def test_array_body_rejected(auth_client, network_map):
    response = auth_client.post(create_url(network_map), data="[]", content_type="application/json")
    assert response.status_code == 400


def test_field_errors_have_contract_format(auth_client, network_map):
    response = post_json(
        auth_client, create_url(network_map), node_body(name="   ", ip_address="abc")
    )
    assert response.status_code == 400
    errors = response.json()["errors"]
    assert set(errors) == {"name", "ip_address"}
    assert all(isinstance(text, str) for text in errors.values())


def test_duplicate_id_returns_409(auth_client, network_map, nodes):
    response = post_json(auth_client, create_url(network_map), node_body(id=str(nodes[0].id)))
    assert response.status_code == 409
    assert Node.objects.count() == 3


def test_create_in_foreign_map_returns_404(auth_client, other_map):
    response = post_json(auth_client, create_url(other_map), node_body())
    assert response.status_code == 404
    assert not Node.objects.exists()


def test_patch_changes_only_given_fields(auth_client, nodes):
    node = nodes[0]
    response = patch_json(auth_client, detail_url(node.id), {"name": "Новое"})
    assert response.status_code == 200
    assert response.json()["name"] == "Новое"
    node.refresh_from_db()
    assert node.name == "Новое"
    assert node.x == 0


def test_patch_foreign_node_returns_404(auth_client, other_map):
    node = foreign_node(other_map)
    response = patch_json(auth_client, detail_url(node.id), {"name": "Взлом"})
    assert response.status_code == 404
    node.refresh_from_db()
    assert node.name == "Чужой"


def test_patch_empty_body_rejected(auth_client, nodes):
    assert patch_json(auth_client, detail_url(nodes[0].id), {}).status_code == 400


def test_delete_returns_link_count(auth_client, network_map, nodes):
    first, second, third = nodes
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=second)
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=third)
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=second, node_b=third)

    response = auth_client.delete(detail_url(first.id))

    assert response.status_code == 200
    assert response.json() == {"deleted_links": 2}
    assert Link.objects.count() == 1
    assert Node.objects.count() == 2


def test_delete_foreign_node_returns_404(auth_client, other_map):
    node = foreign_node(other_map)
    assert auth_client.delete(detail_url(node.id)).status_code == 404
    assert Node.objects.filter(id=node.id).exists()


def test_api_requires_csrf(user, network_map):
    strict_client = Client(enforce_csrf_checks=True)
    strict_client.force_login(user)
    response = post_json(strict_client, create_url(network_map), node_body())
    assert response.status_code == 403
    assert not Node.objects.exists()


def test_csrf_header_accepted(user, network_map):
    strict_client = Client(enforce_csrf_checks=True)
    strict_client.force_login(user)
    token = str(strict_client.get(reverse("maps:list")).context["csrf_token"])
    response = strict_client.post(
        create_url(network_map),
        data=json.dumps(node_body()),
        content_type="application/json",
        headers={"x-csrftoken": token},
    )
    assert response.status_code == 201
