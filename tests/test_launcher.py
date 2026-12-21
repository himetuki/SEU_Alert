"""本机启动器：身份探测、已有实例交互与端口回退。"""

import http.server
import json
import threading
from types import SimpleNamespace

import pytest

from seu_alert.admin import create_app
from seu_alert import launcher


@pytest.fixture
def http_backend():
    servers = []

    def start(payload, status=200):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append(server)
        return server.server_port

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_probe_requires_explicit_service_identity(http_backend):
    port = http_backend({"ok": True, "service": "other", "port": 8000})
    assert launcher.probe_backend(port) is None
    assert launcher.request_shutdown(port) is False


def test_probe_accepts_seu_alert(http_backend):
    port = http_backend({"ok": True, "service": "SEU_Alert", "version": "1"})
    assert launcher.probe_backend(port)["service"] == "SEU_Alert"


def test_choose_port_reuses_existing_backend(monkeypatch, http_backend):
    port = http_backend({"ok": True, "service": "SEU_Alert"})
    monkeypatch.setenv("ADMIN_PORT", str(port))
    chosen, identity = launcher._choose_port()
    assert chosen == port and identity is not None


def test_choose_port_falls_back_for_foreign_service(monkeypatch, http_backend):
    occupied = http_backend({"ok": True, "service": "other"})
    monkeypatch.setenv("ADMIN_PORT", str(occupied))
    monkeypatch.setattr(launcher, "find_available_port", lambda port: port + 1)
    chosen, identity = launcher._choose_port()
    assert chosen == occupied + 1
    assert identity is None


def test_confirm_existing_can_open_without_restart(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "1")
    opened = []
    monkeypatch.setattr(launcher, "_open_browser", opened.append)
    assert launcher._confirm_existing(8000, extra_service=True) == 0
    assert opened == [8000]
    assert "SEU_Alert 服务已在 8000 端口启动" in capsys.readouterr().out


def test_confirm_existing_can_shutdown_then_restart(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "2")
    monkeypatch.setattr(launcher, "request_shutdown", lambda port: True)
    monkeypatch.setattr(launcher, "_wait_closed", lambda port: True)
    assert launcher._confirm_existing(8000, extra_service=False) is None


def test_confirm_existing_exit(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "3")
    assert launcher._confirm_existing(8000, extra_service=False) == 0


def test_find_available_port_skips_occupied_socket():
    import socket
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        port = occupied.getsockname()[1]
        assert launcher.find_available_port(port) > port


def test_port_validation():
    for value in (0, -1, 65536, True):
        with pytest.raises(ValueError):
            launcher.port_is_free(value)


def test_local_request_attaches_admin_token(monkeypatch):
    captured = {}

    class Response:
        status = 200

        def read(self, _limit):
            return b'{"ok": true}'

    class Connection:
        def __init__(self, *_args, **_kwargs):
            pass

        def request(self, _method, _path, *, body, headers):
            captured.update(headers)

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(launcher.http.client, "HTTPConnection", Connection)
    monkeypatch.setenv("ADMIN_TOKEN", "secret-token")
    assert launcher._local_request(8000, "POST", "/api/shutdown", origin=True) == {"ok": True}
    assert captured["Authorization"] == "Bearer secret-token"
    assert captured["Origin"] == "http://127.0.0.1:8000"


def test_admin_identity_route(monkeypatch):
    calls = []
    monkeypatch.setattr("seu_alert.admin.threading.Timer",
                        lambda *args: SimpleNamespace(start=lambda: calls.append(args[0])))
    app = create_app(SimpleNamespace(port=8123))
    with app.test_client() as client:
        assert client.get("/api/identity").get_json() == {
            "ok": True, "service": "SEU_Alert", "version": "1", "port": 8123}
        assert client.post("/api/shutdown").status_code == 403
        response = client.post("/api/shutdown", headers={"Origin": "http://localhost"})
        assert response.status_code == 200


def test_run_portable_opens_existing_service(monkeypatch):
    monkeypatch.setattr(launcher, "_choose_port", lambda: (8001, {"service": "SEU_Alert"}))
    monkeypatch.setattr("builtins.input", lambda _: "1")
    opened = []
    monkeypatch.setattr(launcher, "_open_browser", opened.append)
    assert launcher.run_portable() == 0
    assert opened == [8001]
