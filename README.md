# PoC: MySQL réplica + ProxySQL (read/write split)

Una demo chica para ver, en local, cómo queda un MySQL con master/réplica y ProxySQL delante repartiendo escrituras y lecturas.

La idea no es producción: es para entender el flujo con las manos en el teclado.

## Qué levanta esto

```text
                 ┌─────────────┐
                 │  web :8080  │  INSERT / SELECT
                 └──────┬──────┘
                        │ :6033
                 ┌──────▼──────┐
                 │  ProxySQL   │
                 └───┬─────┬───┘
           writes    │     │    reads
         (hg 10)     │     │   (hg 20)
              ┌──────▼─┐ ┌─▼──────────┐
              │ master │ │  replica   │
              │ :3306  │ │   :3307    │
              └────────┘ └────────────┘
                    replication (GTID)
```

| Servicio        | Puerto host | Para qué sirve                          |
|-----------------|-------------|-----------------------------------------|
| mysql-master    | 3306        | Escrituras / fuente de la réplica       |
| mysql-replica   | 3307        | Lecturas (read_only)                    |
| proxysql        | 6033        | Endpoint que usan las apps              |
| proxysql admin  | 6032        | Mirar reglas, backends, stats           |
| web             | 8080        | UI para escribir y leer                 |

## Credenciales (solo demo)

| Usuario     | Password   | Rol                                      |
|-------------|------------|------------------------------------------|
| root        | rootpass   | Admin MySQL                              |
| repl_user   | repl_pass  | Replicación master → réplica             |
| monitor     | monitor    | Healthchecks de ProxySQL                 |
| app_user    | app_pass   | App (DB `demo`)                          |
| admin       | admin      | Admin de ProxySQL (`:6032`)              |

## Arrancar

Necesitas Docker y Docker Compose.

```bash
docker compose up --build
```

La primera vez tarda un poco: el master inicializa el schema, la réplica se engancha sola con GTID, ProxySQL arranca y después la UI web.

Abrí la UI en [http://localhost:8080](http://localhost:8080):

- escribís un mensaje → debería ir al **master** (`server_id=1`)
- la lista de abajo se refresca sola → debería leer desde la **réplica** (`server_id=2`)

## Cómo está armado (versión corta)

### MySQL master / réplica

- Basado en la idea de `poc-mysql-replica`, pero con **GTID** y la réplica **auto-configurada**.
- Master (`server-id=1`): binlog + GTID.
- Réplica (`server-id=2`): `read_only=ON`, relay log, GTID.
- En el primer boot, `replica/setup-replication.sh` espera al master y corre `CHANGE REPLICATION SOURCE TO ... SOURCE_AUTO_POSITION=1` + `START REPLICA`.
- El master crea la DB `demo`, la tabla `messages` y los usuarios (`repl_user`, `monitor`, `app_user`). Eso viaja a la réplica por replicación.

### ProxySQL

Config en `proxysql/proxysql.cnf`:

- Hostgroup **10** → master (writes)
- Hostgroup **20** → réplica (reads)
- `SELECT` va a 20; `SELECT ... FOR UPDATE` y el resto (INSERT/UPDATE/DELETE) van a 10
- `transaction_persistent=1` para que, dentro de una transacción, no salte de nodo a mitad de camino

### App

- `apps/web.py` — UI Flask en `:8080` para insertar y listar mensajes.
- `apps/db.py` — conexión y queries (INSERT en transacción para quedarse en el master; SELECT a la réplica).

En local, sin Compose para la app:

```bash
cd apps
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

MYSQL_HOST=127.0.0.1 MYSQL_PORT=6033 python web.py
```

## Comandos útiles para husmear

Estado de la réplica:

```bash
docker exec -it mysql-replica mysql -uroot -prootpass -e "SHOW REPLICA STATUS\G"
```

Fijate en `Replica_IO_Running`, `Replica_SQL_Running` y `Seconds_Behind_Source`.

Backends que ve ProxySQL:

```bash
docker exec -it proxysql mysql -h127.0.0.1 -P6032 -uadmin -padmin \
  -e "SELECT hostgroup_id, hostname, status, comment FROM runtime_mysql_servers;"
```

Reglas de enrutamiento:

```bash
docker exec -it proxysql mysql -h127.0.0.1 -P6032 -uadmin -padmin \
  -e "SELECT rule_id, match_digest, destination_hostgroup, apply FROM runtime_mysql_query_rules;"
```

Datos directo en master vs réplica (sin ProxySQL):

```bash
docker exec -it mysql-master mysql -uroot -prootpass demo \
  -e "SELECT COUNT(*) AS en_master FROM messages;"

docker exec -it mysql-replica mysql -uroot -prootpass demo \
  -e "SELECT COUNT(*) AS en_replica FROM messages;"
```

## Parar / empezar de cero

```bash
docker compose down
```

Si querés borrar volúmenes (datos + estado de ProxySQL) y reinicializar todo:

```bash
docker compose down -v
docker compose up --build
```

Importante: el script de réplica solo corre cuando el datadir está vacío. Si algo quedó a medias, `down -v` es tu amigo.

## Estructura

```text
.
├── docker-compose.yml
├── master/                 # MySQL source
│   ├── Dockerfile
│   ├── init.sql
│   └── conf.d/mysqld.cnf
├── replica/                # MySQL réplica + setup automático
│   ├── Dockerfile
│   ├── setup-replication.sh
│   └── conf.d/mysqld.cnf
├── proxysql/
│   └── proxysql.cnf
└── apps/
    ├── web.py              # UI Flask
    ├── db.py
    ├── templates/ / static/
    ├── requirements.txt
    └── Dockerfile
```


## Limitaciones a propósito

- Una sola réplica.
- Credenciales en claro (es una PoC local).
- Sin SSL, sin failover automático “de verdad”, sin tuning.
- El split de ProxySQL es por regex simple sobre el SQL; casos raros (procedures, queries raras) no están contemplados.

Si con esto se entiende el camino *app → ProxySQL → master/réplica*, ya cumplió.
