# HTML-страницы

from uuid import UUID

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import services
from .forms import MapForm
from .models import Map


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
