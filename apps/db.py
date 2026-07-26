"""Conexión compartida a MySQL vía ProxySQL."""

import os

import mysql.connector

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "6033"))
MYSQL_USER = os.getenv("MYSQL_USER", "app_user")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "app_pass")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "demo")


def connect():
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
    )


def write_message(body: str) -> dict:
    """INSERT vía ProxySQL. Debería terminar en el master (server_id=1)."""
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("START TRANSACTION")
        cur.execute("INSERT INTO messages (body) VALUES (%s)", (body,))
        cur.execute("SELECT @@hostname, @@server_id, LAST_INSERT_ID()")
        hostname, server_id, row_id = cur.fetchone()
        conn.commit()
        return {
            "id": row_id,
            "body": body,
            "hostname": hostname,
            "server_id": server_id,
        }
    finally:
        conn.close()


def read_messages(limit: int = 20) -> dict:
    """SELECT vía ProxySQL. Debería terminar en la réplica (server_id=2)."""
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT @@hostname, @@server_id")
        hostname, server_id = cur.fetchone()
        cur.execute(
            "SELECT id, body, created_at FROM messages ORDER BY id DESC LIMIT %s",
            (limit,),
        )
        rows = [
            {
                "id": row_id,
                "body": body,
                "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for row_id, body, created_at in cur.fetchall()
        ]
        return {
            "hostname": hostname,
            "server_id": server_id,
            "messages": rows,
        }
    finally:
        conn.close()
