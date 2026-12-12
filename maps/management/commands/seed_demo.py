# Демо-данные: два пользователя и карта на 100 узлов и 150 связей

import random
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandParser
from django.db import transaction

from maps import services
from maps.models import ConnectionType, DeviceType, Map, Node

DEMO_USERS = ("demo", "demo2")
DEMO_MAP_NAME = "Демо-карта"
DEMO_MAP_DESCRIPTION = "Карта для проверки приёмки: 100 узлов и 150 связей."
DEFAULT_PASSWORD = "demo-pass-123"
RANDOM_SEED = 42

ROUTER_COUNT = 2
SWITCH_COUNT = 6
SERVER_COUNT = 12
COMPUTER_COUNT = 78
OTHER_COUNT = 2
LINK_COUNT = 150
COMPUTERS_PER_ROW = 13


class Command(BaseCommand):
    help = "Создаёт двух тестовых пользователей и демо-карту на 100 узлов и 150 связей"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--password", default=DEFAULT_PASSWORD)

    def handle(self, *args, **options) -> None:
        password = options["password"]
        model = get_user_model()
        for username in DEMO_USERS:
            user, created = model.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
                self.stdout.write(self.style.SUCCESS(f"Создан пользователь {username}"))
            else:
                self.stdout.write(f"Пользователь {username} уже есть")
        owner = model.objects.get(username=DEMO_USERS[0])
        demo_map, _ = Map.objects.get_or_create(
            owner=owner, name=DEMO_MAP_NAME, defaults={"description": DEMO_MAP_DESCRIPTION}
        )
        if demo_map.nodes.exists():
            self.stdout.write("Демо-карта уже заполнена, пропускаю.")
        else:
            with transaction.atomic():
                self.fill_map(owner, demo_map)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Демо-карта заполнена: {demo_map.nodes.count()} узлов, "
                    f"{demo_map.links.count()} связей."
                )
            )
        self.stdout.write(f"Пароль обоих пользователей: {password}")

    def add_node(
        self,
        owner: User,
        demo_map: Map,
        name: str,
        device_type: str,
        x: float,
        y: float,
        ip_address: str | None = None,
    ) -> Node:
        return services.create_node(
            owner,
            demo_map.id,
            node_id=uuid.uuid4(),
            name=name,
            device_type=device_type,
            ip_address=ip_address,
            x=x,
            y=y,
        )

    def fill_map(self, owner: User, demo_map: Map) -> None:
        rng = random.Random(RANDOM_SEED)
        routers = [
            self.add_node(
                owner,
                demo_map,
                f"Маршрутизатор {index + 1}",
                DeviceType.ROUTER,
                (index * 2 - 1) * 300,
                0,
                f"10.0.0.{index + 1}",
            )
            for index in range(ROUTER_COUNT)
        ]
        switches = [
            self.add_node(
                owner,
                demo_map,
                f"Коммутатор {index + 1}",
                DeviceType.SWITCH,
                (index - (SWITCH_COUNT - 1) / 2) * 300,
                250,
                f"10.0.0.{index + 11}",
            )
            for index in range(SWITCH_COUNT)
        ]
        servers = [
            self.add_node(
                owner,
                demo_map,
                f"Сервер {index + 1}",
                DeviceType.SERVER,
                (index - (SERVER_COUNT - 1) / 2) * 140,
                500,
                f"10.0.1.{index + 1}",
            )
            for index in range(SERVER_COUNT)
        ]
        computers = [
            self.add_node(
                owner,
                demo_map,
                f"ПК {index + 1}",
                DeviceType.COMPUTER,
                (index % COMPUTERS_PER_ROW - 6) * 130 + rng.randint(-15, 15),
                700 + (index // COMPUTERS_PER_ROW) * 120 + rng.randint(-10, 10),
                f"192.168.{index % SWITCH_COUNT + 1}.{index // 6 + 10}",
            )
            for index in range(COMPUTER_COUNT)
        ]
        others = [
            self.add_node(owner, demo_map, "Принтер", DeviceType.OTHER, 820, 500, "192.168.10.5"),
            self.add_node(
                owner, demo_map, "IP-камера", DeviceType.OTHER, -820, 500, "192.168.10.6"
            ),
        ]

        pairs: set[frozenset] = set()

        def link(
            first: Node,
            second: Node,
            connection_type: str = ConnectionType.WIRED,
            label: str = "",
        ) -> bool:
            if first.id == second.id:
                return False
            pair = frozenset((first.id, second.id))
            if pair in pairs:
                return False
            pairs.add(pair)
            services.create_link(
                owner,
                demo_map.id,
                link_id=uuid.uuid4(),
                node_a=first.id,
                node_b=second.id,
                connection_type=connection_type,
                label=label,
            )
            return True

        for index, computer in enumerate(computers):
            link(computer, switches[index % SWITCH_COUNT])
        for index, server in enumerate(servers):
            link(server, switches[index % SWITCH_COUNT])
        for index, switch in enumerate(switches):
            link(switch, routers[index % ROUTER_COUNT], label="uplink")
        link(routers[0], routers[1], label="резерв")
        for other in others:
            link(
                other,
                switches[rng.randrange(SWITCH_COUNT)],
                connection_type=ConnectionType.WIRELESS,
            )

        all_nodes = routers + switches + servers + computers + others
        extra_types = (
            ConnectionType.WIRED,
            ConnectionType.WIRED,
            ConnectionType.WIRELESS,
            ConnectionType.OTHER,
        )
        while len(pairs) < LINK_COUNT:
            first = rng.choice(all_nodes)
            second = rng.choice(all_nodes)
            link(first, second, connection_type=rng.choice(extra_types))
