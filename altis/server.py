"""API HTTP local usada pela interface. Só atende 127.0.0.1 e exige um token por execução."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request

import engine


def create_app(converter: engine.Converter, port: int, token: str | None = None) -> Flask:
    app = Flask(__name__)
    token = token or secrets.token_urlsafe(24)
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.before_request
    def guard():
        # Impede que páginas de outros sites usem a API (CSRF e DNS rebinding).
        if request.host not in hosts:
            abort(403)
        if request.path.startswith("/api/") and not secrets.compare_digest(
            request.headers.get("X-Token", "").encode(), token.encode()
        ):
            abort(403)

    @app.get("/")
    def index():
        default_dest = Path.home() / "Videos" / "AltisConverter"
        return render_template(
            "index.html",
            token=token,
            presets=list(engine.PRESETS.values()),
            default_dest=str(default_dest),
            default_workers=max(1, min(4, (os.cpu_count() or 2) // 2)),
        )

    @app.get("/health")
    def health():
        bundle = getattr(engine.sys, "_MEIPASS", "")
        ffmpeg, ffprobe = engine.tool("ffmpeg"), engine.tool("ffprobe")
        return jsonify(
            ok=bool(ffmpeg and ffprobe),
            bundled_tools=bool(bundle and ffmpeg and ffprobe
                               and ffmpeg.startswith(bundle) and ffprobe.startswith(bundle)),
        )

    @app.get("/api/state")
    def state():
        return jsonify(converter.snapshot())

    def body() -> dict:
        return request.get_json(silent=True) or {}

    @app.post("/api/add")
    def add():
        return jsonify(added=converter.add(body().get("paths", [])))

    @app.post("/api/start")
    def start():
        data = body()
        try:
            converter.start(
                data.get("preset", ""), data.get("dest", ""),
                safe=bool(data.get("safe_names")),
                skip_existing=bool(data.get("skip_existing", True)),
                workers=int(data.get("workers", 2)),
            )
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        return jsonify(ok=True)

    @app.post("/api/cancel")
    def cancel():
        converter.cancel()
        return jsonify(ok=True)

    @app.post("/api/remove")
    def remove():
        converter.remove(int(body().get("id", 0)))
        return jsonify(ok=True)

    @app.post("/api/clear")
    def clear():
        converter.clear()
        return jsonify(ok=True)

    return app
