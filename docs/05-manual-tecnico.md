# 5. Manual técnico

## 5.1 Mapa del código

| Ruta | Responsabilidad |
|---|---|
| `config/settings/{base,dev,prod}.py` | Configuración por entorno (`DJANGO_ENV`) |
| `apps/core/utils.py` | Normalización de textos, fechas y códigos del EVA |
| `apps/core/permisos.py` | Filtrado por alcance de rol (único punto de verdad) |
| `apps/cargas/lectores.py` | JSON / CSV / Excel → lista de diccionarios |
| `apps/cargas/procesadores.py` | Un procesador por reporte; crea catálogos y staging |
| `apps/cargas/servicios.py` | Orquesta validar → persistir → historizar → recalcular |
| `apps/indicadores/calculos.py` | Registro de funciones de cálculo por `slug` |
| `apps/indicadores/servicios.py` | Recálculo, series, rankings y consultas de KPI |
| `apps/api/views.py` | ViewSets y endpoints agregados |
| `static/js/dashboard.js` | Constructores de gráficos Chart.js |

## 5.2 API REST · `/api/v1/`

### Catálogos (solo lectura, filtrables y paginados)
`carreras/`, `cursos/`, `docentes/`, `estudiantes/`, `dimensiones/`, `indicadores/`,
`valores/`, `cargas/`.

Ejemplos: `?search=marketing`, `?carrera=3`, `?indicador__slug=retroalimentacion-tareas&nivel_agregacion=CURSO`.

### Endpoints agregados

| Endpoint | Devuelve |
|---|---|
| `GET kpis/` | Tarjetas KPI consolidadas para el corte y filtros vigentes |
| `GET resumen/` | Totales de catálogo y última carga |
| `GET series/<slug>/` | Serie histórica `{etiquetas, valores}` |
| `GET ranking/<slug>/?nivel=CARRERA&limite=10&orden=desc` | Ranking para barras |
| `GET distribucion-inactividad/` | Histograma por rangos de días |
| `GET tablas/retroalimentacion/` | Detalle por curso para DataTables |
| `GET tablas/inactividad/<estudiantes\|docentes>/` | Detalle de inactividad |
| `POST auth/token/` | Token para clientes externos |

Parámetros comunes: `fecha_corte` (`YYYY-MM-DD`), `carrera`, `curso`, `docente`.
Autenticación por sesión o token; toda respuesta ya viene filtrada por el alcance del rol.

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/token/ \
  -d "username=admin&password=Admin2026*"
curl -s http://localhost:8000/api/v1/kpis/ -H "Authorization: Token <TOKEN>"
```

## 5.3 Cómo agregar un indicador nuevo

**Paso 1 — declararlo.** En `apps/indicadores/management/commands/seed_bsc.py`, añada una
fila a `INDICADORES`:

```python
("1.6.2", "1.6", "participacion-foros", "Participación en foros",
 "PORCENTAJE", 75, 60, "MAYOR", "EVA", True,
 "N° estudiantes con al menos un aporte / matriculados × 100"),
```

**Paso 2 — calcularlo.** En `apps/indicadores/calculos.py`:

```python
@registrar_calculo("participacion-foros")
def calcular_participacion_foros(contexto):
    consulta = RegistroForo.objects.filter(
        fecha_corte=contexto.fecha_corte, carga__vigente=True)
    return _ratio_multinivel(consulta, "participantes", "matriculados")
```

**Paso 3 — aplicar.**

```bash
docker compose exec web python manage.py seed_bsc
docker compose exec web python manage.py shell -c \
  "from apps.indicadores.servicios import recalcular_indicadores; recalcular_indicadores()"
```

Aparece solo en el módulo de indicadores y en la API. Para mostrarlo como tarjeta KPI,
agregue su `slug` a `KPIS_DASHBOARD` en `apps/api/views.py`.

## 5.4 Cómo agregar un tipo de carga nuevo

1. **Modelo de staging** en `apps/cargas/models.py` heredando de `RegistroBase`.
2. **Procesador** en `apps/cargas/procesadores.py`:

```python
@registrar_procesador("participacion_foros")
class ProcesadorForos(ProcesadorBase):
    columnas_requeridas = ("email", "carrera", "curso", "aportes")

    def procesar_fila(self, fila, numero):
        carrera = self.obtener_carrera(fila.get("carrera"))
        curso = self.obtener_curso(carrera, None, fila.get("curso"))
        estudiante = self.obtener_estudiante(fila)
        return RegistroForo.objects.create(
            carga=self.carga, fecha_corte=self.carga.fecha_corte, datos_origen=fila,
            estudiante=estudiante, curso=curso,
            aportes=parsear_entero(fila.get("aportes")),
        )
```

3. **`TipoCarga`** en `TIPOS_CARGA` de `seed_bsc.py` con sus columnas obligatorias,
   `procesador` e indicadores a recalcular.
4. `makemigrations` + `migrate` + `seed_bsc`.

Las clases base ya resuelven de forma idempotente carrera, nivel, curso, actividad,
docente, estudiante, asignación y matrícula.

## 5.5 Motor de cálculo

```python
@dataclass
class Resultado:
    nivel_agregacion: str          # INSTITUCION | CARRERA | NIVEL | CURSO | DOCENTE | ESTUDIANTE
    valor: float | None
    numerador: float | None
    denominador: float | None
    carrera_id / nivel_id / curso_id / docente_id / estudiante_id: int | None
    detalle: dict                  # criterios y desagregados auxiliares
```

`recalcular_indicadores(fecha_corte, periodo, usuario, carga, slugs)`:

1. Crea `EjecucionCalculo` (bitácora).
2. Por cada indicador `activo` y `calculable`, ejecuta su función en una transacción.
3. Borra los valores previos de ese indicador y corte, e inserta los nuevos
   (`bulk_create`): la operación es idempotente y conserva los demás cortes.
4. Registra duración, conteos y errores por indicador; un fallo no aborta el resto.

Helpers disponibles: `_porcentaje`, `_agrupar_ratio`, `_ratio_multinivel` (calcula el
mismo ratio en institución, carrera, curso y docente en cuatro consultas agregadas).

## 5.6 Seguridad

| Control | Implementación |
|---|---|
| Autenticación | Sesión Django; `LoginRequiredMixin` en todas las vistas |
| Autorización de módulo | `RolRequeridoMixin`, `PuedeCargarDatosMixin` |
| Autorización de datos | `core/permisos.py` aplicado en vistas y API |
| CSRF | Middleware activo; formularios con `{% csrf_token %}` |
| Subida de archivos | Extensión y tamaño validados (25 MB), hash SHA-256, `upload_to` fuera de estáticos |
| Inyección SQL | Solo ORM y agregaciones parametrizadas |
| Auditoría | `ModeloAuditable` (`creado_por`, `creado_en`, `actualizado_en`) + bitácoras de carga y cálculo |
| Producción | `DJANGO_ENV=prod`: `DEBUG=False`, cookies HttpOnly, `X_FRAME_OPTIONS=DENY`, nosniff |

## 5.7 Pruebas

```bash
docker compose exec web python manage.py test apps          # 25 pruebas
docker compose exec web python manage.py test apps.cargas   # un módulo
```

Cobertura funcional: normalización de textos/fechas y no colapso de carreras;
validación de columnas; tolerancia a filas inválidas; historización al reemplazar;
exactitud aritmética de los indicadores; idempotencia de `seed_bsc`; correspondencia
entre indicadores `calculable` y funciones registradas; semáforos en ambos sentidos;
autenticación, alcance por rol y respuestas de la API.

## 5.8 Rendimiento

- Cálculo por lotes: 8 indicadores y 800 valores en ~0.2 s con 2.343 registros.
- Índices en `(fecha_corte, curso)`, `(fecha_corte, docente)`,
  `(fecha_corte, dias_sin_conexion)` y `(indicador, fecha_corte, nivel_agregacion)`.
- `select_related` en todas las tablas de detalle; las tablas se paginan en el cliente.
- Si el staging crece por encima de algunos millones de filas: particionar por
  `fecha_corte`, mover `recalcular_indicadores` a Celery y cachear `/api/v1/kpis/`.
