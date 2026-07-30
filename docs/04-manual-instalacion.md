# 4. Manual de instalación

## 4.1 Requisitos

| Requisito | Versión mínima | Comprobación |
|---|---|---|
| Docker Desktop / Engine | 24 | `docker --version` |
| Docker Compose | v2 | `docker compose version` |
| Git | 2.30 | `git --version` |
| RAM libre | 4 GB | — |
| Puertos libres | 8000, 8080, 3307 | — |

## 4.2 Instalación con Docker (recomendada)

```bash
git clone https://github.com/atenezacaf1990/Seguimiento_academico_wissen.git
cd Seguimiento_academico_wissen
cp .env.example .env
docker compose up -d --build
docker compose logs -f web
```

La primera construcción descarga imágenes y compila `mysqlclient` (3–6 minutos). El
arranque de `web` espera a que MariaDB responda y luego ejecuta automáticamente:

1. `migrate` — crea el esquema.
2. `collectstatic` — publica estáticos.
3. `seed_bsc` — carga dimensiones, atributos, 16 indicadores y 3 tipos de carga.
4. `crear_usuarios_demo` — crea un usuario por rol.

Verifique en http://localhost:8000 e ingrese con `admin` / `Admin2026*`.

## 4.3 Variables de entorno (`.env`)

| Variable | Ejemplo | Uso |
|---|---|---|
| `DEBUG` | `True` | Nunca `True` en producción |
| `SECRET_KEY` | cadena aleatoria larga | Firmas de sesión |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1,web` | Hosts permitidos |
| `DB_ENGINE` | `django.db.backends.mysql` | Use `...sqlite3` para pruebas locales |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` | `seguimiento_wissen` / `wissen` / … | Credenciales |
| `DB_HOST` / `DB_PORT` | `db` / `3306` | Nombre del servicio en Compose |
| `MARIADB_ROOT_PASSWORD` | … | Solo para el contenedor de BD |
| `TIME_ZONE` | `America/Guayaquil` | Zona horaria de los cortes |

## 4.4 Carga inicial de datos

```bash
# Por lotes, con los archivos incluidos en data/muestras/
docker compose exec web python manage.py importar_eva --directorio data/muestras

# Un archivo específico y una fecha de corte concreta
docker compose exec web python manage.py importar_eva \
  --archivo data/muestras/mi_reporte.json \
  --tipo retroalimentacion-tareas --fecha-corte 2026-07-29
```

El comando deduce el tipo por el nombre del archivo y la fecha de corte por el timestamp
que el EVA incluye en él; ambos pueden forzarse por parámetro.

## 4.5 Instalación sin Docker

```bash
python3.13 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.sqlite .env
python manage.py migrate
python manage.py seed_bsc
python manage.py crear_usuarios_demo
python manage.py importar_eva
python manage.py runserver
```

Para usar MariaDB sin Docker instale el cliente de desarrollo antes de `pip install`
(`default-libmysqlclient-dev` en Debian/Ubuntu, `mysql-client` con Homebrew en macOS).

## 4.6 Operación

```bash
docker compose ps                      # estado
docker compose logs -f web             # logs de la aplicación
docker compose restart web             # reiniciar tras cambiar .env
docker compose exec web bash           # shell del contenedor
docker compose exec web python manage.py test apps
docker compose down                    # detener (conserva la BD)
docker compose down -v                 # detener y BORRAR la BD
```

### Respaldo y restauración

```bash
docker compose exec db mariadb-dump -u root -p"$MARIADB_ROOT_PASSWORD" \
  seguimiento_wissen > respaldo_$(date +%F).sql

docker compose exec -T db mariadb -u root -p"$MARIADB_ROOT_PASSWORD" \
  seguimiento_wissen < respaldo_2026-07-29.sql
```

## 4.7 Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `port is already allocated` | 8000/8080/3307 ocupados | Cambie el mapeo en `docker-compose.yml` |
| `web` reinicia en bucle | MariaDB aún inicializando | `docker compose logs db`; el healthcheck tolera ~60 s |
| `Access denied for user` | `.env` cambiado con volumen existente | `docker compose down -v` y recrear |
| Caracteres raros en nombres | CSV en Latin-1 | El lector prueba UTF-8 y Latin-1; en Excel exporte como "CSV UTF-8" |
| `Faltan columnas obligatorias` | Encabezados distintos | Compare con las columnas del tipo de carga (pantalla *Nueva carga*) |
| Dashboard sin datos | Sin cargas procesadas | Ejecute una carga o `importar_eva`, luego *Recalcular indicadores* |
| Estáticos sin estilo | `collectstatic` no ejecutado | `docker compose exec web python manage.py collectstatic --noinput` |

## 4.8 Lista de verificación de producción

- [ ] `DEBUG=False` y `SECRET_KEY` nueva
- [ ] `DJANGO_ENV=prod` (activa cabeceras de seguridad y cookies endurecidas)
- [ ] `ALLOWED_HOSTS` con el dominio real; HTTPS mediante proxy inverso
- [ ] Contraseñas de los usuarios iniciales cambiadas
- [ ] Respaldo automático de MariaDB y del volumen `media`
- [ ] `gunicorn` como comando de `web` (ya es el `CMD` por defecto de la imagen)
