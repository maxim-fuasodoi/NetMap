# Маршруты страниц и API

from django.urls import path

from . import api, views

app_name = "maps"

urlpatterns = [
    path("maps/", views.map_list, name="list"),
    path("maps/new/", views.map_create, name="new"),
    path("maps/<uuid:map_id>/", views.map_canvas, name="canvas"),
    path("maps/<uuid:map_id>/edit/", views.map_edit, name="edit"),
    path("maps/<uuid:map_id>/delete/", views.map_delete, name="delete"),
    path("api/maps/<uuid:map_id>/graph/", api.graph, name="api-graph"),
    path("api/maps/<uuid:map_id>/nodes/", api.node_create, name="api-node-create"),
    path("api/nodes/<uuid:node_id>/", api.node_detail, name="api-node-detail"),
    path("api/maps/<uuid:map_id>/links/", api.link_create, name="api-link-create"),
    path("api/links/<uuid:link_id>/", api.link_detail, name="api-link-detail"),
    path("api/maps/<uuid:map_id>/positions/", api.positions, name="api-positions"),
    path("api/maps/<uuid:map_id>/delete-nodes/", api.delete_nodes, name="api-delete-nodes"),
    path("api/maps/<uuid:map_id>/restore-nodes/", api.restore_nodes, name="api-restore-nodes"),
    path("api/maps/<uuid:map_id>/restore-node/", api.restore_node, name="api-restore-node"),
]
