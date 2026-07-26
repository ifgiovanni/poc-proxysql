FROM mysql:8.0

COPY conf.d/mysqld.cnf /etc/mysql/conf.d/mysqld.cnf
COPY setup-replication.sh /docker-entrypoint-initdb.d/99-setup-replication.sh
RUN chmod +x /docker-entrypoint-initdb.d/99-setup-replication.sh
