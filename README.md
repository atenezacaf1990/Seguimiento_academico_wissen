# Sistema de Seguimiento Académico · WISSEN

Plataforma web de dashboards ejecutivos para el **Instituto Superior Tecnológico
Tecniempresarial WISSEN** (Cuenca, Azuay), construida sobre el Balanced Scorecard
institucional (`BSC_Wissen.csv`) y con la identidad visual del instituto.

**Fase 1 (esta entrega):** Dimensión 1 · *Docencia e interacción*, alimentada con datos
del **EVA (Moodle)** cargados manualmente en JSON / CSV / Excel. La arquitectura queda
lista para consumir después las APIs de Moodle, Microsoft Teams y SGA sin rehacer el
modelo ni los dashboards.

## Puesta en marcha (Docker)

```bash
cp .env.example .env          # ajuste credenciales si lo desea
docker compose up -d --build  # MariaDB + Django + Adminer
docker compose logs -f web    # espere "Starting development server"
```

| Servicio | URL | Notas |
|---|---|---|
| Aplicación | http://localhost:8000 | Dashboards y módulos |
| Admin Django | http://localhost:8000/admin/ | Configuración fina |
| API REST | http://localhost:8000/api/v1/ | Navegable (DRF) |
| Adminer (BD) | http://localhost:8080 | Servidor `db`, usuario `wissen` |

El `entrypoint.sh` aplica migraciones, carga el BSC y crea los usuarios iniciales:

| Usuario | Contraseña | Rol |
|---|---|---|
| `admin` | `Admin2026*` | Administrador |
| `coordinador` | `Wissen2026*` | Coordinador académico |
| `docente` | `Wissen2026*` | Docente |
| `consulta` | `Wissen2026*` | Consulta |

> Cambie estas contraseñas antes de cualquier uso real.

### Cargar los datos del EVA

Opción A — desde la interfaz: **Nueva carga**, elija el tipo de reporte, el archivo y la
fecha de corte.

Opción B — por lotes, con los archivos ya incluidos en `data/muestras/`:

```bash
docker compose exec web python manage.py importar_eva --directorio data/muestras
```

Resultado con los archivos de muestra: 2.343 registros procesados, 0 errores,
9 carreras, 180 cursos, 682 actividades, 51 docentes y 205 estudiantes.

## Comandos útiles

```bash
docker compose exec web python manage.py test apps        # 25 pruebas
docker compose exec web python manage.py seed_bsc         # recarga el BSC (idempotente)
docker compose exec web python manage.py createsuperuser
docker compose down -v                                    # borra también la BD
```

## Ejecución sin Docker (opcional)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.sqlite .env            # usa SQLite en lugar de MariaDB
python manage.py migrate && python manage.py seed_bsc && python manage.py crear_usuarios_demo
python manage.py importar_eva && python manage.py runserver
```

## Publicación en GitHub

```bash
bash scripts/publicar-github.sh
```

El script reconstruye el índice respetando `.gitignore`, verifica que no se publique
ningún archivo sensible, consolida el trabajo en un commit y sube la rama `main`.
Quedan fuera del repositorio: `.env`, la base de datos local, los estáticos generados
y los reportes del EVA con datos personales de estudiantes y docentes.

## Documentación

| Documento | Contenido |
|---|---|
| [docs/01-arquitectura.md](docs/01-arquitectura.md) | Arquitectura, capas y decisiones de diseño |
| [docs/02-modelo-datos.md](docs/02-modelo-datos.md) | Modelo entidad-relación y diccionario de datos |
| [docs/03-ux-ui.md](docs/03-ux-ui.md) | Wireframes, sistema visual y componentes |
| [docs/04-manual-instalacion.md](docs/04-manual-instalacion.md) | Instalación paso a paso y solución de problemas |
| [docs/05-manual-tecnico.md](docs/05-manual-tecnico.md) | API, motor de cálculo y cómo añadir indicadores |
| [docs/06-manual-usuario.md](docs/06-manual-usuario.md) | Guía por rol y lectura de los dashboards |
| [docs/Informe-ejecutivo-despliegue-WISSEN.docx](docs/Informe-ejecutivo-despliegue-WISSEN.docx) | Informe ejecutivo de despliegue para el comité técnico |

## Estructura

```
config/            Configuración Django (base / dev / prod)
apps/
  core/            Auditoría, fuentes de datos, períodos, parámetros, permisos
  authentication/  Usuario institucional y roles
  carreras/ cursos/ docentes/ estudiantes/   Catálogos académicos
  indicadores/     BSC: dimensiones, atributos, indicadores, valores y motor de cálculo
  cargas/          Ingesta de archivos: lectores, procesadores, histórico y errores
  dashboard/       Vistas de los tableros
  api/             API REST (DRF) que alimenta los gráficos
  reports/         Exportación a Excel y PDF
templates/ static/ media/ data/muestras/ docs/
```

## Estado del BSC en esta fase

8 de 16 indicadores de la Dimensión 1 se calculan con los datos disponibles del EVA. Los
restantes quedan definidos en el sistema y marcados como *pendientes de fuente* (Teams,
SGA o encuestas), de modo que aparezcan automáticamente al conectar esos orígenes.
