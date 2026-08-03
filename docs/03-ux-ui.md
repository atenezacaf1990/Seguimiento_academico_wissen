# 3. Diseño UX/UI

## 3.1 Principios

1. **Dato antes que decoración.** Estilo Power BI / Looker Studio: tarjetas KPI con
   semáforo, gráficos limpios, sin sombras ni animaciones innecesarias.
2. **Jerarquía de lectura.** Contexto (totales) → KPIs del BSC → gráficos comparativos →
   tabla de detalle exportable.
3. **Un solo patrón de navegación.** Barra lateral fija por módulo, filtros globales
   siempre en la misma posición.
4. **Semáforo consistente.** Verde = cumple la meta; ámbar = entre umbral y meta; rojo =
   bajo el umbral de alerta; gris = sin meta o sin dato. Nunca solo color: siempre valor
   numérico y meta visibles.

## 3.2 Wireframe · Dashboard ejecutivo

```
┌────────────┬──────────────────────────────────────────────────────────────────┐
│  ◤◥ WISSEN │ ☰  Dashboard ejecutivo · Dimensión 1        🌙  [AT] Andrés ▾    │
│  (logotipo)│                                                                  │
│            ├──────────────────────────────────────────────────────────────────┤
│ DASHBOARDS │ Corte [29/07/2026 ▾]  Carrera [Todas ▾]   Limpiar  [xls] [pdf]   │
│ ▸Ejecutivo │ ┌─────────┐┌─────────┐┌─────────┐┌─────────┐                     │
│  Carrera   │ │Carreras ││Cursos   ││Docentes ││Estudiant│  contexto           │
│  Curso     │ │    9    ││   180   ││   51    ││   205   │                     │
│  Docente   │ └─────────┘└─────────┘└─────────┘└─────────┘                     │
│  Estudiante│ ┌─────────┐┌─────────┐┌─────────┐┌─────────┐                     │
│            │ │1.4.1 🔴 ││1.4.2 🔴 ││1.5.1 🔴 ││1.4.3 🔴 │  KPIs del BSC       │
│ GESTIÓN    │ │ 40.4 %  ││ 64.4 %  ││ 63.0 %  ││  443    │                     │
│  Indicador.│ │meta 90  ││meta 95  ││meta 85  ││meta 0   │                     │
│  Nueva carg│ └─────────┘└─────────┘└─────────┘└─────────┘                     │
│  Histórico │ ┌────────────────────────────────┐┌───────────────────────────┐  │
│  Reportes  │ │ Retroalimentación por carrera  ││ Radar de la Dimensión 1   │  │
│            │ │ ▇▇▇▇▇▇▇▇ 62.3                  ││        ╱╲                 │  │
│ ADMIN      │ │ ▇▇▇▇▇▇▇  61.0                  ││      ╱    ╲  resultado    │  │
│  Usuarios  │ │ ▇▇▇▇▇    54.1                  ││     ╲     ╱  meta         │  │
│  Config.   │ └────────────────────────────────┘└───────────────────────────┘  │
│            │ ┌──────────┐┌──────────┐┌──────────────────────────────────────┐ │
│ Período    │ │  Gauge   ││  Donut   ││ Distribución de inactividad (barras) │ │
│ 2026-1     │ │ 40.4 %   ││ inactivos││ 15-21 · 22-30 · 31-60 · 61-90 · >90  │ │
│            │ └──────────┘└──────────┘└──────────────────────────────────────┘ │
│            │ ┌──────────────────────────────────────────────────────────────┐ │
│            │ │ Detalle por curso  [Excel][PDF][Imprimir]  buscar: [______]  │ │
│            │ │ Carrera │Nivel│Curso│Docente│Activ│Entreg│Calif│%Retro│Prom  │ │
│            │ └──────────────────────────────────────────────────────────────┘ │
└────────────┴──────────────────────────────────────────────────────────────────┘
```

## 3.3 Wireframe · Nueva carga

```
┌─────────────────────────────────────────┬──────────────────────────────────┐
│ Nueva carga de información              │ Formatos admitidos               │
│ Tipo de carga    [EVA · Tareas… ▾]      │ • JSON, CSV, Excel               │
│ Archivo          [Seleccionar…]         │ • Columnas obligatorias por tipo │
│ Período          [2026-1 ▾]             │ • Errores listados por fila      │
│ Fecha de corte   [29/07/2026]           │                                  │
│ ☑ Reemplazar datos del mismo corte      │ ⚠ Las cargas previas se marcan   │
│ [ Validar y procesar ]  [ Cancelar ]    │   como no vigentes (histórico)   │
└─────────────────────────────────────────┴──────────────────────────────────┘
                      ↓ SweetAlert2 de confirmación
        ↓ resultado: 1725/1725 registros · PROCESADO · detalle de errores
```

## 3.4 Sistema visual

La identidad es **negro dominante con tomate de acento**, muestreada con Pillow del
logotipo oficial (`static/img/logo-wissen-oficial.png`).

| Rol | Color | Uso |
|---|---|---|
| Negro institucional | `#101010` | Botones primarios, barras de progreso, encabezado del PDF |
| Carbón | `#1F1D1C` | Degradado de la barra lateral, tooltips, series neutras |
| **Tomate (acento)** | `#E0553C` | Ítem activo del menú, enlaces, primera serie de gráficos, hover de acción |
| Naranja | `#F0A020` | Segunda serie cálida |
| Ámbar | `#F8C820` | Tercera serie cálida |
| Rojo profundo | `#A81818` | Cuarta serie |
| Terracota | `#B86858` | Quinta serie |

El peso visual lo lleva el negro; el tomate aparece en pocos elementos para que
funcione como señal y no como fondo. En modo oscuro la acción principal se invierte
(fondo tomate) porque el negro dejaría de contrastar.

**Semáforo, deliberadamente distinto del acento.** Como el tomate es cálido y cercano
al rojo, los estados usan tonos que no se confunden con él:

| Estado | Color | Contraste con la identidad |
|---|---|---|
| Éxito | `#12805A` | Verde profundo, ajeno a la paleta cálida |
| Advertencia | `#C98407` | Ámbar apagado, más oscuro que el `#F8C820` de marca |
| Peligro | `#C81E1E` | Rojo puro y profundo frente al tomate anaranjado `#E0553C` |

Además, el estado nunca se comunica solo con color: la tarjeta muestra valor, meta y
etiqueta textual.

| Elemento | Valor |
|---|---|
| Logotipo | Versión blanca sobre superficies negras (barra lateral, panel de login); versión oficial de texto negro sobre superficies claras; isotipo a color para el favicon |
| Tipografía | Segoe UI / system-ui |
| Radio de tarjeta | 14 px · sombra suave de dos capas |
| Iconografía | Bootstrap Icons |
| Temas | Claro (fondo `#F4F3F2`, tarjetas blancas) y oscuro (fondo `#0E0E0E`, tarjetas `#1A1918`); preferencia guardada en `localStorage` y reflejada en los gráficos |

## 3.5 Componentes

| Componente | Implementación |
|---|---|
| Tarjeta KPI | `.kpi` + barra de semáforo + progreso hacia la meta; se construye desde `/api/v1/kpis/` |
| Barras / líneas / donut / radar / gauge | `static/js/dashboard.js` sobre Chart.js (el gauge es un doughnut semicircular con plugin de texto) |
| Tabla | DataTables con búsqueda, orden, paginación y botones Excel / PDF / Imprimir |
| Confirmaciones | SweetAlert2 vía `data-confirmar` en el formulario |
| Filtros globales | `templates/includes/_filtros.html`; viajan por querystring y los reusa la API |

## 3.6 Responsive y accesibilidad

- ≥1200 px: 4 KPIs por fila. 768–1199 px: 2 por fila. <768 px: 1 por fila y barra lateral
  colapsable.
- Contraste AA sobre fondos claros y oscuros; foco visible en controles.
- Estado nunca comunicado solo por color (valor + meta + etiqueta textual).
- Regla `@media print` para imprimir el tablero sin navegación.
