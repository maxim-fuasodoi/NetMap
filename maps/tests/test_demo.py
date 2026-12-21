# Начальные данные

from django.core.management import call_command

from maps.models import DeviceType, Map


def test_demo_once(db, django_user_model, capsys):
    call_command("seed_demo")
    assert "demo-pass-123" not in capsys.readouterr().out
    assert django_user_model.objects.count() == 2
    network = Map.objects.get()
    assert network.nodes.count() == 100
    assert network.links.count() == 150
    assert set(network.nodes.values_list("device_type", flat=True)) == set(DeviceType.values)
    assert all(link.node_a_id < link.node_b_id for link in network.links.all())

    network.nodes.all().delete()
    call_command("seed_demo")
    assert not network.nodes.exists()
    network.delete()
    call_command("seed_demo")
    assert not Map.objects.exists()
    call_command("seed_demo", new_map=True)
    assert Map.objects.get().nodes.count() == 100
