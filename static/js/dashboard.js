/* Construcción de gráficos Chart.js del dashboard ejecutivo. */
(function () {
  "use strict";
  const graficos = {};

  function textoTenue() {
    return document.documentElement.getAttribute("data-bs-theme") === "dark"
      ? "#93a1b8" : "#6B7688";
  }
  function colorRejilla() {
    return document.documentElement.getAttribute("data-bs-theme") === "dark"
      ? "rgba(255,255,255,.08)" : "rgba(16,24,40,.08)";
  }

  function opcionesBase(extra) {
    const base = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: textoTenue(), boxWidth: 12, font: { size: 11 } } },
        tooltip: { backgroundColor: "#0B3C8C", padding: 10, cornerRadius: 8 },
      },
      scales: {
        x: { ticks: { color: textoTenue(), font: { size: 10 } }, grid: { color: colorRejilla() } },
        y: { ticks: { color: textoTenue(), font: { size: 10 } }, grid: { color: colorRejilla() },
             beginAtZero: true },
      },
    };
    return Object.assign(base, extra || {});
  }

  function destruir(id) {
    if (graficos[id]) { graficos[id].destroy(); delete graficos[id]; }
  }

  function crear(id, configuracion) {
    const lienzo = document.getElementById(id);
    if (!lienzo) return null;
    destruir(id);
    graficos[id] = new Chart(lienzo, configuracion);
    return graficos[id];
  }

  /* --- Tarjetas KPI --- */
  async function pintarKpis(contenedorId) {
    const contenedor = document.getElementById(contenedorId);
    if (!contenedor) return;
    try {
      const datos = await WISSEN.obtener("/api/v1/kpis/");
      if (!datos.kpis.length) {
        contenedor.innerHTML =
          '<div class="col-12"><div class="alert alert-info mb-0">' +
          'Aún no hay indicadores calculados. Realice una carga de archivos del EVA.' +
          "</div></div>";
        return;
      }
      contenedor.innerHTML = datos.kpis.map(function (kpi) {
        const progreso = kpi.meta
          ? Math.min(100, Math.round((kpi.valor / kpi.meta) * 100)) : null;
        const detalle = kpi.numerador && kpi.denominador
          ? Math.round(kpi.numerador).toLocaleString("es-EC") + " de " +
            Math.round(kpi.denominador).toLocaleString("es-EC")
          : "";
        return (
          '<div class="col-xl-3 col-md-6"><div class="kpi ' + kpi.semaforo + '">' +
          '<span class="kpi-codigo">' + kpi.codigo + "</span>" +
          '<div class="kpi-etiqueta">' + kpi.nombre + "</div>" +
          '<div class="kpi-valor">' + WISSEN.formatear(kpi.valor, kpi.unidad) + "</div>" +
          '<div class="kpi-meta">' +
          (kpi.meta !== null ? "Meta: " + WISSEN.formatear(kpi.meta, kpi.unidad) + " · " : "") +
          detalle + "</div>" +
          (progreso !== null
            ? '<div class="kpi-progreso"><span style="width:' + progreso + "%;background:" +
              WISSEN.colorSemaforo(kpi.semaforo) + '"></span></div>'
            : "") +
          "</div></div>"
        );
      }).join("");
    } catch (error) {
      WISSEN.error("No se pudieron cargar los KPIs: " + error.message);
    }
  }

  /* --- Barras horizontales de ranking --- */
  async function pintarRanking(id, slug, opciones) {
    opciones = opciones || {};
    const datos = await WISSEN.obtener("/api/v1/ranking/" + slug + "/", {
      nivel: opciones.nivel || "CARRERA",
      limite: opciones.limite || 10,
      orden: opciones.orden || "desc",
    });
    crear(id, {
      type: "bar",
      data: {
        labels: datos.etiquetas,
        datasets: [{
          label: opciones.etiqueta || "Valor",
          data: datos.valores,
          backgroundColor: datos.valores.map(function (valor) {
            if (!opciones.meta) return WISSEN.paleta[0];
            return valor >= opciones.meta ? "#17A673"
              : valor >= opciones.meta * 0.8 ? "#F0A932" : "#E0455A";
          }),
          borderRadius: 6, maxBarThickness: 26,
        }],
      },
      options: opcionesBase({ indexAxis: "y", plugins: { legend: { display: false } } }),
    });
  }

  /* --- Serie histórica --- */
  async function pintarSerie(id, slug, etiqueta) {
    const datos = await WISSEN.obtener("/api/v1/series/" + slug + "/");
    crear(id, {
      type: "line",
      data: {
        labels: datos.etiquetas,
        datasets: [{
          label: etiqueta || slug, data: datos.valores, tension: .35, fill: true,
          borderColor: "#0B3C8C", pointBackgroundColor: "#0B3C8C",
          backgroundColor: "rgba(11,60,140,.12)", borderWidth: 2,
        }],
      },
      options: opcionesBase(),
    });
  }

  /* --- Donut --- */
  function pintarDonut(id, etiquetas, valores, colores) {
    crear(id, {
      type: "doughnut",
      data: {
        labels: etiquetas,
        datasets: [{ data: valores, backgroundColor: colores || WISSEN.paleta,
                     borderWidth: 0, hoverOffset: 8 }],
      },
      options: {
        responsive: true, maintainAspectRatio: false, cutout: "62%",
        plugins: { legend: { position: "bottom",
                             labels: { color: textoTenue(), boxWidth: 12, font: { size: 11 } } } },
      },
    });
  }

  /* --- Radar de la dimensión --- */
  function pintarRadar(id, etiquetas, valores, metas) {
    crear(id, {
      type: "radar",
      data: {
        labels: etiquetas,
        datasets: [
          { label: "Resultado", data: valores, borderColor: "#0B3C8C",
            backgroundColor: "rgba(11,60,140,.22)", pointBackgroundColor: "#0B3C8C" },
          { label: "Meta", data: metas, borderColor: "#F5A623", borderDash: [5, 4],
            backgroundColor: "rgba(245,166,35,.10)", pointBackgroundColor: "#F5A623" },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { labels: { color: textoTenue(), boxWidth: 12 } } },
        scales: {
          r: {
            suggestedMin: 0, suggestedMax: 100,
            angleLines: { color: colorRejilla() }, grid: { color: colorRejilla() },
            pointLabels: { color: textoTenue(), font: { size: 10 } },
            ticks: { display: false },
          },
        },
      },
    });
  }

  /* --- Gauge simulado (semicírculo) --- */
  function pintarGauge(id, valor, meta, etiqueta) {
    const seguro = Math.max(0, Math.min(100, valor || 0));
    const color = meta ? (seguro >= meta ? "#17A673" : seguro >= meta * 0.8 ? "#F0A932"
      : "#E0455A") : "#0B3C8C";
    crear(id, {
      type: "doughnut",
      data: {
        labels: [etiqueta || "Cumplimiento", "Restante"],
        datasets: [{ data: [seguro, 100 - seguro], backgroundColor: [color, colorRejilla()],
                     borderWidth: 0, circumference: 180, rotation: 270 }],
      },
      options: {
        responsive: true, maintainAspectRatio: false, cutout: "72%",
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
      },
      plugins: [{
        id: "textoGauge",
        afterDraw(grafico) {
          const { ctx, chartArea } = grafico;
          ctx.save();
          ctx.fillStyle = color;
          ctx.font = "700 26px Segoe UI, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(seguro.toFixed(1) + "%",
            (chartArea.left + chartArea.right) / 2, chartArea.bottom - 6);
          ctx.fillStyle = textoTenue();
          ctx.font = "500 11px Segoe UI, sans-serif";
          ctx.fillText(etiqueta || "", (chartArea.left + chartArea.right) / 2,
            chartArea.bottom + 14);
          ctx.restore();
        },
      }],
    });
  }

  /* --- Barras apiladas de distribución de inactividad --- */
  async function pintarDistribucion(id) {
    const datos = await WISSEN.obtener("/api/v1/distribucion-inactividad/");
    crear(id, {
      type: "bar",
      data: {
        labels: datos.etiquetas,
        datasets: [
          { label: "Estudiantes", data: datos.estudiantes, backgroundColor: "#0B3C8C",
            borderRadius: 5, maxBarThickness: 34 },
          { label: "Docentes", data: datos.docentes, backgroundColor: "#F5A623",
            borderRadius: 5, maxBarThickness: 34 },
        ],
      },
      options: opcionesBase(),
    });
  }

  window.WISSEN_GRAFICOS = {
    pintarKpis, pintarRanking, pintarSerie, pintarDonut, pintarRadar, pintarGauge,
    pintarDistribucion, crear, opcionesBase, graficos,
  };

  window.addEventListener("wissen:tema", function () {
    if (typeof window.recargarGraficos === "function") window.recargarGraficos();
  });
})();
