# Все изменения данных: владение, валидация, транзакции

from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet

from .models import DeviceType, Link, Map, Node
from .validators import (
    parse_uuid,
    validate_coordinate,
    validate_description,
    validate_ip,
    validate_name,
)


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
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


def _touch_map(map_obj: Map) -> None:
    map_obj.save(update_fields=["updated_at"])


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


def _check_device_type(value: Any) -> None:
    if value not in DeviceType.values:
        raise ValidationError("Неизвестный тип устройства.", code="invalid_choice")


def _check_ip(value: Any) -> None:
    if value is not None:
        validate_ip(value)


NODE_RULES: dict[str, Callable[[Any], None]] = {
    "name": validate_name,
    "device_type": _check_device_type,
    "ip_address": _check_ip,
    "description": validate_description,
    "x": validate_coordinate,
    "y": validate_coordinate,
}

NODE_DEFAULTS: dict[str, Any] = {
    "device_type": DeviceType.COMPUTER,
    "ip_address": None,
    "description": "",
}


def _normalize_node_value(field: str, value: Any) -> Any:
    if field in {"name", "description"}:
        return str(value or "").strip()
    if field == "ip_address":
        text = "" if value is None else str(value).strip()
        return text or None
    return value


def _node_values(data: dict[str, Any], *, partial: bool) -> dict[str, Any]:
    unknown = set(data) - set(NODE_RULES)
    if unknown:
        raise ValidationError(dict.fromkeys(sorted(unknown), "Неизвестное поле."))
    values: dict[str, Any] = {}
    for field in NODE_RULES:
        if field in data:
            values[field] = _normalize_node_value(field, data[field])
        elif not partial:
            values[field] = NODE_DEFAULTS.get(field)
    if not values:
        raise ValidationError("Нет полей для изменения.")
    _validate_fields(values, {field: NODE_RULES[field] for field in values})
    return values


def get_node(user: User, node_id: UUID) -> Node:
    node = Node.objects.filter(map__owner=user, id=node_id).select_related("map").first()
    if node is None:
        raise NotFoundError("Узел не найден.")
    return node


@transaction.atomic
def create_node(user: User, map_id: UUID, *, node_id: Any, **data: Any) -> Node:
    map_obj = get_map(user, map_id)
    values = _node_values(data, partial=False)
    identifier = parse_uuid(node_id)
    try:
        node = Node.objects.create(id=identifier, map=map_obj, **values)
    except IntegrityError as error:
        raise ConflictError("Узел с таким идентификатором уже существует.") from error
    _touch_map(map_obj)
    return node


@transaction.atomic
def update_node(user: User, node_id: UUID, **data: Any) -> Node:
    node = get_node(user, node_id)
    values = _node_values(data, partial=True)
    for field, value in values.items():
        setattr(node, field, value)
    node.save(update_fields=[*values, "updated_at"])
    _touch_map(node.map)
    return node


@transaction.atomic
def delete_node(user: User, node_id: UUID) -> int:
    node = get_node(user, node_id)
    map_obj = node.map
    _, counts = Link.objects.filter(Q(node_a=node) | Q(node_b=node)).delete()
    node.delete()
    _touch_map(map_obj)
    return counts.get("maps.Link", 0)
