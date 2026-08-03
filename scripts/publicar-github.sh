#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Publica el proyecto en GitHub.
#
#   bash scripts/publicar-github.sh
#
# Qué hace:
#   1. Limpia bloqueos y temporales que quedaron en .git
#   2. Reconstruye el índice respetando .gitignore (deja fuera .env, la base de
#      datos local, los estáticos generados y los reportes del EVA con datos
#      personales de estudiantes y docentes)
#   3. Consolida todo en un único commit limpio
#   4. Publica en la rama main
#
# Requisito: tener autenticación de GitHub configurada (token, gh o SSH).
# ---------------------------------------------------------------------------
set -euo pipefail

cd "$(dirname "$0")/.."
REMOTO="https://github.com/atenezacaf1990/Seguimiento_academico_wissen.git"

echo "==> 1/5 Limpiando bloqueos y temporales de git"
rm -f .git/*.lock
find .git -name 'tmp_obj_*' -delete 2>/dev/null || true
rm -f prueba_borrado.txt .DS_Store

echo "==> 2/5 Reconstruyendo el índice según .gitignore"
git reset -q
git add -A

echo "    Archivos que se publicarán: $(git ls-files | wc -l | tr -d ' ')"
if git ls-files | grep -qE '(^|/)\.env$|\.sqlite3|data/muestras/.*\.json$'; then
  echo "    ERROR: se coló un archivo sensible en el índice. Revise .gitignore." >&2
  git ls-files | grep -E '(^|/)\.env$|\.sqlite3|data/muestras/.*\.json$' >&2
  exit 1
fi

echo "==> 3/5 Consolidando en un commit limpio"
git config user.name  >/dev/null 2>&1 || git config user.name  "Andres Tenezaca Faican"
git config user.email >/dev/null 2>&1 || git config user.email "andrestenezaca13@gmail.com"

MENSAJE=$(cat <<'MSG'
Fase 1: Sistema de Seguimiento Académico WISSEN (Dimensión 1 · Docencia e interacción)

- Django 5 + DRF + MariaDB sobre Docker Compose (web, db, adminer)
- Modelo de datos separado en catálogos, staging, indicadores, ingesta y auditoría
- BSC institucional: 4 dimensiones, 22 atributos, 16 indicadores (8 calculables)
- Motor de cálculo extensible por registro de funciones (@registrar_calculo)
- Ingesta JSON/CSV/Excel con validación, errores por fila, histórico y hash SHA-256
- API REST /api/v1 con KPIs, series, rankings y tablas filtradas por rol
- Dashboards con Chart.js y DataTables; identidad institucional negro + tomate
- Roles Administrador/Coordinador/Docente/Consulta con alcance por carrera
- Exportación a Excel y PDF; modo claro y oscuro; diseño responsivo
- 25 pruebas automatizadas, documentación técnica e informe de despliegue

Los reportes del EVA con datos personales quedan fuera del repositorio.
MSG
)

if git rev-parse HEAD >/dev/null 2>&1; then
  git commit --amend -q -m "$MENSAJE"
else
  git commit -q -m "$MENSAJE"
fi

echo "==> 4/5 Configurando rama y remoto"
git branch -M main
if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "$REMOTO"
else
  git remote add origin "$REMOTO"
fi

echo "==> 5/5 Publicando en GitHub"
if ! git push -u origin main; then
  echo
  echo "El push fue rechazado. Suele ocurrir cuando el repositorio de GitHub ya"
  echo "tiene un commit inicial (por ejemplo un README creado al abrirlo)."
  echo "Si está seguro de que puede sobrescribirlo, ejecute:"
  echo
  echo "    git push -u origin main --force"
  echo
  exit 1
fi

echo
echo "Listo. Proyecto publicado en:"
echo "  $REMOTO"
