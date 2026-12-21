"""ADR-037 测试：配置保存后自动热重启（含 .env 覆盖加载与旧运行时收尾）。"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from seu_alert import admin as admin_mod
from seu_alert import config as cfg_mod
from seu_alert.admin import AdminContext
from seu_alert.config import ConfigError
from seu_alert.main import (build_runtime, shutdown_runtime, start_background,
                            validate_bootstrap)

GROUPS = "groups: {}\n"
SUBS = "subscriptions: {}\n"
SOURCES = "sources:\n  - id: jwc\n    kind: jwc\n    name: 教务处\n    root: config/jwc.yml\n    interval: 900\n"
TREE = """
categories:
  homework: {label: 作业, criteria: "课程作业"}
  notice:   {label: 通知, criteria: "正式通知"}
  chat:     {label: 闲聊, criteria: "闲聊"}
thresholds: {is_info_below: 0.6, low_conf_margin: 0.15}
root:
  questions: [is_info, cat, cat2, urg, has_ddl, action]
  drop_if: {is_info_below: 0.6, cat_in: [chat]}
  state_max_chars: 1500
extract: { fields: {} }
"""


def _mkcfg(tmp_path: Path, *, classifier: str = "stub") -> Path:
    c = tmp_path / "config"
    c.mkdir(parents=True, exist_ok=True)
    (c / "groups.yml").write_text(GROUPS, encoding="utf-8")
    (c / "subscriptions.yml").write_text(SUBS, encoding="utf-8")
    (c / "web-sources.yml").write_text(SOURCES, encoding="utf-8")
    (c / "tree.yml").write_text(TREE, encoding="utf-8")
    (tmp_path / ".env").write_text(
        f"DELIVER_MODE=file\nCLASSIFIER={classifier}\n"
        "DATA_DIR=./data\nLOG_DIR=./data/logs\nCONFIG_DIR=./config\n"
        "OUTBOX_DIR=./data/outbox\n", encoding="utf-8")
    return c


def _isolate(tmp_path: Path, monkeypatch) -> None:
    """把运行时根目录整体指向 tmp：相对路径（CONFIG_DIR/DATA_DIR）也跟着走。

    `_path_from_env` 在非冻结模式下按 PROJECT_ROOT 解析相对路径，只 patch
    runtime_root 会让测试读写到真实仓库的 config/ 与 data/——必须两个都换。
    """
    monkeypatch.setattr(cfg_mod, "runtime_root", lambda: tmp_path)
    monkeypatch.setattr(cfg_mod, "PROJECT_ROOT", tmp_path)


class TestEnvOverride:
    def test_override_reads_new_dotenv_values(self, tmp_path, monkeypatch):
        """python-dotenv 默认不覆盖已存在的环境变量：热重启必须 override=True。"""
        _isolate(tmp_path, monkeypatch)
        monkeypatch.delenv("CHAT_MODEL", raising=False)
        (tmp_path / ".env").write_text("CHAT_MODEL=first\n", encoding="utf-8")
        assert cfg_mod.Settings.from_env().chat_model == "first"
        (tmp_path / ".env").write_text("CHAT_MODEL=second\n", encoding="utf-8")
        assert cfg_mod.Settings.from_env().chat_model == "first"        # 默认不覆盖
        assert cfg_mod.Settings.from_env(override=True).chat_model == "second"


class TestValidateBootstrap:
    def test_good_config_passes(self, tmp_path, monkeypatch):
        _mkcfg(tmp_path)
        _isolate(tmp_path, monkeypatch)
        validate_bootstrap(cfg_mod.Settings.from_env(override=True))

    def test_bad_groups_rejected(self, tmp_path, monkeypatch):
        cfg = _mkcfg(tmp_path)
        (cfg / "groups.yml").write_text(
            "groups:\n  web-jwc:\n    name: 教务处\n    kind: course\n    scope: school\n",
            encoding="utf-8")
        monkeypatch.setattr(cfg_mod, "runtime_root", lambda: tmp_path)
        monkeypatch.setattr(cfg_mod, "PROJECT_ROOT", tmp_path)
        s = cfg_mod.Settings.from_env(override=True)
        assert s.config_dir == cfg                # 确认读的是隔离目录
        with pytest.raises(ConfigError):
            validate_bootstrap(s)

    def test_bad_deliver_mode_rejected(self, tmp_path, monkeypatch):
        _mkcfg(tmp_path)
        (tmp_path / ".env").write_text(
            "DELIVER_MODE=telepathy\nCLASSIFIER=stub\nCONFIG_DIR=./config\n"
            "DATA_DIR=./data\nLOG_DIR=./data/logs\nOUTBOX_DIR=./data/outbox\n",
            encoding="utf-8")
        monkeypatch.setattr(cfg_mod, "runtime_root", lambda: tmp_path)
        monkeypatch.setattr(cfg_mod, "PROJECT_ROOT", tmp_path)
        with pytest.raises(ConfigError):
            cfg_mod.Settings.from_env(override=True)


class TestShutdownRuntime:
    def test_cancels_tasks_and_closes_everything(self):
        closed = {"task": 0, "conn": 0, "client": 0}

        class FakeClient:
            async def aclose(self):
                closed["client"] += 1

        class FakeConn:
            async def close(self):
                closed["conn"] += 1

        async def scenario():
            async def forever():
                try:
                    await asyncio.sleep(60)
                except asyncio.CancelledError:
                    closed["task"] += 1
                    raise
            tasks = [asyncio.create_task(forever()) for _ in range(2)]
            await asyncio.sleep(0)      # 让任务真正挂起，取消时才会走 finally
            tev = SimpleNamespace(sink=object())
            rt = SimpleNamespace(tasks=tasks, conn=FakeConn(), telemetry=tev, telemetry_sink=tev.sink,
                                 review=SimpleNamespace(jev=FakeClient(),
                                                        chat={"big": FakeClient()}))
            await shutdown_runtime(rt)
            return tev, tasks

        tev, tasks = asyncio.run(scenario())
        assert closed == {"task": 2, "conn": 1, "client": 2}
        assert tev.sink is None and all(t.cancelled() for t in tasks)

    def test_shutdown_preserves_newer_shared_sink(self):
        """旧运行时收尾不能清掉新运行时刚绑定的 sink。"""
        class FakeConn:
            async def close(self):
                pass

        async def scenario():
            old_sink = object()
            new_sink = object()
            tev = SimpleNamespace(sink=new_sink)
            rt = SimpleNamespace(tasks=[], conn=FakeConn(), telemetry=tev,
                                  telemetry_sink=old_sink, review=None)
            await shutdown_runtime(rt)
            return tev

        tev = asyncio.run(scenario())
        assert tev.sink is not None


class TestRestart:
    def _run(self, tmp_path, monkeypatch):
        cfg = _mkcfg(tmp_path)
        _isolate(tmp_path, monkeypatch)

        async def scenario():
            s = cfg_mod.Settings.from_env(override=True)
            rt = await build_runtime(s, with_server=False)
            await start_background(rt)
            ctx = AdminContext(rt, rt.pollers, asyncio.get_running_loop())
            ctx._restart_lock = __import__("threading").Lock()
            (tmp_path / ".env").write_text(
                "DELIVER_MODE=file\nCLASSIFIER=tree\n"
                "DATA_DIR=./data\nLOG_DIR=./data/logs\nCONFIG_DIR=./config\n"
                "OUTBOX_DIR=./data/outbox\n", encoding="utf-8")
            out = await ctx._restart_async()
            old_conn_alive = True
            try:
                await rt.conn.execute("SELECT 1")
            except Exception:
                old_conn_alive = False
            tev = ctx.runtime.telemetry
            rec = tev.begin("big", "review", "fake-model", ref="restart-sink-check")
            await tev.finish(rec, ok=True, latency_ms=1)
            row = await (await ctx.runtime.conn.execute(
                "SELECT COUNT(*) FROM model_calls WHERE ref=?",
                ("restart-sink-check",))).fetchone()
            tasks_started = bool(ctx.runtime.tasks)
            for task in ctx.runtime.tasks:
                task.cancel()
            await asyncio.gather(*ctx.runtime.tasks, return_exceptions=True)
            await ctx.runtime.conn.close()
            return ctx, rt, out, old_conn_alive, row[0], tasks_started

        return asyncio.run(scenario()), cfg

    def test_restart_swaps_runtime_and_closes_old(self, tmp_path, monkeypatch):
        (ctx, old, out, old_conn_alive, sink_rows, tasks_started), _cfg = self._run(
            tmp_path, monkeypatch)
        assert out["restarted"] is True and out["classifier"] == "tree"
        assert ctx.runtime is not old
        assert ctx.runtime.settings.classifier == "tree"
        assert old_conn_alive is False             # 旧连接已关，避免两套运行时并存
        assert ctx.runtime.telemetry.sink is not None  # 热重启后调用仍须落库
        assert sink_rows == 1                     # 新调用确实写入新数据库
        assert tasks_started                      # 新运行时的轮询/调度已启动

    def test_restart_failure_restores_old_telemetry_sink(self, tmp_path, monkeypatch):
        from seu_alert import main as main_mod

        _mkcfg(tmp_path)
        _isolate(tmp_path, monkeypatch)

        async def scenario():
            s = cfg_mod.Settings.from_env(override=True)
            rt = await build_runtime(s, with_server=False)
            old_sink = rt.telemetry.sink
            ctx = AdminContext(rt, rt.pollers, asyncio.get_running_loop())

            async def fail_start(_runtime):
                raise RuntimeError("后台任务启动失败")

            monkeypatch.setattr(main_mod, "start_background", fail_start)
            try:
                with pytest.raises(RuntimeError, match="后台任务启动失败"):
                    await ctx._restart_async()
                assert ctx.runtime is rt
                assert rt.telemetry.sink is old_sink
            finally:
                await rt.conn.close()

        asyncio.run(scenario())

    def test_restart_keeps_old_runtime_when_new_config_invalid(self, tmp_path, monkeypatch):
        cfg = _mkcfg(tmp_path)
        _isolate(tmp_path, monkeypatch)

        async def scenario():
            s = cfg_mod.Settings.from_env(override=True)
            rt = await build_runtime(s, with_server=False)
            await start_background(rt)
            ctx = AdminContext(rt, rt.pollers, asyncio.get_running_loop())
            (cfg / "groups.yml").write_text(
                "groups:\n  x:\n    name: 群\n    kind: course\n    scope: school\n",
                encoding="utf-8")
            with pytest.raises(ConfigError):
                await ctx._restart_async()
            assert ctx.runtime is rt               # 旧运行时仍在服务
            for t in rt.tasks:
                t.cancel()
            await rt.conn.close()

        asyncio.run(scenario())


class TestSaveSettingsRestarts:
    def _ctx(self, tmp_path, monkeypatch, restart):
        cfg = _mkcfg(tmp_path)
        _isolate(tmp_path, monkeypatch)
        monkeypatch.setattr(admin_mod, "runtime_root", lambda: tmp_path)
        settings = SimpleNamespace(config_dir=cfg, data_dir=tmp_path / "data")
        ctx = AdminContext(SimpleNamespace(settings=settings), {}, None)
        ctx.restart = restart
        return ctx

    def _payload(self):
        return {"env": {"DELIVER_MODE": ["file"], "CLASSIFIER": "stub",
                        "CONFIG_DIR": "config", "DATA_DIR": "data",
                        "LOG_DIR": "data/logs", "OUTBOX_DIR": "data/outbox"}}

    def test_save_reports_restarted(self, tmp_path, monkeypatch):
        ctx = self._ctx(tmp_path, monkeypatch,
                        lambda: {"restarted": True, "classifier": "stub",
                                 "deliver_mode": "file", "sources": []})
        out = ctx.save_settings(self._payload())
        assert out["restarted"] is True and out["restart_required"] is False
        assert (tmp_path / ".env").read_text(encoding="utf-8").count("CLASSIFIER=stub") == 1

    def test_save_reports_restart_failure_without_losing_config(self, tmp_path,
                                                                monkeypatch):
        def boom():
            raise RuntimeError("端口被占用")
        ctx = self._ctx(tmp_path, monkeypatch, boom)
        out = ctx.save_settings(self._payload())
        assert out["ok"] is True and out["restarted"] is False
        assert "端口" in out["restart_error"]      # 自然语言提示给界面
        assert "DELIVER_MODE=file" in (tmp_path / ".env").read_text(encoding="utf-8")


class TestRestartRoute:
    def test_api_restart(self):
        from seu_alert.admin import create_app

        class Stub:
            def restart(self):
                return {"restarted": True, "classifier": "stub",
                        "deliver_mode": "file", "sources": ["jwc"]}

        app = create_app(Stub())
        app.config["TESTING"] = True
        with app.test_client() as c:
            r = c.post("/api/restart", json={})
            body = r.get_json()
            assert body["ok"] is True and body["restarted"] is True
            assert body["sources"] == ["jwc"]

    def test_api_restart_cross_origin_rejected(self):
        from seu_alert.admin import create_app

        class Stub:
            def restart(self):
                return {"restarted": True}

        app = create_app(Stub())
        app.config["TESTING"] = True
        with app.test_client() as c:
            r = c.post("/api/restart", json={},
                       headers={"Origin": "http://evil.example"})
            assert r.status_code == 400
            assert "跨站" in r.get_json()["error"]