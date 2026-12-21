from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('maps', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='node',
            name='device_type',
            field=models.CharField(choices=[('computer', 'Компьютер'), ('laptop', 'Ноутбук'), ('phone', 'Смартфон'), ('router', 'Маршрутизатор'), ('switch', 'Коммутатор'), ('access_point', 'Точка доступа Wi-Fi'), ('firewall', 'Межсетевой экран'), ('server', 'Сервер'), ('nas', 'Хранилище NAS'), ('printer', 'Принтер'), ('camera', 'IP-камера'), ('cloud', 'Облако'), ('other', 'Другое')], default='computer', max_length=20),
        ),
    ]
