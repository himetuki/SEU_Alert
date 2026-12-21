"""Chat Completion 客户端（ADR-023：大模型/小模型/视觉模型统一走此协议）。

纪律：
- **neohorse-1-9b 等模型禁止携带任何思考参数**（ADR-017：带了就 400），
  `suppress_reasoning=True` 时请求体绝不出现 reasoning 字段；
- 非流式 JSON；返回文本 + usage。

ADR-035 起每次调用都经统一审核追踪（telemetry）：端点安全校验 → 并发闸 →
限流退避 → 调用记录落 model_calls 表。`layer` 标明是哪一层（big / small / vision），
`stage` 标明这次调用在做什么（review / normalize / ocr / wechat / extract / test）。
"""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Optional

import httpx

from ..credentials import clean_api_key
from ._retry import is_config_error, post_with_retry, server_hint, trace_of
from .netguard import check_endpoint
from .telemetry import LayerUnavailable, Telemetry

_UNSET = object()


@dataclass(frozen=True)
class ChatResult:
    text: str
    model: str
    latency_ms: int
    in_tokens: int = 0
    out_tokens: int = 0
    raw: Optional[dict] = None
    trace_id: str = ""


class ChatError(Exception):
    def __init__(self, message: str, status: int = 0, trace_id: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.trace_id = trace_id


class ChatLayerUnavailable(ChatError):
    """该层未配置 / 已暂停 / 熔断中：请求没有发出，调用方按降级链处理。"""

    def __init__(self, message: str, layer: str = "") -> None:
        super().__init__(message)
        self.layer = layer


class ChatValidationError(ChatError):
    """HTTP 成功，但模型输出未通过业务契约校验（不能记成成功调用）。"""
    validation_error = True       # 追踪层据此避免把契约错误当成服务故障熔断


@asynccontextmanager
async def _no_track():
    yield None


def _head(text: str, n: int = 40) -> str:
    return (text or "").strip().split("\n", 1)[0][:n]


def _verdict_of(verdict: Any, text: str) -> Optional[dict]:
    """verdict 参数：判定摘要 dict，或"从响应文本提取摘要"的函数。"""
    if isinstance(verdict, dict):
        return verdict
    if callable(verdict):
        try:
            out = verdict(text)
        except Exception:
            return None
        return out if isinstance(out, dict) else None
    return None


class ChatClient:
    def __init__(self, base_url: str, api_key: str, model: str, *,
                 suppress_reasoning: bool = True, timeout: float = 60.0,
                 client: Optional[httpx.AsyncClient] = None,
                 layer: str = "chat", telemetry: Optional[Telemetry] = None,
                 allow_private: Optional[bool] = None,
                 temperature: Optional[float] = None) -> None:
        self.base_url = (base_url or "").strip()   # 完整接口地址（如 …/v1/chat/completions），不再拼接
        self.api_key = clean_api_key(api_key)
        self.model = model
        self.suppress_reasoning = suppress_reasoning
        self.timeout = timeout
        self._client = client
        self._owns_client = client is None
        self.layer = layer                          # big | small | vision | chat
        self.telemetry = telemetry
        self._allow_private = allow_private         # None = 读环境变量
        self.temperature = temperature              # None = 请求不带该参数
        self.retries = 2
        self.sleep: Callable[[float], Awaitable[None]] = asyncio.sleep

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.api_key.isascii() and self.model and self.base_url)

    def set_timeout(self, timeout: float) -> None:
        """热更新超时（已在飞的请求不受影响）。"""
        self.timeout = float(timeout)
        if self._client is not None:
            self._client.timeout = timeout

    async def _ac(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    def endpoint(self) -> str:
        """完整接口地址由配置给出（ADR-040：客户端不自动拼路径）。"""
        return self.base_url

    async def _post(self, body: dict) -> tuple[httpx.Response, int]:
        url = self.endpoint()
        if not self.api_key.isascii() or any(ord(c) < 33 or ord(c) == 127 for c in self.api_key):
            raise ChatLayerUnavailable(
                "API Key 格式无效：密钥必须为不含空白的 ASCII 字符；"
                "请到「配置概览 → 模型」替换模板占位值或无效密钥", self.layer)
        await check_endpoint(url, allow_private=self._allow_private)
        client = await self._ac()
        try:
            return await post_with_retry(
                client, url, body, {"Authorization": f"Bearer {self.api_key}"},
                retries=self.retries, sleep=self.sleep)
        except httpx.ConnectError:
            raise                       # 调用方包装
        except (httpx.HTTPError, UnicodeError, ValueError) as e:
            # 含读超时（不自动重发）；错误中不得回显密钥
            message = str(e).replace(self.api_key, "***") if self.api_key else str(e)
            raise ChatError(f"请求失败: {message}") from e

    async def complete(self, system: str, user: str,
                       image_b64: Optional[str] = None, *,
                       stage: Optional[str] = None, ref: str = "",
                       title: Optional[str] = None,
                       temperature: Any = _UNSET,
                       verdict: Any = None,
                       validate: Any = None) -> ChatResult:
        """一次 Chat Completion；image_b64 为 PNG base64（不带 data: 前缀）。

        stage / ref / title 用于审核追踪；verdict 可传判定摘要 dict 或"从响应文本
        提取摘要"的函数。validate 是**业务契约校验器**：在 HTTP 成功后、追踪上下文
        结束前执行；不通过抛 ChatValidationError，该次调用记为失败（ADR-041）。
        """
        if not self.enabled:
            detail = "（密钥须为 ASCII 且不能使用模板占位值）" if self.api_key else ""
            raise ChatLayerUnavailable(
                "客户端未配置：请在「配置概览 → 模型」填写真实 API Key"
                + detail + "、模型名与完整接口地址", self.layer)
        content: Any = user
        if image_b64:
            content = [
                {"type": "text", "text": user},
                {"type": "image_url",
                 "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
            ]
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            "stream": False,
        }
        # suppress_reasoning=True → 绝不发送任何 reasoning 字段（ADR-017）
        temp = self.temperature if temperature is _UNSET else temperature
        if temp is not None:
            body["temperature"] = float(temp)
        t0 = time.monotonic()
        track = (self.telemetry.track(self.layer, stage or "chat", self.model,
                                      ref=ref, title=title or _head(user),
                                      endpoint="chat")
                 if self.telemetry is not None else _no_track())
        try:
            async with track as rec:
                try:
                    resp, ttfb = await self._post(body)
                except httpx.ConnectError as e:
                    raise ChatError(f"请求失败: 无法连接模型端点 {e!r}") from e
                if rec is not None:
                    rec.ttfb_ms = ttfb
                if resp.status_code != 200:
                    msg = f"HTTP {resp.status_code}: {resp.text[:200]}"
                    if resp.status_code == 404:
                        msg += ("（请确认接口地址是完整地址，"
                                "如 …/v1/chat/completions，客户端不会自动补路径）")
                    raise ChatError(msg, resp.status_code, trace_of(resp))
                data = resp.json()
                try:
                    text = data["choices"][0]["message"]["content"] or ""
                except (KeyError, IndexError, TypeError) as e:
                    raise ChatError(f"响应结构异常: {str(data)[:200]}") from e
                usage = data.get("usage") or {}
                in_tok = int(usage.get("prompt_tokens") or 0)
                out_tok = int(usage.get("completion_tokens") or 0)
                trace = trace_of(resp)
                if rec is not None:
                    # 先记 token 与响应：即使随后业务校验失败，排障信息也不能丢
                    rec.in_tokens, rec.out_tokens = in_tok, out_tok
                    rec.trace_id, rec.resp = trace, data
                if validate is not None:
                    try:
                        checked = validate(text)
                    except ChatValidationError:
                        raise
                    except (ValueError, TypeError, KeyError, IndexError) as e:
                        raise ChatValidationError(f"模型输出校验失败: {e}") from e
                    if isinstance(checked, dict):
                        summary = checked
                    else:
                        summary = _verdict_of(verdict, text)
                else:
                    summary = _verdict_of(verdict, text)
                if rec is not None:
                    rec.verdict = summary
                return ChatResult(text=text.strip(), model=self.model,
                                  latency_ms=int((time.monotonic() - t0) * 1000),
                                  in_tokens=in_tok, out_tokens=out_tok,
                                  raw=data, trace_id=trace)
        except LayerUnavailable as e:
            raise ChatLayerUnavailable(str(e), self.layer) from None
