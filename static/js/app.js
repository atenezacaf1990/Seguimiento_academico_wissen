/* Utilidades globales: tema, menú, formato, DataTables y notificaciones. */
(function () {
  "use strict";

  const raiz = document.documentElement;
  const CLAVE_TEMA = "wissen-tema";

  function aplicarTema(tema) {
    raiz.setAttribute("data-bs-theme", tema);
    const icono = document.querySelector("#btnTema i");
    if (icono) icono.className = tema === "dark" ? "bi bi-brightness-high" : "bi bi-moon-stars";
    window.dispatchEvent(new CustomEvent("wissen:tema", { detail: { tema } }));
  }

  const temaGuardado = localStorage.getItem(CLAVE_TEMA);
  if (temaGuardado) aplicarTema(temaGuardado);

  document.addEventListener("click", function (evento) {
    const botonTema = evento.target.closest("#btnTema");
    if (botonTema) {
      const nuevo = raiz.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
      localStorage.setItem(CLAVE_TEMA, nuevo);
      aplicarTema(nuevo);
    }
    const botonMenu = evento.target.closest("#btnMenu");
    if (botonMenu) document.getElementById("barraLateral").classList.toggle("oculta");
  });

  const WISSEN = {
    formatear(valor, unidad) {
      if (valor === null || valor === undefined) return "—";
      if (unidad === "PORCENTAJE") return Number(valor).toFixed(1) + " %";
      if (unidad === "CONTEO") return Number(valor).toLocaleString("es-EC");
      if (unidad === "DIAS") return Number(valor).toFixed(0) + " días";
      return Number(valor).toFixed(2);
    },
    colorSemaforo(estado) {
      return { exito: "#12805A", advertencia: "#C98407", peligro: "#C81E1E" }[estado] || "#6E6A67";
    },
    // Identidad negro + tomate: neutros oscuros como base y cálidos como acento
    paleta: ["#E0553C", "#1F1D1C", "#F0A020", "#6E6A67", "#F8C820",
             "#A81818", "#B86858", "#A8A29E", "#C97C5D", "#3F3D3B"],
    parametrosFiltro() {
      const parametros = new URLSearchParams(window.location.search);
      const salida = new URLSearchParams();
      ["periodo", "fecha_corte", "carrera", "curso", "docente"].forEach(function (clave) {
        if (parametros.get(clave)) salida.set(clave, parametros.get(clave));
      });
      return salida;
    },
    async obtener(url, extra) {
      const parametros = WISSEN.parametrosFiltro();
      if (extra) Object.entries(extra).forEach(([k, v]) => parametros.set(k, v));
      const separador = url.includes("?") ? "&" : "?";
      const cadena = parametros.toString();
      const respuesta = await fetch(url + (cadena ? separador + cadena : ""), {
        headers: { "X-Requested-With": "XMLHttpRequest" }, credentials: "same-origin",
      });
      if (!respuesta.ok) throw new Error("HTTP " + respuesta.status);
      return respuesta.json();
    },
    error(mensaje) {
      if (window.Swal) Swal.fire({ icon: "error", title: "Ups", text: mensaje });
      else console.error(mensaje);
    },
    confirmar(titulo, texto) {
      return Swal.fire({
        title: titulo, text: texto, icon: "question", showCancelButton: true,
        confirmButtonText: "Sí, continuar", cancelButtonText: "Cancelar",
        confirmButtonColor: "#101010",
      });
    },
    tabla(selector, opciones) {
      const base = {
        language: {
          url: "https://cdn.datatables.net/plug-ins/2.1.8/i18n/es-ES.json",
        },
        pageLength: 15,
        lengthMenu: [10, 15, 25, 50, 100],
        dom: "<'row mb-2'<'col-md-6'B><'col-md-6'f>>t<'row mt-2'<'col-md-5'i><'col-md-7'p>>",
        // dom.button.className reemplaza el "btn btn-secondary" que el tema Bootstrap 5
        // de DataTables Buttons añade por defecto (se veía como un bloque gris).
        buttons: { dom: { button: { className: "btn" } }, buttons: [
          { extend: "excelHtml5", text: '<i class="bi bi-file-earmark-excel"></i> Excel',
            className: "btn-sm btn-outline-success" },
          { extend: "pdfHtml5", text: '<i class="bi bi-file-earmark-pdf"></i> PDF',
            orientation: "landscape", pageSize: "A4",
            className: "btn-sm btn-outline-danger" },
          { extend: "print", text: '<i class="bi bi-printer"></i> Imprimir',
            className: "btn-sm btn-outline-secondary" },
        ] },
      };
      return new DataTable(selector, Object.assign(base, opciones || {}));
    },
  };

  window.WISSEN = WISSEN;

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-confirmar]").forEach(function (formulario) {
      formulario.addEventListener("submit", function (evento) {
        if (formulario.dataset.confirmado === "1") return;
        evento.preventDefault();
        WISSEN.confirmar("¿Confirmar acción?", formulario.dataset.confirmar).then(function (r) {
          if (r.isConfirmed) { formulario.dataset.confirmado = "1"; formulario.submit(); }
        });
      });
    });
    const formularioFiltros = document.getElementById("formFiltros");
    if (formularioFiltros) {
      formularioFiltros.querySelectorAll("select").forEach(function (campo) {
        campo.addEventListener("change", function () {
          // Al cambiar de período, la fecha de corte seleccionada ya no aplica:
          // se limpia para que el servidor proponga la última fecha del nuevo período.
          if (campo.name === "periodo") {
            const corte = formularioFiltros.querySelector('[name="fecha_corte"]');
            if (corte) corte.disabled = true;
          }
          formularioFiltros.submit();
        });
      });
    }
  });
})();
