"""后台「AI 语义审核」视图（ADR-035）：页面片段挂载 + 审核接口。

页面片段（CSS / HTML / JS）在 review_page.py，由 admin.py 拼进自包含单页；
本模块只放**接口与取数逻辑**，以及把一次请求安全地放到合适的执行上下文里：

- 只读 / 单条改写：独立线程 + 独立 SQLite 连接（不与监控 loop 抢，沿用 items() 的教训）；
- 试算 / 历史重审：提交到监控 loop（那里有模型客户端与 Runtime 连接），
  重审任务本身是后台协程，接口立即返回 job_id，页面靠轮询看进度。
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

from flask import request

from .pipeline import review as review_cfg
from .store import queries


class ReviewAdmin:
    """挂在 AdminContext 上的审核接口实现（依赖 self.runtime / self.loop）。"""

    # ------------------------------------------------------------ 执行上下文

    def _engine(self):
        eng = getattr(self.runtime, "review", None)
        if eng is None:
            raise ValueError("审核引擎未初始化：请重启后台进程（旧版运行时不带审核页）")
        return eng

    @staticmethod
    def _check_origin() -> None:
        """写接口的同源校验：浏览器带的 Origin 必须与后台地址一致。"""
        if not same_origin():
            raise ValueError("跨站请求已被拒绝（Origin 与后台地址不一致）")

    def _with_conn(self, fn: Callable[[Any], Any], timeout: float = 30.0):
        """在独立线程 + 独立连接上跑一次数据库操作（返回它的结果）。"""
        box: dict[str, Any] = {}

        def worker() -> None:
            async def job():
                from .store import db as store_db
                conn = await store_db.connect(self.runtime.settings)
                try:
                    return await fn(conn)
                finally:
                    await conn.close()
            try:
                box["r"] = asyncio.run(job())
            except Exception as e:          # 交给上层包装成自然语言
                box["e"] = e

        t = threading.Thread(target=worker, daemon=True)
        t.start()
        t.join(timeout=timeout)
        if "e" in box:
            raise box["e"]
        if "r" not in box:
            raise ValueError("读取超时（数据库忙），请稍后重试")
        return box["r"]

    def _on_loop(self, make_coro: Callable[[], Any], timeout: float):
        """把协程提交到监控 loop 执行（模型客户端与 Runtime 连接都在那边）。"""
        fut = asyncio.run_coroutine_threadsafe(make_coro(), self.loop)
        return fut.result(timeout=timeout)

    # ------------------------------------------------------------ 读

    def review_status(self) -> dict:
        eng = self._engine()
        return self._with_conn(lambda conn: eng.status(conn), timeout=25)

    def review_live(self) -> dict:
        """高频轮询接口：纯内存快照，不查库。"""
        return self._engine().live()

    def review_items(self, limit: int = 40, flt: str = "all", q: str = "") -> dict:
        flt = flt if flt in ("all", "low_conf", "locked", "corrected") else "all"
        cap = min(200, max(1, int(limit)))

        async def _q(conn):
            rows, total = await queries.review_item_rows(conn, cap, flt, q)
            catalog = self._engine().tree()
            if catalog is not None:
                for row in rows:
                    row["cat2"] = catalog.catalog.normalize_secondary(row["cat"], row["cat2"]) or row["cat2"]
            return {"ok": True, "total": total, "items": rows}

        return self._with_conn(_q, timeout=25)

    # ------------------------------------------------------------ 写（热配置 / 调控）

    def review_save_settings(self, payload: Optional[dict]) -> dict:
        self._check_origin()
        payload = payload or {}
        eng = self._engine()
        config_dir = self.runtime.settings.config_dir
        patch = payload.get("settings") or {}
        if not isinstance(patch, dict):
            raise ValueError("settings 必须是一个配置块")
        saved, changed = review_cfg.save_review_settings(config_dir, patch)
        thresholds = None
        th_patch = payload.get("thresholds")
        if isinstance(th_patch, dict) and th_patch:
            current = review_cfg.load_thresholds(config_dir)
            thresholds = review_cfg.save_thresholds(
                config_dir,
                float(th_patch.get("is_info_below", current["is_info_below"])),
                float(th_patch.get("low_conf_margin", current["low_conf_margin"])))
        eng.cfg()                      # 立刻重载并推给追踪层（并发 / 超时 / 熔断）
        return {"ok": True, "settings": saved,
                "thresholds": thresholds or review_cfg.load_thresholds(config_dir),
                "changed": changed}

    def review_control(self, payload: Optional[dict]) -> dict:
        self._check_origin()
        payload = payload or {}
        layer = str(payload.get("layer") or "")
        action = str(payload.get("action") or "")
        eng = self._engine()
        if layer not in ("jev", "big", "small"):
            raise ValueError("layer 只能是 jev / big / small")
        if action == "pause":
            eng.tev.set_paused(layer, True)
        elif action == "resume":
            eng.tev.set_paused(layer, False)
            eng.tev.reset_breaker(layer)       # 恢复时顺手复位熔断，省一次点击
        elif action == "reset_breaker":
            eng.tev.reset_breaker(layer)
        else:
            raise ValueError("action 只能是 pause / resume / reset_breaker")
        return {"ok": True, "layers": eng.tev.layer_states()}

    # ------------------------------------------------------------ 试算 / 重审 / 取消

    def review_test(self, payload: Optional[dict]) -> dict:
        self._check_origin()
        payload = payload or {}
        eng = self._engine()
        layer = str(payload.get("layer") or "auto")
        if layer not in ("auto", "jev", "big", "small"):
            raise ValueError("layer 只能是 auto / jev / big / small")
        draft = payload.get("draft") if isinstance(payload.get("draft"), dict) else None
        th = payload.get("thresholds") if isinstance(payload.get("thresholds"), dict) else None
        text = payload.get("text")
        if text is not None and not isinstance(text, str):
            raise ValueError("text 必须是字符串")
        if isinstance(text, str) and len(text) > 2000:
            text = text[:2000]
        return self._on_loop(
            lambda: eng.trial(layer=layer, draft=draft, thresholds=th, text=text),
            timeout=150)

    def review_rerun(self, payload: Optional[dict]) -> dict:
        self._check_origin()
        payload = payload or {}
        eng = self._engine()
        mode = str(payload.get("mode") or "low_conf")
        layer = str(payload.get("layer") or "auto")
        limit = int(payload.get("limit") or 50)
        job = self._on_loop(
            lambda: eng.rerun(self.runtime.conn, mode=mode, limit=limit, layer=layer,
                              dry_run=bool(payload.get("dry_run")),
                              restore=bool(payload.get("restore"))),
            timeout=30)
        return {"ok": True, "job_id": job}

    def review_cancel(self, payload: Optional[dict]) -> dict:
        self._check_origin()
        job_id = str((payload or {}).get("job_id") or "")
        if not job_id:
            raise ValueError("缺少 job_id")
        ok = self._engine().tev.cancel_job(job_id)
        if not ok:
            raise ValueError("任务不存在或已结束")
        return {"ok": True}

    # ------------------------------------------------------------ 纠偏

    def review_correct(self, payload: Optional[dict]) -> dict:
        self._check_origin()
        payload = payload or {}
        eng = self._engine()
        event_id = str(payload.get("event_id") or "").strip()
        if not event_id:
            raise ValueError("缺少 event_id")
        verdict = str(payload.get("verdict") or "")
        cat = payload.get("cat")
        cat2 = payload.get("cat2")
        urg = payload.get("urg")
        note = str(payload.get("note") or "")[:200]
        apply = bool(payload.get("apply"))

        async def _do(conn):
            return await eng.correct(conn, event_id, verdict=verdict,
                                     cat=str(cat) if cat else None,
                                     cat2=str(cat2) if cat2 else None,
                                     urg=int(urg) if urg is not None else None,
                                     note=note, apply=apply)

        return self._with_conn(_do, timeout=25)


# ---------------------------------------------------------------- 路由


def same_origin() -> bool:
    """同源校验：浏览器带的 Origin 必须与当前 Host 一致（后台默认只监听本机）。

    非浏览器客户端（curl / 脚本）不带 Origin，放行——它们本来就能直接调本机端口。
    """
    origin = request.headers.get("Origin")
    if not origin:
        return True
    try:
        return urlsplit(origin).netloc == request.host
    except ValueError:
        return False


def register_routes(app, ctx, guard) -> None:
    """把审核接口挂到 Flask 应用上（复用 create_app 的 guard 包装）。

    写接口先过同源校验：浏览器带的 Origin 必须与后台地址一致（后台默认只监听本机）。
    """
    def write(fn):
        def wrapper(*a, **kw):
            if not same_origin():
                raise ValueError("跨站请求已被拒绝（Origin 与后台地址不一致）")
            return fn(*a, **kw)
        wrapper.__name__ = getattr(fn, "__name__", "write")
        return wrapper

    @app.get("/api/review")
    @guard
    def _review_status():
        return ctx.review_status()

    @app.get("/api/review/live")
    @guard
    def _review_live():
        return ctx.review_live()

    @app.get("/api/review/items")
    @guard
    def _review_items():
        return ctx.review_items(
            limit=int(request.args.get("limit", 40)),
            flt=str(request.args.get("filter", "all")),
            q=str(request.args.get("q", "")).strip()[:60])

    @app.patch("/api/review/settings")
    @guard
    @write
    def _review_settings():
        return ctx.review_save_settings(request.get_json(force=True, silent=True))

    @app.post("/api/review/control")
    @guard
    @write
    def _review_control():
        return ctx.review_control(request.get_json(force=True, silent=True))

    @app.post("/api/review/test")
    @guard
    @write
    def _review_test():
        return ctx.review_test(request.get_json(force=True, silent=True))

    @app.post("/api/review/rerun")
    @guard
    @write
    def _review_rerun():
        return ctx.review_rerun(request.get_json(force=True, silent=True))

    @app.post("/api/review/cancel")
    @guard
    @write
    def _review_cancel():
        return ctx.review_cancel(request.get_json(force=True, silent=True))

    @app.post("/api/review/correct")
    @guard
    @write
    def _review_correct():
        return ctx.review_correct(request.get_json(force=True, silent=True))