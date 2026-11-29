class SecurityHeadersMiddleware:
    """CSP and a few extra hardening headers. All scripts are first-party (no inline JS)."""

    CSP = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; "
        "frame-src https://www.openstreetmap.org; "
        "connect-src 'self'; "
        "form-action 'self'; base-uri 'self'; frame-ancestors 'none'; object-src 'none'"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", self.CSP)
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if request.path.startswith(("/desk/", "/track/", "/complaints/")):
            response["Cache-Control"] = "no-store"
            response["X-Robots-Tag"] = "noindex, nofollow"
        return response


class HealthCheckMiddleware:
    """Answers /healthz before host validation or HTTPS redirects, so Render's
    health probe (which may use an internal Host header over plain HTTP) always works."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/healthz":
            from django.db import connection
            from django.http import HttpResponse
            try:
                with connection.cursor() as cur:
                    cur.execute("SELECT 1")
            except Exception:
                return HttpResponse("database unavailable", status=503, content_type="text/plain")
            return HttpResponse("ok", content_type="text/plain")
        return self.get_response(request)


class RealClientIPMiddleware:
    """Behind Render (Cloudflare + load balancer) REMOTE_ADDR is the proxy, which would make
    every visitor share one rate-limit / lockout bucket. When TRUST_PROXY_HEADERS=1 we take the
    visitor IP from CF-Connecting-IP / True-Client-IP, which Cloudflare sets itself and clients
    cannot forge (unlike X-Forwarded-For). Off by default so local/LAN use is unaffected."""

    def __init__(self, get_response):
        from django.conf import settings
        self.enabled = getattr(settings, "TRUST_PROXY_HEADERS", False)
        self.get_response = get_response

    def __call__(self, request):
        if self.enabled:
            ip = request.META.get("HTTP_CF_CONNECTING_IP") or request.META.get("HTTP_TRUE_CLIENT_IP")
            if ip:
                request.META["REMOTE_ADDR"] = ip.split(",")[0].strip()
        return self.get_response(request)
