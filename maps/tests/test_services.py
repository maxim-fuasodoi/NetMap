# Проверки сервиса карт

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db.models.signals import post_delete
from django.utils import timezone

from maps import services
from maps.models import Link, Map, Node

pytestmark = pytest.mark.django_db


def test_create_map_strips_text(user):
    map_obj = services.create_map(user, name="  Офис  ", description="  Этаж 2  ")
    assert map_obj.name == "Офис"
    assert map_obj.description == "Этаж 2"


@pytest.mark.parametrize("name", ["", "   ", "я" * 101])
def test_create_map_rejects_bad_name(user, name):
    with pytest.raises(ValidationError) as error:
        services.create_map(user, name=name)
    assert "name" in error.value.message_dict
    assert not Map.objects.exists()


def test_create_map_rejects_long_description(user):
    with pytest.raises(ValidationError) as error:
        services.create_map(user, name="Офис", description="я" * 2001)
    assert "description" in error.value.message_dict
    assert not Map.objects.exists()


def test_list_maps_counts_and_isolation(user, network_map, other_map, nodes):
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[0], node_b=nodes[1])
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[1], node_b=nodes[2])
    Node.objects.create(id=uuid.uuid4(), map=other_map, name="Чужой", x=0, y=0)

    maps = list(services.list_maps(user))

    assert [item.id for item in maps] == [network_map.id]
    assert maps[0].nodes_count == 3
    assert maps[0].links_count == 2


def test_counts_for_filled_and_empty_maps(user, network_map, nodes, django_assert_num_queries):
    empty = services.create_map(user, name="Новая")
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[0], node_b=nodes[1])
    with django_assert_num_queries(1):
        counts = {m.id: (m.nodes_count, m.links_count) for m in services.list_maps(user)}
    assert counts == {network_map.id: (3, 1), empty.id: (0, 0)}


def test_get_map_rejects_foreign(user, other_map):
    with pytest.raises(services.NotFoundError):
        services.get_map(user, other_map.id)


def test_get_map_rejects_missing(user):
    with pytest.raises(services.NotFoundError):
        services.get_map(user, uuid.uuid4())


def test_update_map_changes_fields_and_timestamp(user, network_map):
    old = timezone.now() - timedelta(days=1)
    Map.objects.filter(id=network_map.id).update(updated_at=old)

    updated = services.update_map(user, network_map.id, name="  Склад  ", description="Готово")

    assert updated.name == "Склад"
    assert updated.description == "Готово"
    assert updated.updated_at > old


def test_update_map_rejects_foreign(user, other_map):
    with pytest.raises(services.NotFoundError):
        services.update_map(user, other_map.id, name="Взлом", description="")
    other_map.refresh_from_db()
    assert other_map.name == "Чужая карта"


def test_delete_map_removes_only_own_data(user, network_map, other_map, nodes):
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[0], node_b=nodes[1])
    foreign_nodes = [
        Node.objects.create(id=uuid.uuid4(), map=other_map, name=f"Чужой {index}", x=0, y=0)
        for index in range(2)
    ]
    Link.objects.create(
        id=uuid.uuid4(), map=other_map, node_a=foreign_nodes[0], node_b=foreign_nodes[1]
    )

    services.delete_map(user, network_map.id)

    assert not Map.objects.filter(id=network_map.id).exists()
    assert Node.objects.filter(map=network_map).count() == 0
    assert Link.objects.filter(map=network_map).count() == 0
    assert Node.objects.filter(map=other_map).count() == 2
    assert Link.objects.filter(map=other_map).count() == 1


def test_delete_map_rejects_foreign(user, other_map):
    with pytest.raises(services.NotFoundError):
        services.delete_map(user, other_map.id)
    assert Map.objects.filter(id=other_map.id).exists()


def test_delete_map_is_atomic(user, network_map, nodes):
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[0], node_b=nodes[1])

    def fail_on_node_delete(sender, **kwargs):
        raise RuntimeError("сбой посередине удаления")

    post_delete.connect(fail_on_node_delete, sender=Node)
    try:
        with pytest.raises(RuntimeError):
            services.delete_map(user, network_map.id)
    finally:
        post_delete.disconnect(fail_on_node_delete, sender=Node)

    assert Map.objects.filter(id=network_map.id).exists()
    assert Node.objects.filter(map=network_map).count() == 3
    assert Link.objects.filter(map=network_map).count() == 1
