"""模型端点安全校验（ADR-035）。

模型请求发出前校验端点：仅允许 http/https，拒绝 localhost、环回、私有与保留地址。
后台「配置」页可以改写模型 Base URL，若不校验，一次被利用的保存就能让引擎带着
Bearer 密钥把请求发往内网或任意主机。

确需本地或局域网模型时显式开启 ALLOW_PRIVATE_MODEL_ENDPOINTS=1（默认关闭）。
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
import time
from typing import Optional
from urllib.parse import urlsplit

_BLOCKED_MSG = ("模型端点指向本机、环回或内网/保留地址，已被安全校验拦截；"
                "如确需使用本地或局域网模型，请在 .env 设置 ALLOW_PRIVATE_MODEL_ENDPOINTS=1")
_OK_TTL = 300.0
_FAIL_TTL = 30.0
# host → (过期时刻, 解析出的地址)；解析失败时地址列表为空
_cache: dict[str, tuple[float, list[str]]] = {}


class EndpointBlocked(Exception):
    """端点未通过安全校验；message 是可直接展示给管理员的中文说明。"""


def private_endpoints_allowed() -> bool:
    return os.environ.get("ALLOW_PRIVATE_MODEL_ENDPOINTS", "").strip().lower() in (
        "1", "true", "yes", "on")


def _resolve(host: str) -> list[str]:
    now = time.monotonic()
    hit = _cache.get(host)
    if hit and hit[0] > now:
        return hit[1]
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError:
        _cache[host] = (now + _FAIL_TTL, [])
        return []
    addrs = sorted({info[4][0] for info in infos})
    _cache[host] = (now + _OK_TTL, addrs)
    return addrs


def _is_global(addr: str) -> bool:
    """地址是否全局可路由（非环回 / 私有 / 链路本地 / 保留 / 组播）。"""
    try:
        ip = ipaddress.ip_address(addr.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        # 嵌在 IPv6 里的 IPv4 地址按内层地址判定，防 ::ffff:127.0.0.1 绕过
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner is not None:
            ip = inner
    return ip.is_global and not ip.is_multicast


async def check_endpoint(url: str, *, allow_private: Optional[bool] = None) -> None:
    """校验出站端点；不通过抛 EndpointBlocked。

    allow_private=None 时读环境变量；显式 True 用于确需本地模型的部署与测试注入。
    """
    allow = private_endpoints_allowed() if allow_private is None else allow_private
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise EndpointBlocked(f"模型端点只允许 http:// 或 https:// 开头（当前为 {url!r}）")
    host = (parts.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise EndpointBlocked("模型端点缺少主机名")
    if allow:
        return
    if host == "localhost" or host.endswith(".localhost"):
        raise EndpointBlocked(_BLOCKED_MSG)
    try:
        ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        addrs = await asyncio.to_thread(_resolve, host)
        if not addrs:
            raise EndpointBlocked(f"无法解析模型端点域名 {host}：请检查 Base URL 与网络连接")
    else:
        addrs = [host]
    if any(not _is_global(a) for a in addrs):
        raise EndpointBlocked(_BLOCKED_MSG)
