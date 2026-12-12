# Проверки сервиса связей

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from maps import services
from maps.models import ConnectionType, Link, Map, Node

pytestmark = pytest.mark.django_db


def node_in(map_obj, name="Узел"):
    return Node.objects.create(id=uuid.uuid4(), map=map_obj, name=name, x=0, y=0)


def make_link(user, network_map, first, second, **extra):
    return services.create_link(
        user,
        network_map.id,
        link_id=uuid.uuid4(),
        node_a=first.id,
        node_b=second.id,
        **extra,
    )


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_create_link_normalizes_pair(user, network_map, nodes, order):
    first, second = nodes[order[0]], nodes[order[1]]
    link = make_link(user, network_map, first, second)
    assert str(link.node_a_id) < str(link.node_b_id)
    assert {link.node_a_id, link.node_b_id} == {first.id, second.id}


def test_create_link_defaults_and_strip(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1], label="  ETH 1  ", description=" Порт ")
    assert link.connection_type == ConnectionType.WIRED
    assert link.label == "ETH 1"
    assert link.description == "Порт"


def test_create_link_rejects_self_loop(user, network_map, nodes):
    with pytest.raises(ValidationError) as error:
        make_link(user, network_map, nodes[0], nodes[0])
    assert "node_b" in error.value.message_dict
    assert not Link.objects.exists()


def test_duplicate_pair_rejected_in_both_orders(user, network_map, nodes):
    make_link(user, network_map, nodes[0], nodes[1])
    with pytest.raises(services.ConflictError):
        make_link(user, network_map, nodes[1], nodes[0])
    assert Link.objects.count() == 1


def test_create_link_rejects_node_from_own_other_map(user, network_map, nodes):
    stranger = node_in(Map.objects.create(owner=user, name="Вторая"))
    with pytest.raises(ValidationError) as error:
        make_link(user, network_map, nodes[0], stranger)
    assert "node_b" in error.value.message_dict
    assert not Link.objects.exists()


def test_create_link_rejects_foreign_node(user, network_map, nodes, other_map):
    with pytest.raises(services.NotFoundError):
        make_link(user, network_map, nodes[0], node_in(other_map))
    assert not Link.objects.exists()


def test_create_link_rejects_missing_node(user, network_map, nodes):
    missing = Node(id=uuid.uuid4(), map=network_map, name="Призрак", x=0, y=0)
    with pytest.raises(services.NotFoundError):
        make_link(user, network_map, nodes[0], missing)


def test_create_link_rejects_bad_endpoint_id(user, network_map, nodes):
    with pytest.raises(ValidationError) as error:
        services.create_link(
            user, network_map.id, link_id=uuid.uuid4(), node_a="не uuid", node_b=nodes[1].id
        )
    assert "node_a" in error.value.message_dict


def test_create_link_rejects_duplicate_id(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    with pytest.raises(services.ConflictError):
        services.create_link(
            user,
            network_map.id,
            link_id=link.id,
            node_a=nodes[1].id,
            node_b=nodes[2].id,
        )
    assert Link.objects.count() == 1


def test_create_link_rejects_foreign_map(user, other_map, nodes):
    with pytest.raises(services.NotFoundError):
        services.create_link(
            user, other_map.id, link_id=uuid.uuid4(), node_a=nodes[0].id, node_b=nodes[1].id
        )


def test_create_link_rejects_unknown_field(user, network_map, nodes):
    with pytest.raises(ValidationError) as error:
        make_link(user, network_map, nodes[0], nodes[1], owner="tester")
    assert "owner" in error.value.message_dict


def test_update_link_changes_fields(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    updated = services.update_link(
        user, link.id, connection_type="wireless", label="  Wi-Fi  ", description="Канал 6"
    )
    assert updated.connection_type == ConnectionType.WIRELESS
    assert updated.label == "Wi-Fi"
    assert updated.description == "Канал 6"


def test_update_link_replaces_endpoint(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    kept = link.node_a_id
    updated = services.update_link(user, link.id, node_b=str(nodes[2].id))
    assert {updated.node_a_id, updated.node_b_id} == {kept, nodes[2].id}
    assert str(updated.node_a_id) < str(updated.node_b_id)


def test_update_link_rejects_existing_pair(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    make_link(user, network_map, link.node_a, nodes[2])
    with pytest.raises(services.ConflictError):
        services.update_link(user, link.id, node_b=str(nodes[2].id))
    link.refresh_from_db()
    assert {link.node_a_id, link.node_b_id} == {nodes[0].id, nodes[1].id}


def test_update_link_rejects_self_loop(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    with pytest.raises(ValidationError):
        services.update_link(user, link.id, node_b=str(link.node_a_id))


def test_update_link_rejects_node_from_other_map(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    stranger = node_in(Map.objects.create(owner=user, name="Вторая"))
    with pytest.raises(ValidationError):
        services.update_link(user, link.id, node_a=str(stranger.id))


def test_update_link_rejects_empty_payload(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    with pytest.raises(ValidationError):
        services.update_link(user, link.id)


def test_update_link_rejects_foreign(user, network_map, nodes, other_user):
    link = make_link(user, network_map, nodes[0], nodes[1])
    with pytest.raises(services.NotFoundError):
        services.update_link(other_user, link.id, label="Взлом")
    link.refresh_from_db()
    assert link.label == ""


def test_delete_link_keeps_nodes(user, network_map, nodes):
    link = make_link(user, network_map, nodes[0], nodes[1])
    services.delete_link(user, link.id)
    assert not Link.objects.exists()
    assert Node.objects.count() == 3


def test_delete_link_rejects_foreign(user, network_map, nodes, other_user):
    link = make_link(user, network_map, nodes[0], nodes[1])
    with pytest.raises(services.NotFoundError):
        services.delete_link(other_user, link.id)
    assert Link.objects.filter(id=link.id).exists()


def test_link_changes_touch_map(user, network_map, nodes):
    old = timezone.now() - timedelta(days=1)
    make_link(user, network_map, nodes[0], nodes[1])
    Map.objects.filter(id=network_map.id).update(updated_at=old)

    services.update_link(user, Link.objects.get().id, label="Проверка")

    network_map.refresh_from_db()
    assert network_map.updated_at > old
