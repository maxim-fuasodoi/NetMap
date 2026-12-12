# Маршруты страниц карт

from django.urls import path

from . import views

app_name = "maps"

urlpatterns = [
    path("maps/", views.map_list, name="list"),
    path("maps/new/", views.map_create, name="new"),
    path("maps/<uuid:map_id>/edit/", views.map_edit, name="edit"),
    path("maps/<uuid:map_id>/delete/", views.map_delete, name="delete"),
]
