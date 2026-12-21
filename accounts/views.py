# Вход по одноразовому ключу

import json
import re
import secrets

from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_POST
from jwcrypto import jwe, jwk
from jwcrypto.common import JWException

KEY_LIFETIME = 60
LOGIN_LIMIT = 12


@never_cache
@require_POST
@sensitive_variables()
def login_key(request):
    limit = f"login-limit:{request.META.get('REMOTE_ADDR')}"
    cache.add(limit, 0, 60)
    try:
        attempts = cache.incr(limit)
    except ValueError:
        attempts = 1
        cache.add(limit, attempts, 60)
    if attempts > LOGIN_LIMIT:
        return JsonResponse({"error": "Много попыток. Подождите минуту."}, status=429)

    if not request.session.session_key:
        request.session.create()
    ticket = secrets.token_urlsafe(24)
    key = jwk.JWK.generate(kty="EC", crv="P-256")
    cache.set(f"login:{request.session.session_key}:{ticket}", key.export_private(), KEY_LIFETIME)
    return JsonResponse({"ticket": ticket, "key": key.export_public(as_dict=True)})


@sensitive_variables()
def credentials(request):
    ticket = request.POST.get("ticket", "")
    token = request.POST.get("credentials", "")
    if not re.fullmatch(r"[\w-]{32}", ticket, re.ASCII) or not request.session.session_key:
        return None
    cache_key = f"login:{request.session.session_key}:{ticket}"
    private = cache.get(cache_key)
    if not private or not cache.delete(cache_key) or len(token) > 16384:
        return None
    message = jwe.JWE(algs=["ECDH-ES", "A256GCM"])
    try:
        if token.count(".") != 4 or not re.fullmatch(r"[\w.-]+", token, re.ASCII):
            return None
        message.deserialize(token)
        if set(message.jose_header) != {"alg", "enc", "epk"}:
            return None
        message.decrypt(jwk.JWK.from_json(private))
        data = json.loads(message.payload)
    except (JWException, ValueError, TypeError, RecursionError):
        return None
    if not isinstance(data, dict) or set(data) != {"username", "password"}:
        return None
    if not all(isinstance(value, str) and 0 < len(value) <= 1024 for value in data.values()):
        return None
    return data


class SignIn(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    @sensitive_variables()
    def post(self, request, *args, **kwargs):
        data = credentials(request)
        if data is None:
            error = "Ключ входа недействителен. Повторите вход."
        else:
            form = self.form_class(request, data=data)
            if form.is_valid():
                return self.form_valid(form)
            error = "Проверьте логин и пароль."
        context = self.get_context_data(form=self.form_class(request), error=error)
        return self.render_to_response(context, status=400)
