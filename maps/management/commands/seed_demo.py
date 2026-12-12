# Начальное заполнение: два пользователя и демо-карта

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandParser

from maps import services
from maps.models import Map

DEMO_USERS = ("demo", "demo2")
DEMO_MAP_NAME = "Демо-карта"
DEFAULT_PASSWORD = "demo-pass-123"


class Command(BaseCommand):
    help = "Создаёт двух тестовых пользователей и демо-карту"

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
        if Map.objects.filter(owner=owner, name=DEMO_MAP_NAME).exists():
            self.stdout.write("Демо-карта уже есть")
            return
        services.create_map(owner, name=DEMO_MAP_NAME, description="Карта для проверки приёмки.")
        self.stdout.write(self.style.SUCCESS(f"Создана «{DEMO_MAP_NAME}»"))
        self.stdout.write(f"Пароль обоих пользователей: {password}")
