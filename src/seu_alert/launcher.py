"""本机后台探测、端口选择与启动流程（源码启动器和便携版共用）。"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import socket
import subprocess
import sys
import time
import webbrowser

SERVICE = "SEU_Alert"
LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 8000
_MAX_RESPONSE = 64 * 1024


def _check_port(port: int) -> int:
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("端口必须是 1–65535 的整数")
    return port


def _local_request(port: int, method: str, path: str, *, origin: bool = False) -> dict | None:
    """只连接字面量 IPv4 回环地址；不使用代理、不跟随重定向、不解析其他主机。"""
    port = _check_port(port)
    connection = http.client.HTTPConnection(LOOPBACK, port, timeout=2)
    headers = {"Connection": "close"}
    token = os.environ.get("ADMIN_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if origin:
        headers["Origin"] = f"http://{LOOPBACK}:{port}"
    try:
        connection.request(method, path, body=b"" if method == "POST" else None,
                           headers=headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            return None
        body = response.read(_MAX_RESPONSE + 1)
        if len(body) > _MAX_RESPONSE:
            return None
        data = json.loads(body)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def probe_backend(port: int) -> dict | None:
    """仅把带明确身份标识的本机后端识别为 SEU_Alert。"""
    data = _local_request(port, "GET", "/api/identity")
    if data is None or data.get("ok") is not True or data.get("service") != SERVICE:
        return None
    return data


def port_is_free(port: int) -> bool:
    _check_port(port)
    with socket.socket() as sock:
        try:
            sock.bind((LOOPBACK, port))
        except OSError:
            return False
        return True


def find_available_port(preferred: int = DEFAULT_PORT, attempts: int = 100) -> int:
    """首选端口空闲则返回；否则向后寻找，找不到时让系统分配。"""
    preferred = _check_port(preferred)
    for port in range(preferred, min(65535, preferred + attempts)):
        if port_is_free(port):
            return port
    with socket.socket() as sock:
        sock.bind((LOOPBACK, 0))
        return int(sock.getsockname()[1])


def request_shutdown(port: int) -> bool:
    """只向已通过身份识别的本机后台发送关闭请求。"""
    if probe_backend(port) is None:
        return False
    return _local_request(port, "POST", "/api/shutdown", origin=True) is not None


def preferred_port() -> int:
    try:
        return _check_port(int(os.environ.get("ADMIN_PORT", DEFAULT_PORT)))
    except ValueError:
        return DEFAULT_PORT


def _choose_port() -> tuple[int, dict | None]:
    port = preferred_port()
    existing = probe_backend(port)
    if existing is not None:
        return port, existing
    if not port_is_free(port):
        selected = find_available_port(port)
        print(f"[启动器] {port} 端口被其他服务占用，已改用 {selected} 端口。")
        port = selected
    return port, None


def _wait_backend(port: int, process: subprocess.Popen | None = None,
                  timeout: float = 30) -> dict | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        identity = probe_backend(port)
        if identity is not None:
            return identity
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"管理后台提前退出，退出码：{process.returncode}")
        time.sleep(0.2)
    return None


def _open_browser(port: int) -> None:
    url = f"http://{LOOPBACK}:{port}/"
    try:
        webbrowser.open(url)
    except Exception as exc:
        print(f"[启动器] 自动打开浏览器失败：{exc!r}；请手动访问 {url}")


def _confirm_existing(port: int, extra_service: bool) -> int | None:
    print(f"SEU_Alert 服务已在 {port} 端口启动，请直接访问：http://{LOOPBACK}:{port}/")
    print("  1. 直接打开后台（不启动第二份服务）")
    print("  2. 关闭已启动的服务，再在当前端口启动")
    print("  3. 退出")
    choice = input("请选择 [1/2/3，默认 1]：").strip() or "1"
    if choice == "1":
        _open_browser(port)
        return 0
    if choice != "2":
        return 0
    if not request_shutdown(port):
        print("[启动器] 关闭请求未成功，请手动结束原服务后重试。")
        return 1
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline and probe_backend(port) is not None:
        time.sleep(0.2)
    return None


def _wait_closed(port: int, timeout: float = 8) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and probe_backend(port) is not None:
        time.sleep(0.2)
    return probe_backend(port) is None


def run_portable() -> int:
    """便携版：识别已有实例，或选择端口后启动后台。"""
    port, existing = _choose_port()
    if existing is not None:
        decision = _confirm_existing(port, extra_service=False)
        if decision is not None:
            return decision
    from .admin import main as admin_main
    admin_main(port=port, open_browser=True)
    return 0


def _stop_child(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def run_source() -> int:
    """源码启动器：后台与主管道一同启动，退出时只关闭自己拉起的后台。"""
    port, existing = _choose_port()
    if existing is not None:
        decision = _confirm_existing(port, extra_service=True)
        if decision is not None:
            return decision
    admin = subprocess.Popen(
        [sys.executable, "-m", "seu_alert.admin", "--no-browser", "--port", str(port)],
        cwd=os.getcwd(), shell=False)
    try:
        if _wait_backend(port, admin) is None:
            raise RuntimeError("管理后台 30 秒内未就绪，请检查日志与配置。")
        print(f"[启动器] 管理后台已就绪：http://{LOOPBACK}:{port}/")
        _open_browser(port)
        pipeline = subprocess.Popen([sys.executable, "-m", "seu_alert.main"],
                                    cwd=os.getcwd(), shell=False)
        try:
            return pipeline.wait()
        finally:
            _stop_child(pipeline)
    finally:
        request_shutdown(port)
        try:
            admin.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _stop_child(admin)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SEU_Alert 本机启动器")
    parser.add_argument("--mode", choices=("source", "portable"), default="source")
    args = parser.parse_args(argv)
    try:
        return run_portable() if args.mode == "portable" else run_source()
    except (RuntimeError, OSError) as exc:
        print(f"[启动器] 启动失败：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n[启动器] 正在停止本次启动的服务…")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
