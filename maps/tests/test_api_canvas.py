# Проверки API холста: граф, позиции, восстановление узла

import json
import uuid
from datetime import timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from maps import services
from maps.models import Link, Map, Node

pytestmark = pytest.mark.django_db


def post_json(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


def graph_url(network_map):
    return reverse("maps:api-graph", args=[network_map.id])


def positions_url(network_map):
    return reverse("maps:api-positions", args=[network_map.id])


def restore_url(network_map):
    return reverse("maps:api-restore-node", args=[network_map.id])


def node_snapshot(node):
    return {
        "id": str(node.id),
        "name": node.name,
        "device_type": node.device_type,
        "ip_address": node.ip_address,
        "description": node.description,
        "x": node.x,
        "y": node.y,
    }


def link_snapshot(link):
    return {
        "id": str(link.id),
        "node_a": str(link.node_a_id),
        "node_b": str(link.node_b_id),
        "connection_type": link.connection_type,
        "label": link.label,
        "description": link.description,
    }


def test_graph_requires_login(client, network_map):
    assert client.get(graph_url(network_map)).status_code == 401


def test_restore_requires_login(client, network_map):
    response = post_json(client, restore_url(network_map), {"node": {}, "links": []})
    assert response.status_code == 401


def test_graph_of_empty_map(auth_client, network_map):
    response = auth_client.get(graph_url(network_map))
    assert response.status_code == 200
    payload = response.json()
    assert payload["map"] == {"id": str(network_map.id), "name": "Офис", "description": ""}
    assert payload["nodes"] == []
    assert payload["links"] == []


def test_graph_returns_full_payload(auth_client, user, network_map, nodes):
    link = services.create_link(
        user,
        network_map.id,
        link_id=uuid.uuid4(),
        node_a=nodes[0].id,
        node_b=nodes[1].id,
        label="Магистраль",
    )
    response = auth_client.get(graph_url(network_map))
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["nodes"]) == 3
    node_item = next(item for item in payload["nodes"] if item["id"] == str(nodes[0].id))
    assert node_item["name"] == "Узел 1"
    assert node_item["device_type"] == "computer"
    assert node_item["x"] == 0
    assert len(payload["links"]) == 1
    link_item = payload["links"][0]
    assert link_item["id"] == str(link.id)
    assert {link_item["node_a"], link_item["node_b"]} == {str(nodes[0].id), str(nodes[1].id)}
    assert link_item["label"] == "Магистраль"


def test_graph_of_foreign_map_returns_404(auth_client, other_map):
    assert auth_client.get(graph_url(other_map)).status_code == 404


def test_graph_queries_are_flat(user, network_map, django_assert_num_queries):
    created = []
    for index in range(10):
        created.append(
            services.create_node(
                user, network_map.id, node_id=uuid.uuid4(), name=f"Узел {index}", x=index * 10, y=0
            )
        )
    for index in range(9):
        services.create_link(
            user,
            network_map.id,
            link_id=uuid.uuid4(),
            node_a=created[index].id,
            node_b=created[index + 1].id,
        )

    with django_assert_num_queries(3):
        _, nodes_qs, links_qs = services.get_graph(user, network_map.id)
        assert len(list(nodes_qs)) == 10
        assert len(list(links_qs)) == 9


def test_positions_batch_save(auth_client, network_map, nodes):
    first, second, _ = nodes
    body = {
        "positions": [
            {"id": str(first.id), "x": 100.5, "y": -20},
            {"id": str(second.id), "x": 0, "y": 0},
        ]
    }
    response = post_json(auth_client, positions_url(network_map), body)
    assert response.status_code == 200
    assert response.json() == {"saved": 2}
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.x, first.y) == (100.5, -20)
    assert (second.x, second.y) == (0, 0)


def test_positions_touch_map(user, network_map, nodes):
    old = timezone.now() - timedelta(days=1)
    Map.objects.filter(id=network_map.id).update(updated_at=old)

    services.update_positions(user, network_map.id, [{"id": str(nodes[0].id), "x": 1, "y": 2}])

    network_map.refresh_from_db()
    assert network_map.updated_at > old


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_positions_reject_non_finite_and_save_nothing(auth_client, network_map, nodes, bad_value):
    first = nodes[0]
    body = {"positions": [{"id": str(first.id), "x": bad_value, "y": 50}]}
    response = post_json(auth_client, positions_url(network_map), body)
    assert response.status_code == 400
    first.refresh_from_db()
    assert (first.x, first.y) == (0, 0)


def test_positions_unknown_node_saves_nothing(auth_client, network_map, nodes):
    first = nodes[0]
    body = {
        "positions": [
            {"id": str(first.id), "x": 50, "y": 50},
            {"id": str(uuid.uuid4()), "x": 0, "y": 0},
        ]
    }
    response = post_json(auth_client, positions_url(network_map), body)
    assert response.status_code == 404
    first.refresh_from_db()
    assert (first.x, first.y) == (0, 0)


def test_positions_node_from_other_map(auth_client, user, network_map):
    second_map = Map.objects.create(owner=user, name="Вторая")
    other_node = services.create_node(
        user, second_map.id, node_id=uuid.uuid4(), name="Чужой", x=0, y=0
    )
    body = {"positions": [{"id": str(other_node.id), "x": 5, "y": 5}]}
    assert post_json(auth_client, positions_url(network_map), body).status_code == 404


def test_positions_foreign_map_returns_404(auth_client, other_map, nodes):
    body = {"positions": [{"id": str(nodes[0].id), "x": 5, "y": 5}]}
    assert post_json(auth_client, positions_url(other_map), body).status_code == 404


def test_positions_missing_coordinate_rejected(auth_client, network_map, nodes):
    body = {"positions": [{"id": str(nodes[0].id), "x": 5}]}
    assert post_json(auth_client, positions_url(network_map), body).status_code == 400


def test_positions_not_a_list_rejected(auth_client, network_map):
    body = {"positions": {"id": "объект вместо списка"}}
    assert post_json(auth_client, positions_url(network_map), body).status_code == 400


def test_positions_missing_key_rejected(auth_client, network_map):
    assert post_json(auth_client, positions_url(network_map), {}).status_code == 400


def test_positions_empty_list_ok(auth_client, network_map):
    response = post_json(auth_client, positions_url(network_map), {"positions": []})
    assert response.status_code == 200
    assert response.json() == {"saved": 0}


def test_positions_duplicate_ids_last_wins(auth_client, network_map, nodes):
    first = nodes[0]
    body = {
        "positions": [
            {"id": str(first.id), "x": 10, "y": 10},
            {"id": str(first.id), "x": 20, "y": 20},
        ]
    }
    response = post_json(auth_client, positions_url(network_map), body)
    assert response.json() == {"saved": 1}
    first.refresh_from_db()
    assert (first.x, first.y) == (20, 20)


def test_positions_require_csrf(user, network_map):
    strict_client = Client(enforce_csrf_checks=True)
    strict_client.force_login(user)
    response = post_json(strict_client, positions_url(network_map), {"positions": []})
    assert response.status_code == 403


def test_restore_node_with_links(auth_client, user, network_map, nodes):
    first, second, third = nodes
    link_one = services.create_link(
        user,
        network_map.id,
        link_id=uuid.uuid4(),
        node_a=first.id,
        node_b=second.id,
        label="Линия 1",
    )
    link_two = services.create_link(
        user,
        network_map.id,
        link_id=uuid.uuid4(),
        node_a=first.id,
        node_b=third.id,
        connection_type="wireless",
    )
    body = {
        "node": node_snapshot(first),
        "links": [link_snapshot(link_one), link_snapshot(link_two)],
    }

    services.delete_node(user, first.id)
    assert not Node.objects.filter(id=first.id).exists()
    assert not Link.objects.exists()

    response = post_json(auth_client, restore_url(network_map), body)

    assert response.status_code == 201
    payload = response.json()
    assert payload["node"]["id"] == str(first.id)
    assert payload["node"]["name"] == "Узел 1"
    assert payload["skipped_links"] == 0
    assert {item["id"] for item in payload["links"]} == {str(link_one.id), str(link_two.id)}
    for item in payload["links"]:
        assert item["node_a"] < item["node_b"]

    restored = Node.objects.get(id=first.id)
    assert restored.device_type == first.device_type
    assert (restored.x, restored.y) == (first.x, first.y)
    assert Link.objects.get(id=link_two.id).connection_type == "wireless"


def test_restore_skips_link_with_missing_endpoint(auth_client, user, network_map, nodes):
    first, second, _ = nodes
    survivor = services.create_node(
        user, network_map.id, node_id=uuid.uuid4(), name="Выживший", x=300, y=0
    )
    link_alive = services.create_link(
        user, network_map.id, link_id=uuid.uuid4(), node_a=first.id, node_b=survivor.id
    )
    link_dead = services.create_link(
        user, network_map.id, link_id=uuid.uuid4(), node_a=first.id, node_b=second.id
    )
    body = {
        "node": node_snapshot(first),
        "links": [link_snapshot(link_alive), link_snapshot(link_dead)],
    }

    services.delete_node(user, first.id)
    services.delete_node(user, second.id)

    response = post_json(auth_client, restore_url(network_map), body)

    assert response.status_code == 201
    payload = response.json()
    assert payload["skipped_links"] == 1
    assert [item["id"] for item in payload["links"]] == [str(link_alive.id)]
    assert Link.objects.count() == 1


def test_restore_existing_node_returns_409(auth_client, network_map, nodes):
    body = {"node": node_snapshot(nodes[0]), "links": []}
    response = post_json(auth_client, restore_url(network_map), body)
    assert response.status_code == 409
    assert Node.objects.count() == 3


def test_restore_foreign_map_returns_404(auth_client, other_map, nodes):
    body = {"node": node_snapshot(nodes[0]), "links": []}
    assert post_json(auth_client, restore_url(other_map), body).status_code == 404


def test_restore_invalid_node_data_returns_400(auth_client, network_map):
    body = {"node": {"id": str(uuid.uuid4()), "name": "   ", "x": 0, "y": 0}, "links": []}
    response = post_json(auth_client, restore_url(network_map), body)
    assert response.status_code == 400
    assert not Node.objects.exists()


def test_restore_rejects_bad_node_id(auth_client, network_map):
    body = {"node": {"id": "не-uuid", "name": "Узел", "x": 0, "y": 0}, "links": []}
    assert post_json(auth_client, restore_url(network_map), body).status_code == 400


def test_restore_rejects_non_object_node(auth_client, network_map):
    body = {"node": [], "links": []}
    assert post_json(auth_client, restore_url(network_map), body).status_code == 400


def test_restore_rejects_non_list_links(auth_client, network_map):
    body = {"node": {"id": str(uuid.uuid4()), "name": "Узел", "x": 0, "y": 0}, "links": {}}
    assert post_json(auth_client, restore_url(network_map), body).status_code == 400


def test_restore_skips_unrelated_link(auth_client, user, network_map, nodes):
    first, second, third = nodes
    unrelated = services.create_link(
        user, network_map.id, link_id=uuid.uuid4(), node_a=second.id, node_b=third.id
    )
    body = {"node": node_snapshot(first), "links": [link_snapshot(unrelated)]}

    services.delete_node(user, first.id)

    response = post_json(auth_client, restore_url(network_map), body)

    payload = response.json()
    assert payload["skipped_links"] == 1
    assert payload["links"] == []
    assert Link.objects.count() == 1
    assert Link.objects.get().id == unrelated.id


def test_restore_skips_link_with_bad_id(auth_client, user, network_map, nodes):
    first, second, _ = nodes
    body = {
        "node": node_snapshot(first),
        "links": [
            {
                "id": "не-uuid",
                "node_a": str(first.id),
                "node_b": str(second.id),
                "connection_type": "wired",
                "label": "",
                "description": "",
            }
        ],
    }
    services.delete_node(user, first.id)
    response = post_json(auth_client, restore_url(network_map), body)
    assert response.json()["skipped_links"] == 1


def test_restore_bad_link_data_rolls_back(auth_client, user, network_map, nodes):
    first, second, _ = nodes
    bad_link = {
        "id": str(uuid.uuid4()),
        "node_a": str(first.id),
        "node_b": str(second.id),
        "connection_type": "оптика",
        "label": "",
        "description": "",
    }
    body = {"node": node_snapshot(first), "links": [bad_link]}
    services.delete_node(user, first.id)

    response = post_json(auth_client, restore_url(network_map), body)

    assert response.status_code == 400
    assert not Node.objects.filter(id=first.id).exists()
