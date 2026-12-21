from django.db import migrations, models
from django.db.models.functions import Greatest, Least


class Migration(migrations.Migration):
    dependencies = [("maps", "0002_device_types")]

    operations = [
        migrations.RemoveConstraint(model_name="link", name="link_unique_pair"),
        migrations.AddConstraint(
            model_name="link",
            constraint=models.UniqueConstraint(
                "map",
                Least("node_a", "node_b"),
                Greatest("node_a", "node_b"),
                name="link_unique_undirected_pair",
            ),
        ),
    ]
