# Проверки входа

import json

import pytest
from django.core.cache import cache
from django.test import Client
from django.urls import reverse
from jwcrypto import jwe, jwk

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


def encrypted(client, password="pass-12345"):
    response = client.post(reverse("login-key"))
    assert "no-store" in response["Cache-Control"]
    data = response.json()
    assert "d" not in data["key"]
    payload = json.dumps({"username": "tester", "password": password}).encode()
    message = jwe.JWE(payload, protected={"alg": "ECDH-ES", "enc": "A256GCM"})
    message.add_recipient(jwk.JWK(**data["key"]))
    return {"ticket": data["ticket"], "credentials": message.serialize(compact=True)}


def test_login_redirects_to_maps(client, user):
    body = encrypted(client)
    response = client.post(reverse("login"), body)
    assert response.status_code == 302
    assert response.url == reverse("maps:list")
    assert client.session["_auth_user_id"] == str(user.pk)
    client.post(reverse("logout"))
    assert client.post(reverse("login"), body).status_code == 400


def test_plaintext_login_disabled(client, user):
    response = client.post(reverse("login"), {"username": "tester", "password": "pass-12345"})
    assert response.status_code == 400
    assert "_auth_user_id" not in client.session
    assert b"pass-12345" not in response.content


def test_login_form_cannot_send_unencrypted_fields(client):
    response = client.get(reverse("login"))
    assert b'name="password"' not in response.content
    assert b'name="username"' not in response.content
    assert b'name="credentials"' in response.content
    assert "form-action 'self'" in response["Content-Security-Policy"]
    assert "no-store" in response["Cache-Control"]


def test_key_requires_csrf():
    client = Client(enforce_csrf_checks=True)
    assert client.post(reverse("login-key")).status_code == 403
    assert client.post(reverse("login")).status_code == 403


def test_key_bound_to_session(client, user):
    body = encrypted(client)
    other = Client()
    encrypted(other)
    assert other.post(reverse("login"), body).status_code == 400
    assert client.post(reverse("login"), body).status_code == 302


def test_invalid_credentials_consume_key(client, user):
    body = encrypted(client)
    invalid = {**body, "credentials": "broken"}
    assert client.post(reverse("login"), invalid).status_code == 400
    assert client.post(reverse("login"), body).status_code == 400
    assert "_auth_user_id" not in client.session


def test_wrong_password(client, user):
    response = client.post(reverse("login"), encrypted(client, "incorrect"))
    assert response.status_code == 400
    assert "_auth_user_id" not in client.session


def test_expired_key(client, user):
    body = encrypted(client)
    cache.clear()
    assert client.post(reverse("login"), body).status_code == 400
    assert "_auth_user_id" not in client.session


def test_limit_key_requests(client):
    for _ in range(12):
        assert client.post(reverse("login-key")).status_code == 200
    assert client.post(reverse("login-key")).status_code == 429
