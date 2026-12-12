# Общие фикстуры тестов

import uuid

import pytest
from django.contrib.auth import get_user_model

from maps.models import DeviceType, Map, Node


@pytest.fixture(autouse=True)
def fast_password_hasher(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("tester", password="pass-12345")


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user("intruder", password="pass-12345")


@pytest.fixture
def auth_client(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def network_map(user):
    return Map.objects.create(owner=user, name="Офис")


@pytest.fixture
def other_map(other_user):
    return Map.objects.create(owner=other_user, name="Чужая карта")


@pytest.fixture
def nodes(network_map):
    types = (DeviceType.COMPUTER, DeviceType.SERVER, DeviceType.SWITCH)
    return [
        Node.objects.create(
            id=uuid.uuid4(),
            map=network_map,
            name=f"Узел {index + 1}",
            device_type=device_type,
            x=index * 120,
            y=index * 40,
        )
        for index, device_type in enumerate(types)
    ]
