"""Utilidades de normalización de datos provenientes del EVA/SGA."""
import re
import unicodedata
from datetime import datetime

from django.utils import timezone

FORMATOS_FECHA = ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d")


def normalizar_texto(valor):
    if valor is None:
        return ""
    return re.sub(r"\s+", " ", str(valor)).strip()


def slugificar(valor):
    texto = normalizar_texto(valor).lower()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")


def extraer_codigo_corchetes(valor):
    """'TECNOLOGIA ... - DUAL [21]' -> ('TECNOLOGIA ... - DUAL', '21')."""
    texto = normalizar_texto(valor)
    coincidencias = re.findall(r"\[([^\]]+)\]", texto)
    limpio = re.sub(r"\s*\[[^\]]+\]", "", texto).strip(" -")
    return limpio, (coincidencias[-1] if coincidencias else "")


def codigo_desde_nombre(valor, longitud=80):
    """Código estable derivado del nombre (los corchetes del EVA traen el período)."""
    return slugificar(valor)[:longitud].strip("-").upper()


def parsear_fecha(valor):
    texto = normalizar_texto(valor)
    if not texto:
        return None
    for formato in FORMATOS_FECHA:
        try:
            fecha = datetime.strptime(texto, formato)
            return timezone.make_aware(fecha) if timezone.is_naive(fecha) else fecha
        except ValueError:
            continue
    return None


def parsear_entero(valor, defecto=0):
    texto = normalizar_texto(valor)
    if not texto:
        return defecto
    coincidencia = re.search(r"-?\d+", texto.replace(".", "").replace(",", ""))
    return int(coincidencia.group()) if coincidencia else defecto


def parsear_decimal(valor, defecto=None):
    texto = normalizar_texto(valor).replace(",", ".")
    if not texto:
        return defecto
    coincidencia = re.search(r"-?\d+(\.\d+)?", texto)
    return float(coincidencia.group()) if coincidencia else defecto


def dividir_nombre_curso(shortname):
    """'MARKETING - [MT-DUAL-AM-ADM-5020-1659] - [1659] - 2DO NIVEL - MATUTINA PESENCIAL'."""
    texto = normalizar_texto(shortname)
    codigos = re.findall(r"\[([^\]]+)\]", texto)
    partes = [p.strip() for p in re.sub(r"\[[^\]]+\]", "", texto).split(" - ") if p.strip()]
    materia = partes[0] if partes else texto
    nivel = next((p for p in partes if "NIVEL" in p.upper()), "")
    jornada = next(
        (p for p in partes if any(j in p.upper() for j in ("MATUTINA", "NOCTURNA", "VESPERTINA"))),
        "",
    )
    return {
        "materia": materia,
        "codigo": codigos[0] if codigos else slugificar(materia),
        "id_moodle": codigos[-1] if len(codigos) > 1 else "",
        "nivel": nivel,
        "jornada": jornada,
    }


def normalizar_nombre(valor):
    """Clave de comparación de nombres: mayúsculas, sin tildes/ñ y espacios simples."""
    texto = normalizar_texto(valor).upper()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z ]+", "", texto).strip()


def normalizar_celular(valor, codigo_pais="593"):
    """Celular a formato internacional sin '+' (el que usa wa.me) o '' si no es válido.

    '0995701594' -> '593995701594'; '+593 98 750 0902' -> '593987500902';
    '+1475802345' se respeta como número extranjero.
    """
    texto = normalizar_texto(valor)
    digitos = re.sub(r"\D", "", texto)
    if not digitos:
        return ""
    if digitos.startswith(codigo_pais):
        return digitos if len(digitos) == 12 else ""  # 593 + 9 dígitos
    if texto.startswith("+"):
        return digitos if 10 <= len(digitos) <= 15 else ""
    if len(digitos) == 10 and digitos.startswith("09"):
        return codigo_pais + digitos[1:]
    if len(digitos) == 9 and digitos.startswith("9"):
        return codigo_pais + digitos
    return ""
