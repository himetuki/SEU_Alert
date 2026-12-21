"""统一审核追踪（ADR-035）。

JEV 分类树、大模型、小模型（以及视觉模型）的每一次调用都从这里过：

- **调用记录**：层 / 阶段 / 模型 / 耗时 / token / 成败 / traceId / 关联事件 / 判定摘要；
- **进程内环形缓冲**：最近调用、活动任务、执行流水、各层聚合。后台实时面板读这里——
  纯内存、带锁，Flask 线程读取时既不碰事件循环也不碰 SQLite；
- **落库**：Runtime 启动时注册 sink，记录经 Runtime 连接写 model_calls 表（旁路，失败只打印）；
- **自保**：每层一个并发闸（上限可在后台实时调）、暂停开关、连续失败熔断。

设计参考 freebie-radar 的 ai-telemetry.ts（MIT，见 NOTICE），此为 Python 独立实现。
"""

from __future__ import annotations

import asyncio
import math
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import AsyncIterator, Awaitable, Callable, Optional

from ._retry import is_config_error, server_hint

LAYERS = ("jev", "big", "small", "vision")
LAYER_LABEL = {"jev": "JEV", "big": "大模型", "small": "小模型", "vision": "视觉"}

MAX_RECENT = 40          # 调用流条数（高频轮询每次全量下发，别太大）
MAX_HISTORY = 25         # 执行流水保留轮数
MAX_JOB_EVENTS = 8       # 活动任务"刚完成的判定"条数
_LAT_WINDOW = 200        # 耗时统计窗口


class LayerUnavailable(Exception):
    """该层当前不可用（未配置 / 已停用 / 已暂停 / 熔断中）；调用方走降级链。"""

    def __init__(self, layer: str, reason: str) -> None:
        super().__init__(f"{LAYER_LABEL.get(layer, layer)}不可用：{reason}")
        self.layer = layer
        self.reason = reason


class Gate:
    """并发闸：不缓存任何绑定事件循环的原语，可跨事件循环复用，上限可随时调整。"""

    __slots__ = ("limit", "_active", "_waiters")

    def __init__(self, limit: int = 4) -> None:
        self.limit = max(1, int(limit))
        self._active = 0
        self._waiters: deque[asyncio.Future] = deque()

    def _wake(self) -> None:
        while self._waiters:
            fut = self._waiters.popleft()
            if not fut.done():
                fut.set_result(None)       # 名额预留给它，由它在恢复后自增
                return

    async def acquire(self) -> None:
        if self._active < self.limit and not self._waiters:
            self._active += 1
            return
        fut = asyncio.get_running_loop().create_future()
        self._waiters.append(fut)
        try:
            await fut
        except BaseException:
            if fut.done():
                self._wake()               # 已被唤醒却没接住名额：交还给下一位
            else:
                try:
                    self._waiters.remove(fut)
                except ValueError:
                    pass
            raise
        self._active += 1

    def release(self) -> None:
        self._active = max(0, self._active - 1)
        self._wake()

    async def __aenter__(self) -> "Gate":
        await self.acquire()
        return self

    async def __aexit__(self, *exc) -> None:
        self.release()


def _iso(ts: float) -> Optional[str]:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="milliseconds") if ts else None


def _err_text(e: BaseException) -> str:
    """错误文案：中文可读说明 + 服务端原话（后者往往直接说明原因，见 ADR-040）。"""
    if isinstance(e, LayerUnavailable):
        return e.reason
    try:
        from ..adapters.web.errors import friendly_error   # 延迟导入：避免拉起全部采集器
        base = friendly_error(e)
    except Exception:
        base = str(e)[:160]
    hint = server_hint(str(e), 150)
    if hint and hint not in base:
        return f"{base}（服务端：{hint}）"[:260]
    return base


@dataclass
class CallRecord:
    """一次模型调用的全过程记录；调用方在请求完成后填入 token / 判定 / 原始响应。"""
    layer: str
    stage: str
    model: str
    ref: str = ""
    title: str = ""
    endpoint: str = ""
    questions: int = 0
    state_hash: str = ""
    id: int = 0
    started_at: float = field(default_factory=time.time)
    at: float = 0.0
    ok: bool = False
    skipped: bool = False              # 因暂停 / 熔断 / 未配置而根本没发出
    config_error: bool = False         # 401/403/404/422 等配置或权限问题（不计入熔断）
    validation_error: bool = False     # HTTP 成功但业务契约不通过（计失败，不计熔断）
    cached: bool = False               # 命中本地缓存，未产生网络请求
    latency_ms: int = 0
    ttfb_ms: Optional[int] = None
    in_tokens: int = 0
    out_tokens: int = 0
    err: str = ""
    trace_id: str = ""
    verdict: Optional[dict] = None
    resp: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "layer": self.layer, "stage": self.stage,
            "model": self.model, "ok": self.ok, "skipped": self.skipped,
            "cached": self.cached, "latency_ms": self.latency_ms,
            "ttfb_ms": self.ttfb_ms, "in_tokens": self.in_tokens,
            "out_tokens": self.out_tokens, "err": self.err, "ref": self.ref,
            "trace_id": self.trace_id, "at": _iso(self.at),
            "title": self.title, "verdict": dict(self.verdict) if self.verdict else None,
        }


@dataclass
class Job:
    """一个批量任务（历史重审 / 试算）的进度。"""
    id: str
    kind: str                           # rerun | test
    label: str
    layer: str
    mode: str
    total: int
    total_batches: int
    started_at: float
    started_ms: float = field(default_factory=time.monotonic)
    model: str = ""
    done: int = 0
    changed: int = 0
    failed: int = 0
    skipped: int = 0
    done_batches: int = 0
    dry_run: bool = False
    cancelled: bool = False
    recent: list[dict] = field(default_factory=list)
    last_error: str = ""
    ttfb_sum: int = 0
    ttfb_count: int = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id, "kind": self.kind, "label": self.label,
            "layer": self.layer, "mode": self.mode, "model": self.model,
            "total": self.total, "done": self.done, "changed": self.changed,
            "failed": self.failed, "skipped": self.skipped,
            "total_batches": self.total_batches, "done_batches": self.done_batches,
            "started_at": _iso(self.started_at), "dry_run": self.dry_run,
            "last_error": self.last_error, "recent": [dict(e) for e in self.recent],
        }


@dataclass
class _Layer:
    concurrency: int = 4
    timeout_sec: int = 60
    enabled: bool = True
    configured: bool = False
    model: str = ""
    calls: int = 0
    ok: int = 0
    fail: int = 0
    cache_hits: int = 0
    latencies: deque = field(default_factory=lambda: deque(maxlen=_LAT_WINDOW))
    in_tokens: int = 0
    out_tokens: int = 0
    last_error: str = ""
    config_error: str = ""            # 最近一次配置/权限类错误（这类错误不触发熔断）
    last_error_at: float = 0.0
    last_ok_at: float = 0.0
    consecutive_failures: int = 0
    paused: bool = False
    breaker_until: float = 0.0
    breaker_trips: int = 0
    inflight: int = 0
    gate: Gate = field(default_factory=Gate)


class Telemetry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._layers: dict[str, _Layer] = {name: _Layer() for name in LAYERS}
        self._recent: deque[CallRecord] = deque(maxlen=MAX_RECENT)
        self._jobs: dict[str, Job] = {}
        self._history: list[dict] = []
        self._seq = 0
        self._job_seq = 0
        # 由 Runtime 注册：async (CallRecord) -> None，写 model_calls 表
        self.sink: Optional[Callable[[CallRecord], Awaitable[None]]] = None
        self.breaker_failures = 3
        self.breaker_cooldown = 60.0

    # ------------------------------------------------------------ 层配置与自保

    def configure_layer(self, layer: str, *, concurrency: Optional[int] = None,
                        timeout_sec: Optional[int] = None,
                        enabled: Optional[bool] = None,
                        configured: Optional[bool] = None,
                        model: Optional[str] = None) -> None:
        L = self._layers.get(layer)
        if L is None:
            return
        with self._lock:
            if concurrency is not None:
                L.concurrency = max(1, int(concurrency))
                L.gate.limit = L.concurrency
            if timeout_sec is not None:
                L.timeout_sec = max(1, int(timeout_sec))
            if enabled is not None:
                L.enabled = bool(enabled)
            if configured is not None:
                L.configured = bool(configured)
            if model is not None:
                L.model = model

    def configure_breaker(self, failures: int, cooldown_sec: float) -> None:
        with self._lock:
            self.breaker_failures = max(0, int(failures))
            self.breaker_cooldown = max(5.0, float(cooldown_sec))

    def allow(self, layer: str) -> tuple[bool, str]:
        """该层现在能否发起调用；不能时第二个返回值是给管理员看的原因。"""
        L = self._layers.get(layer)
        if L is None:
            return False, "未知层"
        with self._lock:
            if not L.configured:
                return False, "端点或密钥未配置"
            if not L.enabled:
                return False, "已在审核配置中停用"
            if L.paused:
                return False, "已被管理员暂停"
            if L.breaker_until > time.time():
                left = max(1, math.ceil(L.breaker_until - time.time()))
                return False, (f"连续失败 {L.consecutive_failures} 次触发熔断，"
                               f"{left} 秒后自动恢复")
            return True, ""

    def gate(self, layer: str) -> Gate:
        return self._layers[layer].gate

    def set_paused(self, layer: str, paused: bool) -> None:
        L = self._layers.get(layer)
        if L is not None:
            with self._lock:
                L.paused = bool(paused)

    def reset_breaker(self, layer: str) -> None:
        L = self._layers.get(layer)
        if L is not None:
            with self._lock:
                L.breaker_until = 0.0
                L.consecutive_failures = 0

    # ------------------------------------------------------------ 调用记录

    def begin(self, layer: str, stage: str, model: str, *, ref: str = "",
              title: str = "", endpoint: str = "", questions: int = 0,
              state_hash: str = "") -> CallRecord:
        with self._lock:
            self._seq += 1
            rec = CallRecord(layer=layer, stage=stage, model=model, ref=ref,
                             title=title, endpoint=endpoint, questions=questions,
                             state_hash=state_hash, id=self._seq)
            L = self._layers.get(layer)
            if L is not None:
                L.inflight += 1
            return rec

    async def finish(self, rec: CallRecord, *, ok: bool, latency_ms: int = 0,
                     in_tokens: int = 0, out_tokens: int = 0, err: str = "",
                     trace_id: str = "", verdict: Optional[dict] = None,
                     resp: Optional[dict] = None, ttfb_ms: Optional[int] = None,
                     count_failure: bool = True, config_error: bool = False,
                     validation_error: bool = False) -> None:
        """收尾一条调用：更新层聚合（含熔断）、进调用流、交给落库 sink。"""
        rec.ok, rec.latency_ms, rec.err = bool(ok), int(latency_ms), err or ""
        rec.in_tokens, rec.out_tokens = int(in_tokens or 0), int(out_tokens or 0)
        rec.trace_id = trace_id or rec.trace_id
        rec.verdict = verdict or rec.verdict
        rec.resp = resp or rec.resp
        rec.ttfb_ms = ttfb_ms if ttfb_ms is not None else rec.ttfb_ms
        rec.config_error = bool(config_error)
        rec.validation_error = bool(validation_error)
        rec.at = time.time()
        now = rec.at
        with self._lock:
            L = self._layers.get(rec.layer)
            if L is not None:
                L.inflight = max(0, L.inflight - 1)
                L.calls += 1
                L.in_tokens += rec.in_tokens
                L.out_tokens += rec.out_tokens
                if rec.latency_ms > 0:
                    L.latencies.append(rec.latency_ms)
                if ok:
                    L.ok += 1
                    L.consecutive_failures = 0
                    L.config_error = ""
                    L.last_ok_at = now
                elif rec.validation_error:
                    L.fail += 1
                    L.last_error, L.last_error_at = rec.err, now
                    # 契约错误是输出质量问题，不是服务故障：计入失败但不熔断
                    L.consecutive_failures = 0
                elif rec.config_error:
                    L.fail += 1
                    L.config_error = rec.err
                    L.last_error, L.last_error_at = rec.err, now
                    # 4xx 不是模型服务故障，不能因为连续几次契约/权限错误就把层熔断
                    L.consecutive_failures = 0
                elif count_failure:
                    L.fail += 1
                    L.consecutive_failures += 1
                    L.last_error, L.last_error_at = rec.err, now
                    n = self.breaker_failures
                    if (n > 0 and L.consecutive_failures >= n
                            and now >= L.breaker_until):
                        L.breaker_until = now + self.breaker_cooldown
                        L.breaker_trips += 1
                        print(f"[telemetry] {LAYER_LABEL.get(rec.layer)} 连续失败 "
                              f"{L.consecutive_failures} 次，熔断 {int(self.breaker_cooldown)} 秒")
            self._recent.append(rec)
        sink = self.sink
        if sink is not None:
            try:
                await sink(rec)
            except Exception as e:              # 落库是旁路，绝不让它打断审核
                print(f"[telemetry] 调用记录落库失败: {e!r}")

    def skip(self, layer: str, stage: str, model: str, reason: str, *,
             ref: str = "", title: str = "") -> None:
        """未发出即跳过（暂停 / 熔断 / 未配置）：只进调用流，不计入层的成败统计。"""
        with self._lock:
            self._seq += 1
            self._recent.append(CallRecord(
                layer=layer, stage=stage, model=model, ref=ref, title=title,
                id=self._seq, at=time.time(), skipped=True,
                err=f"已跳过：{reason}"))

    def note_cache(self, layer: str, stage: str, model: str, *, ref: str = "",
                   title: str = "", verdict: Optional[dict] = None) -> None:
        """命中本地结果缓存：没有网络请求，单独计数。"""
        with self._lock:
            self._seq += 1
            L = self._layers.get(layer)
            if L is not None:
                L.cache_hits += 1
            self._recent.append(CallRecord(
                layer=layer, stage=stage, model=model, ref=ref, title=title,
                id=self._seq, at=time.time(), ok=True, cached=True,
                verdict=verdict))

    @asynccontextmanager
    async def track(self, layer: str, stage: str, model: str, *, ref: str = "",
                    title: str = "", endpoint: str = "", questions: int = 0,
                    state_hash: str = "", gated: bool = True) -> AsyncIterator[CallRecord]:
        """追踪一次调用的上下文管理器：进入即占并发闸并开始计时，退出自动收尾。

        with 块内抛异常 → 记为失败并原样抛出；该层不可用 → 直接抛 LayerUnavailable。
        """
        ok, reason = self.allow(layer)
        if not ok:
            self.skip(layer, stage, model, reason, ref=ref, title=title)
            raise LayerUnavailable(layer, reason)
        gate = self.gate(layer) if gated else None
        if gate is not None:
            await gate.acquire()
        try:
            rec = self.begin(layer, stage, model, ref=ref, title=title,
                             endpoint=endpoint, questions=questions,
                             state_hash=state_hash)
            t0 = time.monotonic()
            try:
                yield rec
            except asyncio.CancelledError:
                # 取消不是端点故障：不计失败、不触发熔断
                await self.finish(rec, ok=False, latency_ms=_ms(t0), err="已取消",
                                  verdict=rec.verdict, resp=rec.resp,
                                  count_failure=False)
                raise
            except BaseException as e:
                cfg_err = is_config_error(e)
                validation_err = bool(getattr(e, "validation_error", False))
                await self.finish(rec, ok=False, latency_ms=_ms(t0), err=_err_text(e),
                                  trace_id=rec.trace_id, verdict=rec.verdict,
                                  resp=rec.resp, ttfb_ms=rec.ttfb_ms,
                                  count_failure=not (cfg_err or validation_err),
                                  config_error=cfg_err,
                                  validation_error=validation_err)
                raise
            await self.finish(rec, ok=True, latency_ms=_ms(t0),
                              in_tokens=rec.in_tokens, out_tokens=rec.out_tokens,
                              trace_id=rec.trace_id, verdict=rec.verdict,
                              resp=rec.resp, ttfb_ms=rec.ttfb_ms)
        finally:
            if gate is not None:
                gate.release()

    # ------------------------------------------------------------ 批量任务

    def start_job(self, kind: str, label: str, layer: str, mode: str, total: int, *,
                  total_batches: Optional[int] = None, dry_run: bool = False,
                  model: str = "") -> str:
        with self._lock:
            self._job_seq += 1
            job = Job(id=f"job-{int(time.time() * 1000)}-{self._job_seq}", kind=kind,
                      label=label, layer=layer, mode=mode, total=max(0, int(total)),
                      total_batches=max(1, int(total_batches or 1)),
                      started_at=time.time(), started_ms=time.monotonic(),
                      dry_run=bool(dry_run), model=model)
            self._jobs[job.id] = job
            return job.id

    def job(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def is_running(self, kind: Optional[str] = None) -> bool:
        with self._lock:
            return any(kind is None or j.kind == kind for j in self._jobs.values())

    def progress(self, job_id: str, *, done: int = 0, changed: int = 0,
                 failed: int = 0, skipped: int = 0, batches: int = 0,
                 events: Optional[list[dict]] = None,
                 ttfb_ms: Optional[int] = None) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            job.done += done
            job.changed += changed
            job.failed += failed
            job.skipped += skipped
            job.done_batches += batches
            if failed and events:
                first_error = next((str(e.get("reason") or "") for e in events
                                    if e.get("reason")), "")
                if first_error:
                    job.last_error = first_error
            if ttfb_ms is not None:
                job.ttfb_sum += int(ttfb_ms)
                job.ttfb_count += 1
            if events:
                stamped = [{**e, "at": _iso(time.time())} for e in events]
                job.recent = (stamped + job.recent)[:MAX_JOB_EVENTS]

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            job.cancelled = True
            return True

    def finish_job(self, job_id: str, error: Optional[str] = None) -> None:
        with self._lock:
            job = self._jobs.pop(job_id, None)
            if job is None:
                return
            error = error or job.last_error or None
            record = {
                "id": job.id, "kind": job.kind, "label": job.label,
                "layer": job.layer, "mode": job.mode, "total": job.total,
                "done": job.done, "changed": job.changed, "failed": job.failed,
                "skipped": job.skipped,
                "duration_ms": max(0, _ms(job.started_ms)),
                "ttfb_avg_ms": (round(job.ttfb_sum / job.ttfb_count)
                                if job.ttfb_count else None),
                "finished_at": _iso(time.time()), "error": error, "dry_run": job.dry_run,
                "succeeded": job.done - job.failed,
                "status": ("cancelled" if job.cancelled else "empty" if job.total == 0
                           else "partial" if job.failed and job.done > job.failed
                           else "failed" if error or job.failed else "success"),
            }
            self._history.insert(0, record)
            del self._history[MAX_HISTORY:]

    # ------------------------------------------------------------ 快照

    def _layer_dict(self, name: str) -> dict:
        L = self._layers[name]
        lats = sorted(L.latencies)
        done = L.ok + L.fail
        now = time.time()
        if not L.configured:
            state = "unconfigured"
        elif not L.enabled:
            state = "disabled"
        elif L.paused:
            state = "paused"
        elif L.breaker_until > now:
            state = "breaker"
        elif L.inflight > 0:
            state = "running"
        else:
            state = "idle"
        return {
            "layer": name, "label": LAYER_LABEL.get(name, name), "state": state,
            "configured": L.configured, "enabled": L.enabled, "paused": L.paused,
            "calls": L.calls, "ok": L.ok, "fail": L.fail, "cache_hits": L.cache_hits,
            "success_rate": round(L.ok / done, 4) if done else None,
            "avg_ms": round(sum(lats) / len(lats)) if lats else None,
            "p95_ms": lats[max(0, math.ceil(0.95 * len(lats)) - 1)] if lats else None,
            "in_tokens": L.in_tokens, "out_tokens": L.out_tokens,
            "inflight": L.inflight, "concurrency": L.concurrency,
            "timeout_sec": L.timeout_sec, "model": L.model,
            "last_error": L.last_error, "config_error": L.config_error,
            "last_error_at": _iso(L.last_error_at),
            "last_ok_at": _iso(L.last_ok_at),
            "breaker_until": _iso(L.breaker_until) if L.breaker_until > now else None,
            "breaker_trips": L.breaker_trips,
            "consecutive_failures": L.consecutive_failures,
        }

    def layer_states(self) -> list[dict]:
        with self._lock:
            return [self._layer_dict(n) for n in ("jev", "big", "small")]

    def snapshot(self) -> dict:
        """实时面板一次轮询要的全部内存状态（深拷贝出锁）。"""
        with self._lock:
            return {
                "running": bool(self._jobs),
                "active": [j.to_dict() for j in self._jobs.values()],
                "history": [dict(h) for h in self._history],
                "recent": [r.to_dict() for r in reversed(self._recent)],
                "layers": [self._layer_dict(n) for n in ("jev", "big", "small")],
            }


def _ms(t0: float) -> int:
    return max(0, int((time.monotonic() - t0) * 1000))
