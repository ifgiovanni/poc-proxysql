#!/usr/bin/env python3
"""UI web sencilla para escribir y leer vía ProxySQL."""

import os

from flask import Flask, jsonify, redirect, render_template, request, url_for

from db import read_messages, write_message

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", "poc-demo-not-secret")


@app.get("/")
def index():
    error = None
    data = {"hostname": "—", "server_id": "—", "messages": []}
    try:
        data = read_messages()
    except Exception as exc:  # noqa: BLE001 — PoC: mostrar el error en la UI
        error = str(exc)

    return render_template(
        "index.html",
        messages=data["messages"],
        read_hostname=data["hostname"],
        read_server_id=data["server_id"],
        last_write=None,
        error=error,
    )


@app.post("/write")
def write():
    body = (request.form.get("body") or "").strip()
    if not body:
        return redirect(url_for("index"))

    error = None
    last_write = None
    data = {"hostname": "—", "server_id": "—", "messages": []}
    try:
        last_write = write_message(body)
        data = read_messages()
    except Exception as exc:  # noqa: BLE001
        error = str(exc)
        try:
            data = read_messages()
        except Exception:
            pass

    return render_template(
        "index.html",
        messages=data["messages"],
        read_hostname=data["hostname"],
        read_server_id=data["server_id"],
        last_write=last_write,
        error=error,
    )


@app.get("/api/messages")
def api_messages():
    try:
        return jsonify(read_messages())
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 503


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8080")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
