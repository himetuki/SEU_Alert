"""模型请求的退避重试（ADR-035，Chat 与 JEV 客户端共用）。

原则：
- **限流（429）与上游故障（5xx / 529）才值得重试**，指数退避，最多补发两次；
  其余 4xx 是请求本身的问题，重试无意义。
- **连接都没建立**（ConnectError）：重试不会造成重复计费，最多补发一次。
- **读超时不自动重发**：请求可能已被对方处理，重发等于重复计费（architecture.md
  「已发送的超时请求不要无条件重试」）。
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Awaitable, Callable

import httpx

RETRY_STATUS = {429, 500, 502, 503, 504, 529}
# 这些状态是"请求/权限/配置"问题，重试与熔断都无意义（ADR-040）
CONFIG_STATUS = {400, 401, 403, 404, 405, 413, 415, 422}


def is_config_error(exc: BaseException) -> bool:
    status = getattr(exc, "status", 0) or 0
    return status in CONFIG_STATUS


def server_hint(text: str, limit: int = 160) -> str:
    """从 `HTTP 403: {json}` 里取出服务端给的原话（网关的模型权限提示很有用）。"""
    raw = str(text or "")
    m = re.search(r"HTTP \d{3}[^:]*:\s*(.*)", raw, re.S)
    body = (m.group(1) if m else raw).strip()
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if isinstance(data, dict):
        err = data.get("error") if isinstance(data.get("error"), dict) else data
        msg = err.get("message") or err.get("detail") or err.get("msg") or ""
        if isinstance(msg, list):
            msg = "; ".join(str(x.get("msg", x)) if isinstance(x, dict) else str(x)
                            for x in msg[:3])
        body = str(msg or body)
    body = re.sub(r"\s+", " ", body).strip()
    return body[:limit]


def retry_delay(resp: httpx.Response, base: float) -> float:
    """对方给了 Retry-After 就尊重它（封顶 5 秒），否则用指数退避的基值。"""
    raw = resp.headers.get("Retry-After", "")
    try:
        return min(5.0, max(0.0, float(raw)))
    except ValueError:
        return base


async def post_with_retry(client: httpx.AsyncClient, url: str, body: dict,
                          headers: dict, *, retries: int = 2,
                          sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
                          ) -> tuple[httpx.Response, int]:
    """POST 并按需退避重试；返回 (最终响应, 最后一战的首字节耗时 ms)。

    网络异常原样抛出（httpx.HTTPError 等），由调用方包装成各自的错误类型。
    """
    delay = 0.5
    resp: httpx.Response | None = None
    for attempt in range(retries + 1):
        t0 = time.monotonic()
        try:
            resp = await client.post(url, json=body, headers=headers)
        except httpx.ConnectError:
            if attempt >= 1:
                raise
            await sleep(delay)
            delay *= 3
            continue
        ttfb = int((time.monotonic() - t0) * 1000)
        if resp.status_code not in RETRY_STATUS or attempt >= retries:
            return resp, ttfb
        await sleep(retry_delay(resp, delay))
        delay *= 3
    assert resp is not None            # 循环必然 return 或 raise，这里只为类型收尾
    return resp, 0


def trace_of(resp: httpx.Response) -> str:
    """尽量取出 traceId：先看响应头，再看响应体（网关的 traceId / trace_id / request_id）。"""
    trace = resp.headers.get("x-trace-id") or resp.headers.get("x-request-id") or ""
    if not trace:
        try:
            body = resp.json()
            trace = str(body.get("traceId") or body.get("trace_id")
                        or body.get("request_id") or "")
        except Exception:
            trace = ""
    return trace


def error_text(status: int, resp: httpx.Response) -> str:
    """错误体里的人话：兼容 {message} / {detail} / 裸文本，截断 200 字。"""
    try:
        body = resp.json()
    except Exception:
        return f"HTTP {status}: {resp.text[:200]}"
    if isinstance(body, dict):
        detail = body.get("message") or body.get("detail") or body.get("msg") or ""
        if isinstance(detail, list):
            detail = "; ".join(str(d.get("msg", d)) if isinstance(d, dict) else str(d)
                               for d in detail[:3])
        code = body.get("code", "")
        text = str(detail)[:200] or str(body)[:200]
        return f"HTTP {status}{f' [{code}]' if code else ''}: {text}"
    return f"HTTP {status}: {str(body)[:200]}"
