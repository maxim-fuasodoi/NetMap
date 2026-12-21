# Модели карты, узла и связи

import uuid

from django.conf import settings
from django.db import models
from django.db.models.functions import Greatest, Least

from .validators import validate_coordinate, validate_description, validate_label, validate_name


class DeviceType(models.TextChoices):
    COMPUTER = "computer", "Компьютер"
    LAPTOP = "laptop", "Ноутбук"
    PHONE = "phone", "Смартфон"
    ROUTER = "router", "Маршрутизатор"
    SWITCH = "switch", "Коммутатор"
    ACCESS_POINT = "access_point", "Точка доступа Wi-Fi"
    FIREWALL = "firewall", "Межсетевой экран"
    SERVER = "server", "Сервер"
    NAS = "nas", "Хранилище NAS"
    PRINTER = "printer", "Принтер"
    CAMERA = "camera", "IP-камера"
    CLOUD = "cloud", "Облако"
    OTHER = "other", "Другое"


class ConnectionType(models.TextChoices):
    WIRED = "wired", "Проводное"
    WIRELESS = "wireless", "Беспроводное"
    OTHER = "other", "Другое"


class Map(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="maps"
    )
    name = models.CharField(max_length=100, validators=[validate_name])
    description = models.TextField(blank=True, default="", validators=[validate_description])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        indexes = [models.Index(fields=["owner", "-updated_at"], name="map_owner_updated_idx")]

    def __str__(self) -> str:
        return self.name


class Node(models.Model):
    id = models.UUIDField(primary_key=True)
    map = models.ForeignKey(Map, on_delete=models.CASCADE, related_name="nodes")
    name = models.CharField(max_length=100, validators=[validate_name])
    device_type = models.CharField(
        max_length=20, choices=DeviceType.choices, default=DeviceType.COMPUTER
    )
    ip_address = models.GenericIPAddressField(protocol="both", null=True, blank=True)
    description = models.TextField(blank=True, default="", validators=[validate_description])
    x = models.FloatField(validators=[validate_coordinate])
    y = models.FloatField(validators=[validate_coordinate])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Link(models.Model):
    id = models.UUIDField(primary_key=True)
    map = models.ForeignKey(Map, on_delete=models.CASCADE, related_name="links")
    node_a = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="links_a")
    node_b = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="links_b")
    connection_type = models.CharField(
        max_length=20, choices=ConnectionType.choices, default=ConnectionType.WIRED
    )
    label = models.CharField(max_length=100, blank=True, default="", validators=[validate_label])
    description = models.TextField(blank=True, default="", validators=[validate_description])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at",)
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(node_a=models.F("node_b")), name="link_no_self_loop"
            ),
            models.UniqueConstraint(
                "map",
                Least("node_a", "node_b"),
                Greatest("node_a", "node_b"),
                name="link_unique_undirected_pair",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.node_a} — {self.node_b}"
