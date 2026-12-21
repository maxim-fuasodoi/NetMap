# Все изменения данных: владение, валидация, транзакции

from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce

from .models import ConnectionType, DeviceType, Link, Map, Node
from .validators import (
    parse_uuid,
    validate_coordinate,
    validate_description,
    validate_ip,
    validate_label,
    validate_name,
)


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _validate_fields(values: dict[str, Any], rules: dict[str, Callable[[Any], None]]) -> None:
    errors: dict[str, str] = {}
    for field, check in rules.items():
        try:
            check(values[field])
        except ValidationError as error:
            errors[field] = error.messages[0]
    if errors:
        raise ValidationError(errors)


def _reject_unknown(data: dict[str, Any], allowed: set[str]) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ValidationError(dict.fromkeys(sorted(unknown), "Неизвестное поле."))


def _touch_map(map_obj: Map) -> None:
    map_obj.save(update_fields=["updated_at"])


def _ordered_pair(first: UUID, second: UUID) -> tuple[UUID, UUID]:
    return (first, second) if str(first) < str(second) else (second, first)


def _check_node_ids(map_obj: Map, ids: list[UUID]) -> None:
    if map_obj.links.filter(id__in=ids).exists():
        raise ConflictError("Идентификатор узла уже занят связью на этой карте.")


def _map_values(name: str, description: str) -> dict[str, str]:
    values = {"name": _clean_text(name), "description": _clean_text(description)}
    _validate_fields(values, {"name": validate_name, "description": validate_description})
    return values


def list_maps(user: User) -> QuerySet[Map]:
    def count_for(model):
        counts = (
            model.objects.filter(map_id=OuterRef("pk"))
            .order_by()
            .values("map_id")
            .annotate(total=Count("*"))
            .values("total")
        )
        return Coalesce(Subquery(counts), 0)

    return Map.objects.filter(owner=user).annotate(
        nodes_count=count_for(Node), links_count=count_for(Link)
    )


def get_map(user: User, map_id: UUID) -> Map:
    map_obj = Map.objects.filter(owner=user, id=map_id).first()
    if map_obj is None:
        raise NotFoundError("Карта не найдена.")
    return map_obj


def get_graph(user: User, map_id: UUID) -> tuple[Map, QuerySet[Node], QuerySet[Link]]:
    map_obj = get_map(user, map_id)
    nodes = Node.objects.filter(map=map_obj).order_by("created_at")
    links = Link.objects.filter(map=map_obj).order_by("created_at")
    return map_obj, nodes, links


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
    if field in {"name", "description", "ip_address"} and not isinstance(value, str | None):
        raise ValidationError({field: "Ожидался текст."})
    if field in {"name", "description"}:
        return _clean_text(value)
    if field == "ip_address":
        return _clean_text(value) or None
    return value


def _node_values(data: dict[str, Any], *, partial: bool) -> dict[str, Any]:
    _reject_unknown(data, set(NODE_RULES))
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
    _check_node_ids(map_obj, [identifier])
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


@transaction.atomic
def delete_nodes(user: User, map_id: UUID, ids: Any) -> tuple[int, int]:
    map_obj = get_map(user, map_id)
    if not isinstance(ids, list) or not ids:
        raise ValidationError("Выберите хотя бы один узел.")
    identifiers = {parse_uuid(value) for value in ids}
    nodes = Node.objects.filter(map=map_obj, id__in=identifiers)
    if nodes.count() != len(identifiers):
        raise NotFoundError("Один из узлов не найден на этой карте.")
    _, counts = nodes.delete()
    _touch_map(map_obj)
    return counts["maps.Node"], counts.get("maps.Link", 0)


def _check_connection_type(value: Any) -> None:
    if value not in ConnectionType.values:
        raise ValidationError("Неизвестный тип соединения.", code="invalid_choice")


LINK_RULES: dict[str, Callable[[Any], None]] = {
    "connection_type": _check_connection_type,
    "label": validate_label,
    "description": validate_description,
}

LINK_DEFAULTS: dict[str, Any] = {
    "connection_type": ConnectionType.WIRED,
    "label": "",
    "description": "",
}

LINK_ENDPOINTS = ("node_a", "node_b")


def _link_values(data: dict[str, Any], *, partial: bool) -> dict[str, Any]:
    _reject_unknown(data, set(LINK_RULES) | set(LINK_ENDPOINTS))
    values: dict[str, Any] = {}
    for field in LINK_RULES:
        if field in data:
            raw = data[field]
            if field != "connection_type" and not isinstance(raw, str | None):
                raise ValidationError({field: "Ожидался текст."})
            values[field] = raw if field == "connection_type" else _clean_text(raw)
        elif not partial:
            values[field] = LINK_DEFAULTS[field]
    _validate_fields(values, {field: LINK_RULES[field] for field in values})
    return values


def _parse_endpoint(value: Any, field: str) -> UUID:
    try:
        return parse_uuid(value)
    except ValidationError as error:
        raise ValidationError({field: error.messages[0]}) from error


def _resolve_pair(user: User, map_obj: Map, first: UUID, second: UUID) -> tuple[Node, Node]:
    if first == second:
        raise ValidationError({"node_b": "Нельзя соединить узел с самим собой."})
    found = {node.id: node for node in Node.objects.filter(map=map_obj, id__in=[first, second])}
    for field, identifier in (("node_a", first), ("node_b", second)):
        if identifier in found:
            continue
        if Node.objects.filter(map__owner=user, id=identifier).exists():
            raise ValidationError({field: "Узел не принадлежит этой карте."})
        raise NotFoundError("Узел не найден.")
    low, high = _ordered_pair(first, second)
    return found[low], found[high]


def get_link(user: User, link_id: UUID) -> Link:
    link = (
        Link.objects.filter(map__owner=user, id=link_id)
        .select_related("map", "node_a", "node_b")
        .first()
    )
    if link is None:
        raise NotFoundError("Связь не найдена.")
    return link


@transaction.atomic
def create_link(
    user: User, map_id: UUID, *, link_id: Any, node_a: Any, node_b: Any, **data: Any
) -> Link:
    map_obj = get_map(user, map_id)
    values = _link_values(data, partial=False)
    identifier = parse_uuid(link_id)
    first, second = _resolve_pair(
        user, map_obj, _parse_endpoint(node_a, "node_a"), _parse_endpoint(node_b, "node_b")
    )
    if map_obj.nodes.filter(id=identifier).exists():
        raise ConflictError("Идентификатор связи уже занят узлом на этой карте.")
    try:
        link = Link.objects.create(
            id=identifier, map=map_obj, node_a=first, node_b=second, **values
        )
    except IntegrityError as error:
        raise ConflictError("Такая связь уже существует.") from error
    _touch_map(map_obj)
    return link


@transaction.atomic
def update_link(user: User, link_id: UUID, **data: Any) -> Link:
    link = get_link(user, link_id)
    values = _link_values(data, partial=True)
    fields = [*values]
    first = _parse_endpoint(data["node_a"], "node_a") if "node_a" in data else link.node_a_id
    second = _parse_endpoint(data["node_b"], "node_b") if "node_b" in data else link.node_b_id
    if {first, second} != {link.node_a_id, link.node_b_id}:
        link.node_a, link.node_b = _resolve_pair(user, link.map, first, second)
        fields += ["node_a", "node_b"]
    if not fields:
        raise ValidationError("Нет полей для изменения.")
    for field, value in values.items():
        setattr(link, field, value)
    try:
        link.save(update_fields=[*fields, "updated_at"])
    except IntegrityError as error:
        raise ConflictError("Такая связь уже существует.") from error
    _touch_map(link.map)
    return link


@transaction.atomic
def delete_link(user: User, link_id: UUID) -> None:
    link = get_link(user, link_id)
    map_obj = link.map
    link.delete()
    _touch_map(map_obj)


@transaction.atomic
def update_positions(user: User, map_id: UUID, positions: Any) -> int:
    map_obj = get_map(user, map_id)
    if not isinstance(positions, list):
        raise ValidationError("Ожидался список позиций.")
    cleaned: dict[UUID, tuple[float, float]] = {}
    for item in positions:
        if not isinstance(item, dict):
            raise ValidationError("Позиция должна быть объектом.")
        node_id = parse_uuid(item.get("id"))
        x = item.get("x")
        y = item.get("y")
        validate_coordinate(x)
        validate_coordinate(y)
        cleaned[node_id] = (float(x), float(y))
    found = {node.id: node for node in Node.objects.filter(map=map_obj, id__in=list(cleaned))}
    if len(found) != len(cleaned):
        raise NotFoundError("Один из узлов не найден на этой карте.")
    changed = []
    for node_id, (x, y) in cleaned.items():
        node = found[node_id]
        node.x = x
        node.y = y
        changed.append(node)
    Node.objects.bulk_update(changed, ["x", "y"])
    _touch_map(map_obj)
    return len(changed)


def _restore_link(map_obj: Map, node: Node, existing_ids: set[UUID], item: Any) -> Link | None:
    if not isinstance(item, dict):
        return None
    try:
        link_id = parse_uuid(item.get("id"))
        first = parse_uuid(item.get("node_a"))
        second = parse_uuid(item.get("node_b"))
    except ValidationError:
        return None
    if node.id not in {first, second} or first == second or link_id in existing_ids:
        return None
    if first not in existing_ids or second not in existing_ids:
        return None
    values = _link_values(
        {key: value for key, value in item.items() if key not in {"id", "node_a", "node_b"}},
        partial=False,
    )
    low, high = _ordered_pair(first, second)
    try:
        with transaction.atomic():
            return Link.objects.create(
                id=link_id, map=map_obj, node_a_id=low, node_b_id=high, **values
            )
    except IntegrityError:
        return None


@transaction.atomic
def restore_node(
    user: User, map_id: UUID, node_data: Any, links_data: Any
) -> tuple[Node, list[Link], int]:
    map_obj = get_map(user, map_id)
    if not isinstance(node_data, dict):
        raise ValidationError("Ожидался объект узла.")
    if not isinstance(links_data, list):
        raise ValidationError("Ожидался список связей.")
    node_id = parse_uuid(node_data.get("id"))
    _check_node_ids(map_obj, [node_id])
    values = _node_values(
        {key: value for key, value in node_data.items() if key != "id"}, partial=False
    )
    try:
        node = Node.objects.create(id=node_id, map=map_obj, **values)
    except IntegrityError as error:
        raise ConflictError("Узел с таким идентификатором уже существует.") from error
    existing_ids = set(Node.objects.filter(map=map_obj).values_list("id", flat=True))
    restored: list[Link] = []
    skipped = 0
    for item in links_data:
        link = _restore_link(map_obj, node, existing_ids, item)
        if link is None:
            skipped += 1
        else:
            restored.append(link)
    _touch_map(map_obj)
    return node, restored, skipped


@transaction.atomic
def restore_nodes(
    user: User, map_id: UUID, nodes: Any, links: Any
) -> tuple[list[Node], list[Link]]:
    map_obj = get_map(user, map_id)
    if not isinstance(nodes, list) or not nodes or not isinstance(links, list):
        raise ValidationError("Ожидались узлы и связи.")

    restored = []
    for item in nodes:
        if not isinstance(item, dict):
            raise ValidationError("Некорректный узел.")
        values = _node_values({k: v for k, v in item.items() if k != "id"}, partial=False)
        restored.append(Node(id=parse_uuid(item.get("id")), map=map_obj, **values))
    _check_node_ids(map_obj, [node.id for node in restored])
    try:
        Node.objects.bulk_create(restored)
    except IntegrityError as error:
        raise ConflictError("Узел уже существует.") from error

    ids = {node.id for node in restored}
    available = set(map_obj.nodes.values_list("id", flat=True))
    edges = []
    for item in links:
        if not isinstance(item, dict):
            raise ValidationError("Некорректная связь.")
        a, b = _ordered_pair(parse_uuid(item.get("node_a")), parse_uuid(item.get("node_b")))
        if a == b or not {a, b} & ids or not {a, b} <= available:
            raise ValidationError("Проверьте концы восстанавливаемой связи.")
        link_id = parse_uuid(item.get("id"))
        if link_id in available:
            raise ConflictError("Идентификатор связи уже занят узлом на этой карте.")
        values = _link_values({k: v for k, v in item.items() if k != "id"}, partial=False)
        edges.append(Link(id=link_id, map=map_obj, node_a_id=a, node_b_id=b, **values))
    try:
        Link.objects.bulk_create(edges)
    except IntegrityError as error:
        raise ConflictError("Связь уже существует.") from error
    _touch_map(map_obj)
    return restored, edges
