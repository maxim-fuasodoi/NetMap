# Проверки JSON-эндпоинтов связей

import json
import uuid

import pytest
from django.test import Client
from django.urls import reverse

from maps import services
from maps.models import Link, Map, Node

pytestmark = pytest.mark.django_db


def link_body(nodes_pair, **overrides):
    data = {
        "id": str(uuid.uuid4()),
        "node_a": str(nodes_pair[0].id),
        "node_b": str(nodes_pair[1].id),
        "connection_type": "wired",
        "label": "",
        "description": "",
    }
    data.update(overrides)
    return data


def create_url(network_map):
    return reverse("maps:api-link-create", args=[network_map.id])


def detail_url(link_id):
    return reverse("maps:api-link-detail", args=[link_id])


def post_json(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


def patch_json(client, url, data):
    return client.patch(url, data=json.dumps(data), content_type="application/json")


def test_anonymous_gets_401(client, network_map, nodes):
    response = post_json(client, create_url(network_map), link_body((nodes[0], nodes[1])))
    assert response.status_code == 401
    assert response.json()["error"]
    assert not Link.objects.exists()


def test_wrong_method_gets_405(auth_client, network_map):
    assert auth_client.get(create_url(network_map)).status_code == 405


def test_create_link_returns_payload(auth_client, network_map, nodes):
    response = post_json(auth_client, create_url(network_map), link_body((nodes[0], nodes[1])))
    assert response.status_code == 201
    payload = response.json()
    assert payload["connection_type"] == "wired"
    assert payload["label"] == ""
    assert {payload["node_a"], payload["node_b"]} == {str(nodes[0].id), str(nodes[1].id)}
    assert Link.objects.get().map_id == network_map.id


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_create_link_normalizes_pair(auth_client, network_map, nodes, order):
    body = link_body((nodes[order[0]], nodes[order[1]]))
    payload = post_json(auth_client, create_url(network_map), body).json()
    assert payload["node_a"] < payload["node_b"]


def test_self_loop_rejected(auth_client, network_map, nodes):
    response = post_json(auth_client, create_url(network_map), link_body((nodes[0], nodes[0])))
    assert response.status_code == 400
    assert "node_b" in response.json()["errors"]
    assert not Link.objects.exists()


def test_duplicate_pair_rejected_in_both_orders(auth_client, network_map, nodes):
    post_json(auth_client, create_url(network_map), link_body((nodes[0], nodes[1])))
    response = post_json(auth_client, create_url(network_map), link_body((nodes[1], nodes[0])))
    assert response.status_code == 409
    assert Link.objects.count() == 1


def test_link_between_own_maps_rejected(auth_client, user, network_map, nodes):
    second_map = Map.objects.create(owner=user, name="Вторая")
    stranger = Node.objects.create(id=uuid.uuid4(), map=second_map, name="Чужой", x=0, y=0)
    response = post_json(auth_client, create_url(network_map), link_body((nodes[0], stranger)))
    assert response.status_code == 400
    assert "node_b" in response.json()["errors"]
    assert not Link.objects.exists()


def test_link_with_foreign_node_returns_404(auth_client, network_map, nodes, other_map):
    foreign = Node.objects.create(id=uuid.uuid4(), map=other_map, name="Чужой", x=0, y=0)
    assert (
        post_json(auth_client, create_url(network_map), link_body((nodes[0], foreign))).status_code
        == 404
    )
    assert not Link.objects.exists()


def test_create_in_foreign_map_returns_404(auth_client, other_map, nodes):
    response = post_json(auth_client, create_url(other_map), link_body((nodes[0], nodes[1])))
    assert response.status_code == 404
    assert not Link.objects.exists()


def test_field_errors_have_contract_format(auth_client, network_map, nodes):
    response = post_json(
        auth_client,
        create_url(network_map),
        link_body((nodes[0], nodes[1]), connection_type="optical", label="я" * 101),
    )
    assert response.status_code == 400
    errors = response.json()["errors"]
    assert set(errors) == {"connection_type", "label"}
    assert all(isinstance(text, str) for text in errors.values())


def test_create_missing_endpoint_rejected(auth_client, network_map, nodes):
    body = link_body((nodes[0], nodes[1]))
    del body["node_b"]
    response = post_json(auth_client, create_url(network_map), body)
    assert response.status_code == 400
    assert "node_b" in response.json()["errors"]


def test_duplicate_link_id_returns_409(auth_client, network_map, nodes):
    body = link_body((nodes[0], nodes[1]))
    post_json(auth_client, create_url(network_map), body)
    response = post_json(
        auth_client, create_url(network_map), link_body((nodes[1], nodes[2]), id=body["id"])
    )
    assert response.status_code == 409
    assert Link.objects.count() == 1


def test_patch_link_changes_fields(auth_client, network_map, nodes):
    created = post_json(
        auth_client, create_url(network_map), link_body((nodes[0], nodes[1]))
    ).json()
    response = patch_json(
        auth_client,
        detail_url(created["id"]),
        {"connection_type": "wireless", "label": "Wi-Fi", "description": "Канал 6"},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["connection_type"] == "wireless"
    assert result["label"] == "Wi-Fi"
    assert result["description"] == "Канал 6"


def test_patch_link_replaces_endpoint(auth_client, network_map, nodes):
    created = post_json(
        auth_client, create_url(network_map), link_body((nodes[0], nodes[1]))
    ).json()
    kept = created["node_a"]
    response = patch_json(auth_client, detail_url(created["id"]), {"node_b": str(nodes[2].id)})
    assert response.status_code == 200
    result = response.json()
    assert {result["node_a"], result["node_b"]} == {kept, str(nodes[2].id)}
    assert result["node_a"] < result["node_b"]


def test_patch_foreign_link_returns_404(client, user, other_user, network_map, nodes):
    link = services.create_link(
        user, network_map.id, link_id=uuid.uuid4(), node_a=nodes[0].id, node_b=nodes[1].id
    )
    client.force_login(other_user)
    response = patch_json(client, detail_url(link.id), {"label": "Взлом"})
    assert response.status_code == 404
    link.refresh_from_db()
    assert link.label == ""


def test_delete_link_keeps_nodes(auth_client, network_map, nodes):
    created = post_json(
        auth_client, create_url(network_map), link_body((nodes[0], nodes[1]))
    ).json()
    response = auth_client.delete(detail_url(created["id"]))
    assert response.status_code == 200
    assert not Link.objects.exists()
    assert Node.objects.count() == 3


def test_delete_foreign_link_returns_404(client, user, other_user, network_map, nodes):
    link = services.create_link(
        user, network_map.id, link_id=uuid.uuid4(), node_a=nodes[0].id, node_b=nodes[1].id
    )
    client.force_login(other_user)
    assert client.delete(detail_url(link.id)).status_code == 404
    assert Link.objects.filter(id=link.id).exists()


def test_api_requires_csrf(user, network_map, nodes):
    strict_client = Client(enforce_csrf_checks=True)
    strict_client.force_login(user)
    response = post_json(strict_client, create_url(network_map), link_body((nodes[0], nodes[1])))
    assert response.status_code == 403
    assert not Link.objects.exists()
