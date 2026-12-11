"""Ponto de entrada: sobe o servidor local e abre a janela própria do Altis Converter."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
from server import create_app  # noqa: E402

TITLE = "Altis Converter"


def _port() -> int:
    """Porta fixa quando livre (preserva as preferências salvas na janela)."""
    wanted = int(os.environ.get("ALTIS_CONVERTER_PORT", "5057"))
    for candidate in (wanted, 0):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", candidate))
                return sock.getsockname()[1]
            except OSError:
                continue
    return wanted


class Api:
    """Diálogos nativos expostos ao JavaScript (window.pywebview.api)."""

    def __init__(self, converter: engine.Converter) -> None:
        self._converter = converter

    @staticmethod
    def _dialog(kind: str, **kwargs):
        import webview

        return webview.windows[0].create_file_dialog(getattr(webview.FileDialog, kind), **kwargs)

    def pick_files(self) -> int:
        patterns = ";".join(f"*{e}" for e in sorted(engine.INPUT_EXTENSIONS))
        patterns += ";" + patterns.upper()
        chosen = self._dialog("OPEN", allow_multiple=True,
                              file_types=(f"Vídeos ({patterns})", "Todos os arquivos (*.*)"))
        return self._converter.add(chosen or [])

    def pick_folder(self) -> int:
        chosen = self._dialog("FOLDER")
        return self._converter.add(chosen or [])

    def pick_dest(self) -> str:
        chosen = self._dialog("FOLDER")
        return str(chosen[0]) if chosen else ""

    def open_folder(self, path: str) -> bool:
        if not os.path.isdir(path):
            return False
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", path], env=engine.system_env())
        return True


def _bind_drop(window, converter: engine.Converter) -> None:
    """Arrastar e soltar: só o lado Python enxerga o caminho completo dos arquivos."""
    from webview.dom import DOMEventHandler

    def on_drop(event) -> None:
        files = event.get("dataTransfer", {}).get("files", [])
        converter.add([f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")])

    def bind() -> None:
        events = window.dom.document.events
        events.dragover += DOMEventHandler(lambda _: None, True, True, debounce=500)
        events.drop += DOMEventHandler(on_drop, True, True)

    window.events.loaded += bind


def _wait_until_ready(url: str, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url + "health", timeout=2) as response:
                return response.status == 200
        except OSError:
            time.sleep(0.15)
    return False


def main() -> None:
    from waitress import serve

    converter = engine.Converter()
    port = _port()
    url = f"http://127.0.0.1:{port}/"
    Thread(target=serve, args=(create_app(converter, port),),
           kwargs={"host": "127.0.0.1", "port": port}, daemon=True).start()
    if not _wait_until_ready(url):
        sys.exit("O servidor local do Altis Converter não respondeu.")
    try:
        try:
            import webview

            window = webview.create_window(TITLE, url, width=1120, height=780,
                                           min_size=(820, 600), background_color="#0b0e14",
                                           js_api=Api(converter))
            _bind_drop(window, converter)
            webview.start(gui="edgechromium" if sys.platform == "win32" else None,
                          private_mode=False)
        except Exception as exc:  # noqa: BLE001 - sem janela nativa, usa o navegador
            print(f"Janela própria indisponível ({exc}). Abrindo {url} no navegador.")
            webbrowser.open(url)
            while True:
                time.sleep(3600)
    finally:
        converter.cancel()  # não deixa ffmpeg órfão ao fechar


if __name__ == "__main__":
    main()
