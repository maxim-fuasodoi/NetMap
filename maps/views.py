# HTML-страницы

from typing import Any
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import services
from .forms import MapForm
from .models import ConnectionType, DeviceType, Link, Map, Node

URL_SENTINEL = "00000000-0000-0000-0000-000000000000"
SHORT_NAMES = {
    DeviceType.COMPUTER: "ПК",
    DeviceType.ROUTER: "Роутер",
    DeviceType.SWITCH: "Свитч",
    DeviceType.FIREWALL: "Фаервол",
    DeviceType.ACCESS_POINT: "Wi-Fi",
    DeviceType.NAS: "NAS",
    DeviceType.CAMERA: "Камера",
}


def _preview(network: Map) -> dict | None:
    nodes = network.preview_nodes
    if not nodes:
        return None
    left, right = min(n.x for n in nodes), max(n.x for n in nodes)
    top, bottom = min(n.y for n in nodes), max(n.y for n in nodes)
    scale = min(390 / max(1, right - left), 210 / max(1, bottom - top), 1)
    cx, cy = left / 2 + right / 2, top / 2 + bottom / 2
    points = {}
    for node in nodes:
        x = round(220 + (node.x - cx) * scale)
        y = round(125 + (node.y - cy) * scale)
        points[node.id] = (x, y, node.device_type)
    lines = []
    for link in network.preview_links:
        a = points.get(link.node_a_id)
        b = points.get(link.node_b_id)
        if a and b:
            lines.append(f"M{a[0]} {a[1]}L{b[0]} {b[1]}")
    return {"points": list(points.values()), "lines": "".join(lines)}


def _render_list(
    request: HttpRequest, form: MapForm, editing_map: Map | None = None
) -> HttpResponse:
    nodes = Node.objects.only("id", "map_id", "x", "y", "device_type").order_by("created_at")
    links = Link.objects.only("map_id", "node_a_id", "node_b_id")
    maps = services.list_maps(request.user).prefetch_related(
        Prefetch("nodes", queryset=nodes[:250], to_attr="preview_nodes"),
        Prefetch("links", queryset=links[:400], to_attr="preview_links"),
    )
    for network in maps:
        network.preview = _preview(network)
    context = {
        "maps": maps,
        "form": form,
        "editing_map": editing_map,
        "modal_open": form.is_bound,
    }
    return render(request, "maps/list.html", context)


@login_required
def map_list(request: HttpRequest) -> HttpResponse:
    return _render_list(request, MapForm())


@login_required
@require_POST
def map_create(request: HttpRequest) -> HttpResponse:
    form = MapForm(request.POST)
    if form.is_valid():
        services.create_map(request.user, **form.cleaned_data)
        messages.success(request, "Карта создана.")
        return redirect("maps:list")
    return _render_list(request, form)


@login_required
@require_POST
def map_edit(request: HttpRequest, map_id: UUID) -> HttpResponse:
    try:
        map_obj = services.get_map(request.user, map_id)
    except services.NotFoundError as error:
        raise Http404 from error
    form = MapForm(request.POST)
    if form.is_valid():
        services.update_map(request.user, map_obj.id, **form.cleaned_data)
        messages.success(request, "Карта обновлена.")
        return redirect("maps:list")
    return _render_list(request, form, editing_map=map_obj)


@login_required
@require_POST
def map_delete(request: HttpRequest, map_id: UUID) -> HttpResponse:
    try:
        services.delete_map(request.user, map_id)
    except services.NotFoundError as error:
        raise Http404 from error
    messages.success(request, "Карта удалена вместе с узлами и связями.")
    return redirect("maps:list")


def _canvas_config(map_obj: Map) -> dict[str, Any]:
    sentinel = UUID(URL_SENTINEL)
    return {
        "mapId": str(map_obj.id),
        "types": dict(DeviceType.choices),
        "shortTypes": {**SHORT_NAMES, DeviceType.PHONE: "Тел."},
        "linkTypes": dict(ConnectionType.choices),
        "graphUrl": reverse("maps:api-graph", args=[map_obj.id]),
        "nodesUrl": reverse("maps:api-node-create", args=[map_obj.id]),
        "linksUrl": reverse("maps:api-link-create", args=[map_obj.id]),
        "positionsUrl": reverse("maps:api-positions", args=[map_obj.id]),
        "deleteNodesUrl": reverse("maps:api-delete-nodes", args=[map_obj.id]),
        "restoreNodesUrl": reverse("maps:api-restore-nodes", args=[map_obj.id]),
        "nodeDetailUrl": reverse("maps:api-node-detail", args=[sentinel]),
        "linkDetailUrl": reverse("maps:api-link-detail", args=[sentinel]),
        "icons": {value: static(f"maps/img/nodes/{value}.svg") for value in DeviceType.values},
    }


@login_required
def map_canvas(request: HttpRequest, map_id: UUID) -> HttpResponse:
    try:
        map_obj = services.get_map(request.user, map_id)
    except services.NotFoundError as error:
        raise Http404 from error
    context = {
        "map_obj": map_obj,
        "palette": [
            (kind.value, kind.label, SHORT_NAMES.get(kind, kind.label)) for kind in DeviceType
        ],
        "device_types": DeviceType.choices,
        "connection_types": ConnectionType.choices,
        "canvas_config": _canvas_config(map_obj),
    }
    return render(request, "maps/canvas.html", context)
