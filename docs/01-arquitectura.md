# 1. Arquitectura del sistema

## 1.1 Objetivo arquitectónico

El sistema debe responder hoy con cargas manuales de archivos del EVA y mañana con APIs
de Moodle, Teams y SGA, **sin rehacer el modelo de datos ni los dashboards**. Todo el
diseño gira alrededor de esa restricción.

## 1.2 Capas

```
┌──────────────────────────────────────────────────────────────────────┐
│ PRESENTACIÓN   Bootstrap 5 · Chart.js · DataTables · SweetAlert2     │
│                Plantillas Django + JS ES6 (sin framework SPA)        │
└───────────────▲──────────────────────────────────────────────────────┘
                │ JSON (fetch)
┌───────────────┴──────────────────────────────────────────────────────┐
│ API            Django REST Framework · /api/v1/                      │
│                Catálogos, valores y endpoints agregados (KPIs)       │
└───────────────▲──────────────────────────────────────────────────────┘
                │
┌───────────────┴──────────────────────────────────────────────────────┐
│ DOMINIO        indicadores/calculos.py  (registro de cálculos)       │
│                indicadores/servicios.py (recálculo y consultas)      │
│                cargas/servicios.py      (orquestación de ingesta)    │
│                cargas/procesadores.py   (normalización por reporte)  │
└───────────────▲──────────────────────────────────────────────────────┘
                │
┌───────────────┴──────────────────────────────────────────────────────┐
│ DATOS          MariaDB · Catálogos | Staging | Indicadores | Auditoría│
└───────────────▲──────────────────────────────────────────────────────┘
                │
┌───────────────┴──────────────────────────────────────────────────────┐
│ INGESTA        Hoy: archivos JSON/CSV/Excel                          │
│                Mañana: clientes API Moodle / Teams / SGA             │
└──────────────────────────────────────────────────────────────────────┘
```

## 1.3 Flujo de datos

```
Archivo del EVA
   → CargaArchivo (bitácora: usuario, fecha, hash, estado)
   → Lector (JSON/CSV/Excel → lista de dicts)
   → Validación de columnas obligatorias → ErrorCarga por fila
   → Procesador: normaliza y crea/actualiza catálogos + registros de staging
   → Motor de cálculo: genera ValorIndicador por nivel de agregación
   → API REST → Dashboards, tablas y exportaciones
```

## 1.4 Decisiones de arquitectura y su porqué

**D1 · Separación staging / catálogos / indicadores.** Los archivos llegan con textos
crudos (`"TECNOLOGIA SUPERIOR EN ADMINISTRACION - DUAL [21]"`). El staging
(`RegistroRetroalimentacion`, `RegistroInactividad*`) conserva el dato original y su
carga; los catálogos guardan entidades normalizadas y reutilizables; los indicadores
guardan resultados. Consecuencia: se puede reprocesar o auditar sin perder el origen, y
las APIs futuras escribirán en el mismo staging.

**D2 · `ValorIndicador` genérico en lugar de una tabla por indicador.** Un único modelo
con `nivel_agregacion` (INSTITUCIÓN / CARRERA / NIVEL / CURSO / DOCENTE / ESTUDIANTE) y
FKs opcionales. Añadir un indicador no cambia el esquema, no requiere migraciones y los
dashboards lo consumen automáticamente.

**D3 · Registro de funciones de cálculo.** `@registrar_calculo("slug")` asocia un
indicador del BSC con su función. El indicador es *dato* (editable por el Departamento de
Calidad en el admin: metas, umbrales, visibilidad); el cálculo es *código*. Alta de un
indicador nuevo = 1 registro + 1 función, sin tocar vistas ni plantillas.

**D4 · Histórico por `fecha_corte`, sin borrado físico.** Cada carga se marca
`vigente=True` y las anteriores del mismo tipo y corte pasan a `vigente=False`. Los
cálculos filtran `carga__vigente=True`. Así "reemplazar datos" es reversible y las series
temporales se construyen solas.

**D5 · Cálculo por lotes, no en tiempo de consulta.** Los KPIs se precalculan al cargar
(o con *Recalcular*) y se leen indexados. El dashboard responde igual con 2.000 o con
2.000.000 de registros de staging.

**D6 · Autorización por alcance, no solo por permiso.** `Usuario.rol` define qué módulos
ve; `Usuario.carreras` y `docente_vinculado` definen **qué filas** ve. El filtro se
aplica en un único punto (`core/permisos.py`) que usan vistas y API.

**D7 · Server-side rendering + API.** Sin SPA: menos complejidad operativa para el
instituto. Las plantillas dan la estructura y la API alimenta gráficos y tablas, lo que
mantiene una sola fuente de verdad numérica para pantalla y exportaciones.

**D8 · Parámetros de negocio en base de datos.** Umbrales (días sin conexión, SLA de
retroalimentación) viven en `ParametroSistema`; cambiarlos no exige desplegar.

## 1.5 Contenedores

| Servicio | Imagen | Rol |
|---|---|---|
| `db` | mariadb:11.4 | Persistencia, utf8mb4, volumen `mariadb_data` |
| `web` | python:3.13-slim | Django + DRF, espera a la BD vía healthcheck |
| `adminer` | adminer | Inspección de la BD en desarrollo |

## 1.6 Preparación para las integraciones

| Fuente | Estado | Punto de extensión |
|---|---|---|
| EVA (Moodle) | Operativo por archivo | `Fuente.tipo=API`, `url_base`; nuevo procesador que escriba el mismo staging |
| Teams | Definido en el BSC, sin datos | Indicadores 1.1.1 y 1.2.1 ya creados, `calculable=False` |
| SGA | Definido en el BSC, sin datos | Habilita denominadores de matrícula (1.1.2, 1.2.2) |
| Encuestas | Definido en el BSC, sin datos | Indicadores 1.3.1 y 1.8.2 |

Cuando exista una API, el cambio se limita a: (a) un cliente HTTP que produzca filas
equivalentes, (b) un `TipoCarga` con `fuente.tipo=API`. Validación, staging, cálculo,
histórico, dashboards y exportaciones permanecen intactos.
