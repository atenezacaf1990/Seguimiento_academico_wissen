# 2. Modelo de datos

## 2.1 Bloques del esquema

| Bloque | Modelos | Propósito |
|---|---|---|
| Configuración | `Fuente`, `PeriodoAcademico`, `ParametroSistema` | Orígenes, períodos y umbrales editables |
| Usuarios | `Usuario` | Autenticación, rol y alcance de datos |
| Catálogos | `Carrera`, `Nivel`, `Curso`, `Actividad`, `Docente`, `AsignacionDocente`, `Estudiante`, `Matricula` | Entidades académicas normalizadas |
| BSC | `Dimension`, `Atributo`, `Indicador` | Definición del Balanced Scorecard |
| Resultados | `ValorIndicador`, `EjecucionCalculo` | Valores calculados e histórico + bitácora |
| Ingesta | `TipoCarga`, `CargaArchivo`, `ErrorCarga` | Esquemas esperados, bitácora y errores |
| Staging | `RegistroRetroalimentacion`, `RegistroInactividadDocente`, `RegistroInactividadEstudiante` | Datos crudos por carga |

## 2.2 Diagrama entidad-relación

```mermaid
erDiagram
    FUENTE ||--o{ TIPO_CARGA : define
    FUENTE ||--o{ INDICADOR : alimenta
    PERIODO_ACADEMICO ||--o{ CARGA_ARCHIVO : contextualiza
    PERIODO_ACADEMICO ||--o{ CURSO : agrupa

    USUARIO ||--o{ CARGA_ARCHIVO : registra
    USUARIO }o--o{ CARRERA : "alcance de consulta"
    USUARIO }o--|| DOCENTE : "vínculo rol docente"

    CARRERA ||--o{ NIVEL : contiene
    CARRERA ||--o{ CURSO : ofrece
    NIVEL ||--o{ CURSO : ubica
    CURSO ||--o{ ACTIVIDAD : publica
    CURSO ||--o{ ASIGNACION_DOCENTE : asigna
    CURSO ||--o{ MATRICULA : matricula
    DOCENTE ||--o{ ASIGNACION_DOCENTE : dicta
    ESTUDIANTE ||--o{ MATRICULA : cursa

    DIMENSION ||--o{ ATRIBUTO : agrupa
    ATRIBUTO ||--o{ INDICADOR : mide
    INDICADOR ||--o{ VALOR_INDICADOR : resulta
    INDICADOR }o--o{ TIPO_CARGA : "se recalcula con"

    TIPO_CARGA ||--o{ CARGA_ARCHIVO : valida
    CARGA_ARCHIVO ||--o{ ERROR_CARGA : reporta
    CARGA_ARCHIVO ||--o{ REGISTRO_RETROALIMENTACION : contiene
    CARGA_ARCHIVO ||--o{ REGISTRO_INACTIVIDAD_DOCENTE : contiene
    CARGA_ARCHIVO ||--o{ REGISTRO_INACTIVIDAD_ESTUDIANTE : contiene
    CARGA_ARCHIVO ||--o{ VALOR_INDICADOR : origina

    REGISTRO_RETROALIMENTACION }o--|| CURSO : de
    REGISTRO_RETROALIMENTACION }o--|| ACTIVIDAD : sobre
    REGISTRO_RETROALIMENTACION }o--|| DOCENTE : responsable
    REGISTRO_INACTIVIDAD_DOCENTE }o--|| DOCENTE : sobre
    REGISTRO_INACTIVIDAD_ESTUDIANTE }o--|| ESTUDIANTE : sobre

    VALOR_INDICADOR }o--o| CARRERA : desagrega
    VALOR_INDICADOR }o--o| CURSO : desagrega
    VALOR_INDICADOR }o--o| DOCENTE : desagrega
    VALOR_INDICADOR }o--o| ESTUDIANTE : desagrega
```

## 2.3 Diccionario: tablas centrales

### `indicadores_indicador`
| Campo | Tipo | Descripción |
|---|---|---|
| `codigo` | char(20) único | Código BSC (`1.4.1`) |
| `slug` | slug único | Clave técnica: liga el indicador con su función de cálculo y con la API |
| `metrica` / `formula` | texto | Definición documentada tomada del BSC |
| `unidad` | enum | PORCENTAJE, PROMEDIO, CONTEO, DIAS, ESCALA |
| `sentido` | enum | MAYOR o MENOR es mejor: determina el semáforo |
| `meta`, `umbral_alerta`, `linea_base` | decimal | Referencias del BSC, editables |
| `calculable` | bool | Existe función registrada y datos disponibles |
| `visible_dashboard` | bool | Aparece o no en las tarjetas KPI |

### `indicadores_valorindicador`
| Campo | Descripción |
|---|---|
| `indicador`, `periodo`, `fecha_corte` | Identidad temporal del resultado |
| `nivel_agregacion` | INSTITUCION / CARRERA / NIVEL / CURSO / DOCENTE / ESTUDIANTE |
| `carrera`, `nivel`, `curso`, `docente`, `estudiante` | FKs opcionales según el nivel |
| `valor`, `numerador`, `denominador` | Resultado y su trazabilidad aritmética |
| `meta_referencia` | Meta vigente al momento del cálculo (evita reescribir la historia) |
| `detalle` | JSON con desagregados y criterios aplicados |
| `carga` | Carga que originó el valor |

Índices: `(indicador, fecha_corte, nivel_agregacion)` y `(nivel_agregacion, carrera)`.
Restricción única sobre indicador + corte + nivel + entidades.

### `cargas_cargaarchivo`
Bitácora completa exigida por el proyecto: `tipo_carga`, `archivo`, `formato`,
`hash_archivo` (SHA-256, detecta duplicados), `fecha_corte`, `reemplazar_datos`,
`estado`, `total_registros`, `registros_ok`, `registros_error`, `mensaje`, `vigente`,
`creado_por`, `creado_en`, `procesado_en`.

## 2.4 Normalización aplicada a los datos del EVA

| Dato de origen | Tratamiento |
|---|---|
| `"TECNOLOGIA SUPERIOR EN ADMINISTRACION - DUAL [21]"` | El corchete es el **período**, no la carrera: el código de carrera se deriva del nombre (`codigo_desde_nombre`). Sin esto, nueve carreras colapsaban en una. |
| `"MARKETING - [MT-DUAL-AM-ADM-5020-1659] - [1659] - 2DO NIVEL - MATUTINA"` | Se separa en materia, código de curso, id Moodle, nivel y jornada |
| `"34 días"` | Entero 34 |
| `"25/06/2026 06:40"` | `DateTimeField` con zona `America/Guayaquil` |
| `promedio_calificacion` vacío | `NULL` (no cero), para no contaminar promedios |

## 2.5 Limitaciones conocidas de la fuente actual

1. **Sin matrícula total.** Los reportes de inactividad solo listan a quienes ya están
   inactivos, por lo que no hay denominador poblacional. Los indicadores 1.1.2 y 1.2.2
   quedan definidos pero `calculable=False`, y el riesgo académico se expresa como
   conteo. Al cargar la nómina/matrícula del SGA pasan a porcentaje sin cambios de
   esquema.
2. **Escala de calificaciones heterogénea.** El reporte no envía `grademax`: conviven
   notas /10, /20 y /100. El indicador 1.8.1 se calcula pero se excluye de las tarjetas
   KPI (`visible_dashboard=False`) hasta que la fuente entregue la escala.
3. **Fechas de entrega ausentes.** El SLA de "retroalimentación dentro de N días" del BSC
   se aproxima con "% de tareas calificadas que tienen comentario"; el modelo
   `Actividad.fecha_limite` ya está previsto para medir el plazo real.
