# HTML-страницы

from typing import Any
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import services
from .forms import MapForm
from .models import ConnectionType, DeviceType, Map, Node

URL_SENTINEL = "00000000-0000-0000-0000-000000000000"


def _render_list(
    request: HttpRequest, form: MapForm, editing_map: Map | None = None
) -> HttpResponse:
    context = {
        "maps": services.list_maps(request.user),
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
        "graphUrl": reverse("maps:api-graph", args=[map_obj.id]),
        "nodesUrl": reverse("maps:api-node-create", args=[map_obj.id]),
        "linksUrl": reverse("maps:api-link-create", args=[map_obj.id]),
        "positionsUrl": reverse("maps:api-positions", args=[map_obj.id]),
        "restoreUrl": reverse("maps:api-restore-node", args=[map_obj.id]),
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
        "device_types": DeviceType.choices,
        "connection_types": ConnectionType.choices,
        "canvas_config": _canvas_config(map_obj),
    }
    return render(request, "maps/canvas.html", context)
