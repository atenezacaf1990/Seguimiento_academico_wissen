# 6. Manual de usuario

## 6.1 Ingreso

1. Abra http://localhost:8000 (o la dirección institucional).
2. Ingrese usuario y contraseña. Si no los tiene, solicítelos al Administrador.
3. El botón 🌙 de la barra superior alterna entre modo claro y oscuro; la preferencia se
   recuerda en su navegador.

## 6.2 Qué ve cada rol

| Rol | Alcance de datos | Puede cargar archivos | Puede administrar usuarios |
|---|---|---|---|
| Administrador | Toda la institución | Sí | Sí |
| Coordinador | Institución o solo sus carreras asignadas | Sí | No |
| Docente | Sus cursos y su desempeño | No | No |
| Consulta | Solo lectura de lo autorizado | No | No |

## 6.3 Dashboard ejecutivo

**Tarjetas de contexto.** Carreras, cursos, docentes y estudiantes registrados a partir de
las cargas.

**Tarjetas KPI.** Un indicador del BSC cada una: código, valor, meta y barra de color.

| Color | Significado | Acción sugerida |
|---|---|---|
| Verde | Cumple la meta | Sostener |
| Ámbar | Entre el umbral de alerta y la meta | Vigilar y acordar plan |
| Rojo | Bajo el umbral de alerta | Intervención inmediata |
| Gris | Sin meta definida o sin dato | Definir meta o cargar la fuente |

**Gráficos.**

- *Retroalimentación por carrera*: barras horizontales, coloreadas según cercanía a la
  meta. Identifica dónde intervenir primero.
- *Radar de la Dimensión 1*: compara resultado y meta de todos los indicadores
  porcentuales en una sola vista.
- *Gauge de cumplimiento*: foco en el indicador 1.4.1 con su aritmética explícita.
- *Donut de estudiantes inactivos por carrera*: concentración del problema.
- *Distribución de inactividad*: severidad por rangos de días (15-21 … >90).
- *Evolución histórica*: serie por fecha de corte; el selector cambia de indicador.
- *Docentes con más pendientes por calificar*: bandeja priorizada para coordinación.

**Tabla de detalle.** Por curso y docente, con búsqueda, ordenamiento y exportación a
Excel, PDF o impresión.

## 6.4 Filtros globales

`Fecha de corte` y `Carrera` (y `Curso` o `Docente` en sus tableros) se aplican a KPIs,
gráficos y tablas a la vez. *Limpiar* vuelve al último corte institucional. Los botones
Excel/PDF de la barra de filtros exportan exactamente lo filtrado.

## 6.5 Tableros específicos

- **Por carrera**: KPIs de la carrera, ranking de sus cursos, evolución y listado de
  estudiantes sin conexión.
- **Por curso**: KPIs del curso y todas sus actividades con entregas, calificadas y
  retroalimentadas.
- **Por docente**: KPIs individuales y detalle de actividades con la columna de
  pendientes por calificar.
- **Estudiantes**: listado priorizado por días sin conexión, con carrera, nivel, curso y
  último acceso.

## 6.6 Cargar información (Administrador y Coordinador)

1. **Nueva carga** en el menú lateral.
2. Elija el **tipo de carga**; el panel derecho indica las columnas obligatorias.
3. Seleccione el archivo (JSON, CSV o Excel; hasta 25 MB).
4. Confirme **período** y **fecha de corte** (la fecha a la que corresponde la
   información, no la de subida).
5. Deje activo *Reemplazar datos* para que este archivo sea la versión vigente de ese
   corte; la carga anterior no se borra, queda como no vigente.
6. **Validar y procesar**. Verá cuántos registros se procesaron y, si hubo problemas, la
   lista de errores con número de fila y motivo.

Corrija el archivo y vuelva a cargarlo, o use **Reprocesar** en la pantalla de detalle si
solo desea repetir la lectura del mismo archivo.

### Los tres reportes del EVA en esta fase

| Reporte | Columnas obligatorias |
|---|---|
| Tareas calificadas con retroalimentación | `email`, `carrera`, `shortname_curso`, `materia`, `tarea`, `total_entregas`, `total_calificadas`, `total_con_retroalimentacion` |
| Docentes sin conexión | `email`, `carrera`, `curso`, `dias_sin_conectarse` |
| Estudiantes sin conexión | `email`, `carrera`, `curso`, `dias_sin_conectarse` |

## 6.7 Histórico de cargas

Registra tipo, archivo, corte, estado, totales, vigencia, usuario y fecha. Es la
trazabilidad de la información: ante cualquier duda sobre una cifra, aquí consta qué
archivo la originó, quién lo subió y cuándo.

## 6.8 Indicadores (BSC)

Muestra las cuatro dimensiones del Balanced Scorecard. La Dimensión 1 está activa; las
demás quedan registradas para las siguientes fases. Cada indicador tiene su ficha con
métrica, unidad, periodicidad, línea base, meta, umbral y fuente, además de su serie
histórica y todos sus valores desagregados.

*Calculado* = hay datos y función de cálculo. *Pendiente de fuente* = está definido pero
requiere Teams, SGA o encuestas.

**Recalcular indicadores** (Administrador y Coordinador) recalcula todo con los datos
vigentes; úselo tras editar metas o umbrales.

## 6.9 Reportes

Elija corte y nivel de agregación y descargue en Excel o PDF. El archivo incluye valor,
meta, semáforo, numerador, denominador y entidad de cada indicador.

## 6.10 Preguntas frecuentes

**El dashboard dice que no hay indicadores calculados.** No se ha procesado ninguna carga
para ese corte. Cargue los archivos del EVA o cambie la fecha de corte.

**Un indicador aparece en gris.** No tiene meta definida, o su fuente aún no está
integrada. El Administrador puede fijar la meta en Configuración.

**El promedio de calificaciones no se muestra como KPI.** El reporte del EVA no envía la
nota máxima de cada actividad, por lo que conviven escalas /10, /20 y /100. El dato se
guarda y se ve en el detalle de curso y docente, pero no se promueve a tarjeta ejecutiva
hasta que la fuente entregue la escala.

**Veo menos carreras de las que existen.** Solo aparecen las carreras presentes en los
archivos cargados.

**¿Puedo comparar dos cortes?** Sí: el gráfico de evolución histórica y la ficha de cada
indicador muestran la serie completa por fecha de corte.
