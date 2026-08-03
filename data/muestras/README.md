# Archivos de muestra

`BSC_Wissen.csv` — Balanced Scorecard institucional. Lo lee `python manage.py seed_bsc`
para crear dimensiones y atributos. **Sí** se versiona.

Los reportes exportados del EVA (`*.json`) contienen nombres y correos de estudiantes y
docentes, por lo que **no se versionan** (ver `.gitignore`). Colóquelos en esta carpeta y
ejecute:

```bash
docker compose exec web python manage.py importar_eva --directorio data/muestras
```

El comando reconoce el tipo de reporte por el nombre del archivo:

| Contiene en el nombre | Tipo de carga |
|---|---|
| `retroalimentaci…` + `tarea` | `retroalimentacion-tareas` |
| `docente` + `conexi…` | `inactividad-docentes` |
| `estudiante` + `conexi…` | `inactividad-estudiantes` |

La fecha de corte se deduce del timestamp que el EVA agrega al nombre; puede forzarse con
`--tipo` y `--fecha-corte`.
