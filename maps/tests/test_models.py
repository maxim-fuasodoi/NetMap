# Проверки моделей и ограничений БД

import uuid

import pytest
from django.db import IntegrityError, transaction

from maps.models import Link, Map, Node

pytestmark = pytest.mark.django_db


def test_map_gets_uuid4(network_map):
    assert isinstance(network_map.id, uuid.UUID)
    assert network_map.id.version == 4


def test_self_loop_rejected(network_map, nodes):
    node = nodes[0]
    with pytest.raises(IntegrityError), transaction.atomic():
        Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=node, node_b=node)


@pytest.mark.parametrize("reverse", [True, False])
def test_duplicate_pair_rejected(network_map, nodes, reverse):
    first, second = sorted(nodes[:2], key=lambda node: str(node.id))
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=second)
    if reverse:
        first, second = second, first
    with pytest.raises(IntegrityError), transaction.atomic():
        Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=second)


def test_deleting_node_removes_only_its_links(network_map, nodes):
    first, second, third = nodes
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=first, node_b=second)
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=second, node_b=third)

    first.delete()

    assert Link.objects.count() == 1
    assert Node.objects.filter(id__in=[second.id, third.id]).count() == 2


def test_deleting_map_keeps_other_map(network_map, other_map, nodes):
    Link.objects.create(id=uuid.uuid4(), map=network_map, node_a=nodes[0], node_b=nodes[1])
    foreign_nodes = [
        Node.objects.create(id=uuid.uuid4(), map=other_map, name=f"Чужой {index}", x=0, y=0)
        for index in range(2)
    ]
    Link.objects.create(
        id=uuid.uuid4(), map=other_map, node_a=foreign_nodes[0], node_b=foreign_nodes[1]
    )

    network_map.delete()

    assert not Map.objects.filter(id=network_map.id).exists()
    assert Node.objects.filter(map=other_map).count() == 2
    assert Link.objects.filter(map=other_map).count() == 1
    assert Link.objects.count() == 1
