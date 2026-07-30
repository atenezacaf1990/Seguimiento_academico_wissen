"""Configuración de producción.

Los controles que dependen de TLS se activan con `USAR_HTTPS=True` (por defecto),
de modo que un despliegue interno sin certificado pueda desactivarlos explícitamente.
"""
from decouple import config

from .base import *  # noqa: F401,F403

DEBUG = False

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

USAR_HTTPS = config("USAR_HTTPS", default=True, cast=bool)
if USAR_HTTPS:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING["handlers"]["archivo"] = {  # noqa: F405
    "class": "logging.handlers.RotatingFileHandler",
    "filename": str(BASE_DIR / "logs" / "wissen.log"),  # noqa: F405
    "maxBytes": 5 * 1024 * 1024,
    "backupCount": 5,
}
LOGGING["root"]["handlers"] = ["console", "archivo"]  # noqa: F405
LOGGING["root"]["level"] = "WARNING"  # noqa: F405
