# Два пользователя и сеть из шести отделов

import math
import uuid

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from maps.models import ConnectionType, DeviceType, Link, Map, Node
from netmap.settings.base import env

DEMO_MAP_NAME = "Демо-карта"
DEPARTMENTS = ("Проектный отдел", "Бухгалтерия", "Склад", "Поддержка", "Кадры", "Продажи")
EQUIPMENT = (
    (DeviceType.FIREWALL, DeviceType.NAS),
    (DeviceType.SERVER, DeviceType.NAS),
    (DeviceType.ACCESS_POINT, DeviceType.SERVER),
    (DeviceType.SERVER, DeviceType.FIREWALL),
    (DeviceType.NAS, DeviceType.SERVER),
    (DeviceType.SERVER, DeviceType.ACCESS_POINT),
)


class Command(BaseCommand):
    help = "Создать двух пользователей и демонстрационную сеть"

    def add_arguments(self, parser):
        parser.add_argument("--new-map", action="store_true", help="Добавить ещё одну демо-карту")

    @transaction.atomic
    def handle(self, *args, **options):
        users = get_user_model().objects
        password = env("NETMAP_DEMO_PASSWORD", "demo-pass-123")
        owner = users.filter(username="demo").first()
        if owner and not options["new_map"]:
            return
        if not owner:
            owner = users.create_user("demo", password=password)
        if not users.filter(username="demo2").exists():
            users.create_user("demo2", password=password)
        network = Map.objects.create(
            owner=owner,
            name=DEMO_MAP_NAME,
            description="Офисная сеть · 6 отделов, два маршрутизатора и резервные линии",
        )
        self.fill_map(network)
        self.stdout.write("Создана демо-карта: 100 узлов, 150 связей.")

    def fill_map(self, network):
        nodes = []
        links = []

        def device(name, kind, ip, x, y, department="Серверная"):
            node = Node(
                id=uuid.uuid4(),
                map=network,
                name=name,
                device_type=kind,
                ip_address=ip,
                description=department,
                x=round(x, 2),
                y=round(y, 2),
            )
            nodes.append(node)
            return node

        def connect(first, second, kind=ConnectionType.WIRED, label=""):
            a, b = sorted((first, second), key=lambda item: item.id)
            links.append(
                Link(
                    id=uuid.uuid4(),
                    map=network,
                    node_a=a,
                    node_b=b,
                    connection_type=kind,
                    label=label,
                )
            )

        routers = [
            device("Шлюз 01", DeviceType.ROUTER, "10.0.0.1", -156, 0),
            device("Шлюз 02", DeviceType.ROUTER, "10.0.0.2", 156, 0),
        ]
        connect(*routers, label="10 Гбит/с")
        for index, department in enumerate(DEPARTMENTS):
            direction = -1 if index < 3 else 1
            x = (index % 3 - 1) * 650
            y = direction * 360
            subnet = f"192.168.{index + 1}"
            switch = device(
                f"Коммутатор {index + 1}", DeviceType.SWITCH, f"{subnet}.1", x, y, department
            )
            connect(routers[0 if x < 0 or (x == 0 and index < 3) else 1], switch)
            equipment = [
                device(
                    f"{kind.label} {index + 1:02}",
                    kind,
                    f"{subnet}.{i + 2}",
                    x + (2 * i - 1) * 104,
                    y - direction * 112,
                    department,
                )
                for i, kind in enumerate(EQUIPMENT[index])
            ]
            for item in equipment:
                connect(switch, item)
            if index < 3:
                connect(*equipment, kind=ConnectionType.OTHER, label="Резерв")
            previous = None
            for i in range(13):
                angle = math.radians((i - 6) * 21)
                kind = {0: DeviceType.LAPTOP, 12: DeviceType.PHONE}.get(i, DeviceType.COMPUTER)
                if i == 6 and index < 2:
                    kind = (DeviceType.PRINTER, DeviceType.OTHER)[index]
                labels = {DeviceType.COMPUTER: "ПК", DeviceType.OTHER: "Терминал"}
                name = labels.get(kind, kind.label)
                pc = device(
                    f"{name} {index * 13 + i + 1:02}",
                    kind,
                    f"{subnet}.{i + 10}",
                    x + math.sin(angle) * 268,
                    y + direction * math.cos(angle) * 256,
                    department,
                )
                if kind == DeviceType.PHONE:
                    connect(switch, pc, ConnectionType.WIRELESS)
                else:
                    connect(switch, pc)
                if previous and i % 3:
                    connect(previous, pc, ConnectionType.WIRELESS)
                previous = pc

        cloud = device("Интернет", DeviceType.CLOUD, None, -660, 0, "Внешняя сеть")
        camera = device("IP-камера", DeviceType.CAMERA, "10.0.0.6", 660, 0, "Вход")
        connect(routers[0], cloud)
        connect(routers[1], camera)
        Node.objects.bulk_create(nodes)
        Link.objects.bulk_create(links)
