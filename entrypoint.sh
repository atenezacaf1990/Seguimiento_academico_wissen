#!/bin/sh
set -e

echo "==> Esperando MariaDB en $DB_HOST:$DB_PORT ..."
while ! nc -z "$DB_HOST" "$DB_PORT"; do sleep 1; done
echo "==> MariaDB disponible."

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py seed_bsc
python manage.py crear_usuarios_demo

exec "$@"
