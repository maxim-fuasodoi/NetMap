# Все изменения данных: владение, валидация, транзакции

from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, QuerySet

from .models import Link, Map, Node
from .validators import validate_description, validate_name


class NotFoundError(Exception):
    pass


def _validate_fields(values: dict[str, Any], rules: dict[str, Callable[[Any], None]]) -> None:
    errors: dict[str, str] = {}
    for field, check in rules.items():
        try:
            check(values[field])
        except ValidationError as error:
            errors[field] = error.messages[0]
    if errors:
        raise ValidationError(errors)


def _map_values(name: str, description: str) -> dict[str, str]:
    values = {"name": (name or "").strip(), "description": (description or "").strip()}
    _validate_fields(values, {"name": validate_name, "description": validate_description})
    return values


def list_maps(user: User) -> QuerySet[Map]:
    return Map.objects.filter(owner=user).annotate(
        nodes_count=Count("nodes", distinct=True),
        links_count=Count("links", distinct=True),
    )


def get_map(user: User, map_id: UUID) -> Map:
    map_obj = Map.objects.filter(owner=user, id=map_id).first()
    if map_obj is None:
        raise NotFoundError("Карта не найдена.")
    return map_obj


@transaction.atomic
def create_map(user: User, *, name: str, description: str = "") -> Map:
    return Map.objects.create(owner=user, **_map_values(name, description))


@transaction.atomic
def update_map(user: User, map_id: UUID, *, name: str, description: str) -> Map:
    map_obj = get_map(user, map_id)
    values = _map_values(name, description)
    for field, value in values.items():
        setattr(map_obj, field, value)
    map_obj.save(update_fields=[*values, "updated_at"])
    return map_obj


@transaction.atomic
def delete_map(user: User, map_id: UUID) -> None:
    map_obj = get_map(user, map_id)
    Link.objects.filter(map=map_obj).delete()
    Node.objects.filter(map=map_obj).delete()
    map_obj.delete()
