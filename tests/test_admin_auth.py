"""后台鉴权回归：进程级令牌、公开身份接口与 fail-closed 监听边界。"""

from __future__ import annotations

import base64
from types import SimpleNamespace

import pytest

from seu_alert import admin as admin_mod
from seu_alert.admin import create_app, validate_admin_binding
from seu_alert.config import ConfigError


class StubCtx:
    port = 8000

    def status(self):
        return {"ok": True, "running": True}


def _app(token: str = ""):
    app = create_app(StubCtx(), admin_token=token)
    app.config["TESTING"] = True
    return app


def _basic(username: str, password: str) -> str:
    raw = f"{username}:{password}".encode()
    return "Basic " + base64.b64encode(raw).decode()


def test_loopback_without_token_keeps_existing_behavior():
    with _app().test_client() as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/identity").status_code == 200
        assert client.get("/api/status").status_code == 200


def test_identity_stays_public_but_page_and_api_require_token():
    with _app("secret-token").test_client() as client:
        assert client.get("/api/identity").status_code == 200
        for path in ("/", "/api/status", "/api/items", "/api/subs",
                     "/api/settings", "/api/config", "/api/review",
                     "/api/review/live", "/api/review/items"):
            response = client.get(path)
            assert response.status_code == 401, path
            assert response.get_json()["ok"] is False
            assert "secret-token" not in response.get_data(as_text=True)
            assert "WWW-Authenticate" in response.headers


def test_bearer_and_basic_auth_are_accepted():
    with _app("secret-token").test_client() as client:
        assert client.get("/api/status", headers={
            "Authorization": "Bearer secret-token"}).status_code == 200
        assert client.get("/api/status", headers={
            "Authorization": _basic("admin", "secret-token")}).status_code == 200


def test_wrong_or_malformed_credentials_are_rejected():
    with _app("secret-token").test_client() as client:
        for header in ("", "Bearer wrong", "Basic not-base64",
                       _basic("admin", "wrong"), _basic("other", "secret-token")):
            response = client.get("/api/status", headers={"Authorization": header})
            assert response.status_code == 401


def test_shutdown_same_origin_without_token_is_rejected():
    with _app("secret-token").test_client() as client:
        response = client.post("/api/shutdown", headers={"Origin": "http://localhost"})
        assert response.status_code == 401


def test_non_loopback_without_token_fails_closed():
    with pytest.raises(ConfigError, match="ADMIN_TOKEN"):
        validate_admin_binding("0.0.0.0", "")
    with pytest.raises(ConfigError, match="ADMIN_TOKEN"):
        validate_admin_binding("192.168.1.10", "")
    validate_admin_binding("127.0.0.1", "")
    validate_admin_binding("::1", "")
    validate_admin_binding("0.0.0.0", "secret-token")


def test_process_only_token_is_not_editable_through_settings(tmp_path):
    from seu_alert import settings_schema

    env = tmp_path / ".env"
    env.write_text("ADMIN_TOKEN=secret-token\nDELIVER_MODE=file\n", encoding="utf-8")
    config = tmp_path / "config"
    config.mkdir()
    (config / "web-sources.yml").write_text("sources: []\n", encoding="utf-8")
    view = settings_schema.read_settings(env, config)
    assert "ADMIN_TOKEN" not in view["env"]
    assert all(row["key"] != "ADMIN_TOKEN" for row in view["env_extras"])
