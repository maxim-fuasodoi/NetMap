# Проверки сервиса узлов

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from maps import services
from maps.models import DeviceType, Link, Map, Node

pytestmark = pytest.mark.django_db


def node_payload(**overrides):
    data = {
        "name": "Компьютер бухгалтера",
        "device_type": DeviceType.COMPUTER,
        "ip_address": "192.168.1.10",
        "description": "Кабинет 204",
        "x": 120.5,
        "y": -40,
    }
    data.update(overrides)
    return data


def foreign_node(other_map):
    return Node.objects.create(id=uuid.uuid4(), map=other_map, name="Чужой", x=0, y=0)


def test_create_node_strips_and_defaults(user, network_map):
    node = services.create_node(
        user, network_map.id, node_id=uuid.uuid4(), name="  Сервер  ", x=0, y=0
    )
    assert node.name == "Сервер"
    assert node.device_type == DeviceType.COMPUTER
    assert node.ip_address is None
    assert node.description == ""


@pytest.mark.parametrize("ip", ["192.168.1.10", "10.0.0.1", "2001:db8::1", "::1"])
def test_create_node_accepts_valid_ip(user, network_map, ip):
    node = services.create_node(
        user, network_map.id, node_id=uuid.uuid4(), **node_payload(ip_address=ip)
    )
    assert node.ip_address == ip


@pytest.mark.parametrize("ip", ["", "   ", None])
def test_create_node_empty_ip_is_null(user, network_map, ip):
    node = services.create_node(
        user, network_map.id, node_id=uuid.uuid4(), **node_payload(ip_address=ip)
    )
    assert node.ip_address is None


@pytest.mark.parametrize("ip", ["256.0.0.1", "192.168.1", "abc", "2001:db8:::1", 10])
def test_create_node_rejects_bad_ip(user, network_map, ip):
    with pytest.raises(ValidationError) as error:
        services.create_node(
            user, network_map.id, node_id=uuid.uuid4(), **node_payload(ip_address=ip)
        )
    assert "ip_address" in error.value.message_dict
    assert not Node.objects.exists()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "12", True, None])
def test_create_node_rejects_bad_coordinates(user, network_map, value):
    with pytest.raises(ValidationError) as error:
        services.create_node(user, network_map.id, node_id=uuid.uuid4(), **node_payload(x=value))
    assert "x" in error.value.message_dict
    assert not Node.objects.exists()


def test_create_node_rejects_unknown_device_type(user, network_map):
    with pytest.raises(ValidationError) as error:
        services.create_node(
            user, network_map.id, node_id=uuid.uuid4(), **node_payload(device_type="unknown")
        )
    assert "device_type" in error.value.message_dict


def test_create_node_rejects_duplicate_id(user, network_map, nodes):
    with pytest.raises(services.ConflictError):
        services.create_node(user, network_map.id, node_id=nodes[0].id, **node_payload())
    assert Node.objects.count() == 3


def test_create_node_rejects_bad_id(user, network_map):
    with pytest.raises(ValidationError):
        services.create_node(user, network_map.id, node_id="не uuid", **node_payload())
    assert not Node.objects.exists()


def test_create_node_rejects_foreign_map(user, other_map):
    with pytest.raises(services.NotFoundError):
        services.create_node(user, other_map.id, node_id=uuid.uuid4(), **node_payload())
    assert not Node.objects.exists()


def test_get_node_rejects_foreign(user, other_map):
    with pytest.raises(services.NotFoundError):
        services.get_node(user, foreign_node(other_map).id)


def test_update_node_changes_only_given_fields(user, nodes):
    node = nodes[0]
    updated = services.update_node(user, node.id, name="  Новое имя  ")
    assert updated.name == "Новое имя"
    assert updated.device_type == node.device_type
    assert updated.x == node.x
    assert updated.y == node.y


def test_update_node_clears_ip(user, nodes):
    services.update_node(user, nodes[0].id, ip_address="10.0.0.5")
    node = services.update_node(user, nodes[0].id, ip_address="")
    assert node.ip_address is None


def test_update_node_rejects_unknown_field(user, nodes):
    with pytest.raises(ValidationError) as error:
        services.update_node(user, nodes[0].id, owner="tester")
    assert "owner" in error.value.message_dict


def test_update_node_rejects_empty_payload(user, nodes):
    with pytest.raises(ValidationError):
        services.update_node(user, nodes[0].id)


def test_update_node_rejects_foreign(user, other_map):
    node = foreign_node(other_map)
    with pytest.raises(services.NotFoundError):
        services.update_node(user, node.id, name="Взлом")
    node.refresh_from_db()
    assert node.name == "Чужой"


def test_delete_node_removes_only_its_links(user, network_map, nodes):
    first, second, third = nodes
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=second)
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=third)
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=second, node_b=third)

    removed = services.delete_node(user, first.id)

    assert removed == 2
    assert Link.objects.count() == 1
    assert Node.objects.count() == 2


def test_delete_node_without_links(user, nodes):
    assert services.delete_node(user, nodes[0].id) == 0
    assert Node.objects.count() == 2


def test_delete_node_rejects_foreign(user, other_map):
    node = foreign_node(other_map)
    with pytest.raises(services.NotFoundError):
        services.delete_node(user, node.id)
    assert Node.objects.filter(id=node.id).exists()


def test_node_changes_touch_map(user, network_map, nodes):
    old = timezone.now() - timedelta(days=1)
    Map.objects.filter(id=network_map.id).update(updated_at=old)

    services.update_node(user, nodes[0].id, name="Проверка")

    network_map.refresh_from_db()
    assert network_map.updated_at > old
