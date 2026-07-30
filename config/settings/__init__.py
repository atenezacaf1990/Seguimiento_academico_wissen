"""Paquete de configuración.

Se resuelve el entorno con la variable DJANGO_ENV (dev | prod).
Por defecto se carga `dev`, que hereda de `base`.
"""
import os

_entorno = os.environ.get("DJANGO_ENV", "dev").lower()

if _entorno == "prod":
    from .prod import *  # noqa: F401,F403
else:
    from .dev import *  # noqa: F401,F403
