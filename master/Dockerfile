FROM mysql:8.0

COPY init.sql /docker-entrypoint-initdb.d/
COPY conf.d/mysqld.cnf /etc/mysql/conf.d/mysqld.cnf
