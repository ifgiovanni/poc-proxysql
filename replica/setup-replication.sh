#!/bin/bash
# Se ejecuta solo en el primer arranque (docker-entrypoint-initdb.d).
# Espera al master y configura la réplica con GTID.
set -euo pipefail

MASTER_HOST="${MASTER_HOST:-mysql-master}"
MASTER_ROOT_PASSWORD="${MASTER_ROOT_PASSWORD:-rootpass}"

echo "[replica] Esperando a que el master acepte conexiones..."
until mysqladmin ping -h"$MASTER_HOST" -uroot -p"$MASTER_ROOT_PASSWORD" --silent; do
  sleep 2
done

echo "[replica] Esperando a que exista repl_user en el master..."
until mysql -h"$MASTER_HOST" -uroot -p"$MASTER_ROOT_PASSWORD" -Nse \
  "SELECT COUNT(*) FROM mysql.user WHERE User='repl_user'" | grep -q '^1$'; do
  sleep 2
done

echo "[replica] Configurando CHANGE REPLICATION SOURCE TO..."
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<EOF
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='${MASTER_HOST}',
  SOURCE_USER='repl_user',
  SOURCE_PASSWORD='repl_pass',
  SOURCE_AUTO_POSITION=1,
  GET_SOURCE_PUBLIC_KEY=1;

START REPLICA;
EOF

echo "[replica] Réplica iniciada (GTID / SOURCE_AUTO_POSITION)."
