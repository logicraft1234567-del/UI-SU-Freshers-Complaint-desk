import hashlib

from django.conf import settings
from django.core.cache import cache


def client_ip(request):
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


def _key(scope, ident):
    digest = hashlib.sha256(f"{settings.SECRET_KEY}:{scope}:{ident}".encode()).hexdigest()[:32]
    return f"rl:{scope}:{digest}"


def hit(scope, ident, limit, window):
    """Count one attempt. Returns True while the caller is still under `limit` within `window` seconds.
    Identifiers are hashed, so the cache never holds a readable IP address."""
    key = _key(scope, ident)
    cache.add(key, 0, window)
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, window)
        count = 1
    return count <= limit


def count(scope, ident):
    return cache.get(_key(scope, ident), 0)


def reset(scope, ident):
    cache.delete(_key(scope, ident))
