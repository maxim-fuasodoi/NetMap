# JSON-эндпоинты: разбор запроса, вызов сервиса, статусы

import json
from collections.abc import Callable
from functools import wraps
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest, JsonResponse

from . import services
from .models import Link, Map, Node


def json_error(message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def validation_error(error: ValidationError) -> JsonResponse:
    if hasattr(error, "message_dict"):
        fields = {name: messages[0] for name, messages in error.message_dict.items()}
        return JsonResponse({"errors": fields}, status=400)
    return json_error(error.messages[0], status=400)


def reject_constant(value: str) -> None:
    raise ValidationError(f"Недопустимое число в запросе: {value}.")


def json_body(request: HttpRequest) -> dict[str, Any]:
    try:
        data = json.loads(request.body or "{}", parse_constant=reject_constant)
    except (ValueError, RecursionError) as error:
        raise ValidationError("Некорректный JSON в теле запроса.") from error
    if not isinstance(data, dict):
        raise ValidationError("Ожидался JSON-объект.")
    if data.keys() & {"map_id", "user", "node_id", "link_id"}:
        raise ValidationError("Неизвестное поле.")
    return data


def api_view(*methods: str) -> Callable:
    def decorator(handler: Callable) -> Callable:
        @wraps(handler)
        def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
            if not request.user.is_authenticated:
                return json_error("Требуется вход.", status=401)
            if request.method not in methods:
                return json_error("Метод не поддерживается.", status=405)
            try:
                return handler(request, *args, **kwargs)
            except ValidationError as error:
                return validation_error(error)
            except services.NotFoundError as error:
                return json_error(str(error), status=404)
            except services.ConflictError as error:
                return json_error(str(error), status=409)

        return wrapper

    return decorator


def map_payload(map_obj: Map) -> dict[str, Any]:
    return {"id": str(map_obj.id), "name": map_obj.name, "description": map_obj.description}


def node_payload(node: Node) -> dict[str, Any]:
    return {
        "id": str(node.id),
        "name": node.name,
        "device_type": node.device_type,
        "ip_address": node.ip_address,
        "description": node.description,
        "x": node.x,
        "y": node.y,
    }


def link_payload(link: Link) -> dict[str, Any]:
    return {
        "id": str(link.id),
        "node_a": str(link.node_a_id),
        "node_b": str(link.node_b_id),
        "connection_type": link.connection_type,
        "label": link.label,
        "description": link.description,
    }


@api_view("GET")
@transaction.atomic
def graph(request: HttpRequest, map_id: UUID) -> JsonResponse:
    map_obj, nodes, links = services.get_graph(request.user, map_id)
    return JsonResponse(
        {
            "map": map_payload(map_obj),
            "nodes": [node_payload(node) for node in nodes],
            "links": [link_payload(link) for link in links],
        }
    )


@api_view("POST")
def node_create(request: HttpRequest, map_id: UUID) -> JsonResponse:
    data = json_body(request)
    node_id = data.pop("id", None)
    node = services.create_node(request.user, map_id, node_id=node_id, **data)
    return JsonResponse(node_payload(node), status=201)


@api_view("PATCH", "DELETE")
def node_detail(request: HttpRequest, node_id: UUID) -> JsonResponse:
    if request.method == "DELETE":
        return JsonResponse({"deleted_links": services.delete_node(request.user, node_id)})
    node = services.update_node(request.user, node_id, **json_body(request))
    return JsonResponse(node_payload(node))


@api_view("POST")
def link_create(request: HttpRequest, map_id: UUID) -> JsonResponse:
    data = json_body(request)
    link_id = data.pop("id", None)
    node_a = data.pop("node_a", None)
    node_b = data.pop("node_b", None)
    link = services.create_link(
        request.user, map_id, link_id=link_id, node_a=node_a, node_b=node_b, **data
    )
    return JsonResponse(link_payload(link), status=201)


@api_view("PATCH", "DELETE")
def link_detail(request: HttpRequest, link_id: UUID) -> JsonResponse:
    if request.method == "DELETE":
        services.delete_link(request.user, link_id)
        return JsonResponse({"deleted": True})
    link = services.update_link(request.user, link_id, **json_body(request))
    return JsonResponse(link_payload(link))


@api_view("POST")
def positions(request: HttpRequest, map_id: UUID) -> JsonResponse:
    data = json_body(request)
    saved = services.update_positions(request.user, map_id, data.get("positions"))
    return JsonResponse({"saved": saved})


@api_view("POST")
def delete_nodes(request: HttpRequest, map_id: UUID) -> JsonResponse:
    nodes, links = services.delete_nodes(request.user, map_id, json_body(request).get("ids"))
    return JsonResponse({"deleted_nodes": nodes, "deleted_links": links})


@api_view("POST")
def restore_nodes(request: HttpRequest, map_id: UUID) -> JsonResponse:
    data = json_body(request)
    nodes, links = services.restore_nodes(
        request.user, map_id, data.get("nodes"), data.get("links")
    )
    return JsonResponse(
        {
            "nodes": [node_payload(node) for node in nodes],
            "links": [link_payload(link) for link in links],
        },
        status=201,
    )


@api_view("POST")
def restore_node(request: HttpRequest, map_id: UUID) -> JsonResponse:
    data = json_body(request)
    node, restored, skipped = services.restore_node(
        request.user, map_id, data.get("node"), data.get("links")
    )
    return JsonResponse(
        {
            "node": node_payload(node),
            "links": [link_payload(link) for link in restored],
            "skipped_links": skipped,
        },
        status=201,
    )
