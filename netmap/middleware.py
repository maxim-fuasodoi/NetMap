# Заголовки страниц и API

from django.utils.cache import patch_cache_control

CONTENT_POLICY = "; ".join(
    (
        "default-src 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "img-src 'self' data: blob:",
        "style-src 'self' 'unsafe-inline'",
    )
)


def response_headers(get_response):
    def middleware(request):
        response = get_response(request)
        patch_cache_control(response, private=True, no_store=True)
        response["Content-Security-Policy"] = CONTENT_POLICY
        return response

    return middleware
