"""Bind before opening the browser so a busy port cannot redirect the user."""

import socket
import webbrowser

import uvicorn

from factory.api import ROOT, app


def main():
    if not (ROOT / "web/dist/index.html").exists():
        raise RuntimeError("Build the UI first with npm --prefix web run build")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 8107))
        sock.listen()
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8107))
        webbrowser.open("http://127.0.0.1:8107")
        server.run(sockets=[sock])


if __name__ == "__main__":
    main()
