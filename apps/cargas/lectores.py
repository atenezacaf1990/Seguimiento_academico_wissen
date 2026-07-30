"""Lectura de archivos heterogéneos a una lista de diccionarios normalizados."""
import json
from pathlib import Path

import pandas as pd

from apps.cargas.models import CargaArchivo


class ErrorLectura(Exception):
    pass


def detectar_formato(nombre_archivo):
    extension = Path(nombre_archivo).suffix.lower()
    if extension == ".json":
        return CargaArchivo.Formato.JSON
    if extension in (".csv", ".txt"):
        return CargaArchivo.Formato.CSV
    if extension in (".xlsx", ".xls", ".xlsm"):
        return CargaArchivo.Formato.EXCEL
    raise ErrorLectura(f"Extensión no soportada: {extension}")


def _normalizar_claves(fila):
    return {str(k).strip(): ("" if v is None else v) for k, v in fila.items()}


def leer_json(ruta):
    with open(ruta, "r", encoding="utf-8-sig") as archivo:
        contenido = json.load(archivo)
    if isinstance(contenido, dict):
        for clave in ("data", "datos", "results", "registros"):
            if isinstance(contenido.get(clave), list):
                contenido = contenido[clave]
                break
        else:
            contenido = [contenido]
    if not isinstance(contenido, list):
        raise ErrorLectura("El JSON debe contener una lista de registros.")
    return [_normalizar_claves(f) for f in contenido if isinstance(f, dict)]


def leer_tabular(ruta, formato):
    if formato == CargaArchivo.Formato.CSV:
        marco = None
        for separador in (";", ",", "\t"):
            try:
                candidato = pd.read_csv(ruta, sep=separador, dtype=str,
                                        keep_default_na=False, encoding="utf-8-sig")
                if candidato.shape[1] > 1:
                    marco = candidato
                    break
                marco = marco if marco is not None else candidato
            except Exception:  # noqa: BLE001
                continue
        if marco is None:
            raise ErrorLectura("No se pudo interpretar el CSV.")
    else:
        marco = pd.read_excel(ruta, dtype=str, keep_default_na=False)
    marco.columns = [str(c).strip() for c in marco.columns]
    return [_normalizar_claves(f) for f in marco.to_dict(orient="records")]


def leer_archivo(ruta, formato=None):
    formato = formato or detectar_formato(ruta)
    if formato == CargaArchivo.Formato.JSON:
        return leer_json(ruta)
    return leer_tabular(ruta, formato)


def validar_columnas(filas, requeridas):
    """Devuelve la lista de columnas faltantes en la primera fila."""
    if not filas:
        return list(requeridas)
    presentes = {c.lower() for c in filas[0]}
    return [c for c in requeridas if c.lower() not in presentes]
