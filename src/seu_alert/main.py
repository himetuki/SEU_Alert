"""装配 + 启动（ADR-023 版）：多出口分发 + 投稿提取栈 + 临期提醒调度。

    .venv\\Scripts\\python -m seu_alert.main [--seconds N] [--forever]
    .venv\\Scripts\\python -m seu_alert.submit --text/--image/--course ...   # 本地投稿

DELIVER_MODE 逗号组合：file（测试期留档）| pushplus（微信强推送）| qq（内部测试）。
QQ 私聊为内部测试通道，不专门维护适配（ADR-023）。
"""

from __future__ import annotations

import argparse
import asyncio
import signal
from dataclasses import dataclass, field
from typing import Optional

from .adapters.onebot import OneBotServer
from .adapters.user_report import SubmissionIntake
from .adapters.web import SCANNERS, WebPoller, WebSource
from .botcmd import handle_private
from .config import (
    ConfigError,
    Settings,
    load_groups,
    load_subscriptions,
    load_tree,
    load_web_sources,
)
from .deliver.file import FileDeliverer
from .deliver.multi import MultiDeliverer
from .deliver.pushplus import PushPlusDeliverer
from .deliver.qq import QqDeliverer
from .pipeline.briefing import BriefingEngine
from .pipeline.classifier_stub import classify_stub
from .pipeline.extract_stack import SubmissionExtractor
from .pipeline.jev import JevClient
from .pipeline.llm import ChatClient
from .pipeline.ocr import build_ocr_provider
from .pipeline.reminder import ReminderScheduler
from .pipeline.review import ReviewEngine
from .pipeline.runner import Runner
from .pipeline.telemetry import Telemetry
from .pipeline.tree import TreeClassifier, build_pipeline_classifier
from .store import db as store_db
from .store import queries


def build_extractor(s: Settings, *, telemetry=None, allow_private=None
                    ) -> SubmissionExtractor:
    """投稿提取栈：OCR/视觉（图→文）→ 大模型（可选）→ 小模型（备用）。

    ADR-035 起各层客户端带 layer 标记，所有调用进统一审核追踪。
    """
    def _chat(base: str, key: str, model: str, layer: str, **kw) -> Optional[ChatClient]:
        return (ChatClient(base, key, model, layer=layer, telemetry=telemetry,
                           allow_private=allow_private, **kw)
                if model else None)

    vision = _chat(s.vision_base_url, s.vision_api_key, s.vision_model, "vision")
    # 大模型未单独配置时沿用 CHAT_*（ADR-023 的可选层）
    big = _chat(s.big_base_url, s.big_api_key, s.big_model or s.chat_model, "big")
    small = _chat(s.small_base_url, s.small_api_key,
                  s.small_model or s.chat_model, "small", suppress_reasoning=True)
    ocr = None
    if s.ocr_provider != "none":
        try:
            ocr = build_ocr_provider(s.ocr_provider, s.ocr_base_url,
                                     s.ocr_api_key, s.ocr_api_secret,
                                     s.ocr_engine_id)
        except Exception as e:
            print(f"[main] OCR provider 初始化失败（按未配置处理）: {e!r}")
    return SubmissionExtractor(vision=vision, big=big, small=small, ocr=ocr,
                               chain=s.submit_extract_chain)


@dataclass
class Runtime:
    settings: Settings
    groups: object
    subs: object
    conn: object
    runner: Runner
    intake: SubmissionIntake
    scheduler: ReminderScheduler
    server: Optional[OneBotServer]
    pollers: dict = field(default_factory=dict)      # source_id → WebPoller（ADR-026 后台用）
    review: object = None                            # ReviewEngine（ADR-035 后台审核页用）
    telemetry: object = None                         # 统一审核追踪
    telemetry_sink: object = None                    # 本运行时注册的 sink（热重启所有权判据）
    tasks: list = field(default_factory=list)        # 后台常驻任务（重启时统一取消，ADR-037）


async def build_runtime(s: Settings, with_server: bool = True,
                        telemetry=None) -> Runtime:
    """装配运行时。

    telemetry 传入旧实例时复用它：后台热重启（ADR-037）后审核流水与各层统计不丢，
    新连接会把后续调用记录继续落到 model_calls。
    """
    s.ensure_dirs()
    if s.classifier not in ("stub", "tree"):
        raise ConfigError(f"CLASSIFIER 只能是 stub|tree，当前 {s.classifier!r}")

    tree = load_tree(s.config_dir / "tree.yml")
    groups = load_groups(s.config_dir / "groups.yml", catalog=tree.catalog)
    subs = load_subscriptions(s.config_dir / "subscriptions.yml", catalog=tree.catalog)
    conn = await store_db.connect(s)
    await store_db.init_schema(conn)
    group_names = {gid: g.name for gid, g in groups.groups.items()}

    server = OneBotServer(s.onebot_host, s.onebot_port, s.onebot_token) if with_server else None

    # ---- 分发出口（可组合）----
    deliverers = {}
    for mode in Settings.parse_deliver_modes(s.deliver_mode):
        if mode == "file":
            deliverers["file"] = FileDeliverer(s.outbox_dir, group_names=group_names)
        elif mode == "pushplus":
            deliverers["pushplus"] = PushPlusDeliverer(
                default_token=s.pushplus_token, topic=s.pushplus_topic,
                token_of=lambda qq: queries.user_pushplus_token(conn, qq),
                group_names=group_names)
        elif mode == "qq":
            deliverers["qq"] = QqDeliverer(server, group_names=group_names)
    deliverer = deliverers[next(iter(deliverers))] if len(deliverers) == 1 \
        else MultiDeliverer(deliverers)

    # ---- 审核引擎（ADR-035）：统一追踪 + JEV / 大模型 / 小模型 ----
    tev = telemetry or Telemetry()
    allow_private = s.allow_private_model_endpoints
    jev_client = JevClient(s.jev_base_url, s.jev_api_key, model=s.jev_model,
                           telemetry=tev, allow_private=allow_private)
    big_key, big_base = s.big_api_key or s.chat_api_key, s.big_base_url or s.chat_base_url
    big_model = s.big_model or s.chat_model
    small_key = s.small_api_key or s.chat_api_key
    small_base = s.small_base_url or s.chat_base_url
    small_model = s.small_model or s.chat_model
    chat = {
        "big": ChatClient(big_base, big_key, big_model, layer="big",
                          telemetry=tev, allow_private=allow_private),
        "small": ChatClient(small_base, small_key, small_model, layer="small",
                            suppress_reasoning=True, telemetry=tev,
                            allow_private=allow_private),
    }
    engine = ReviewEngine(s, jev=jev_client, chat=chat, telemetry=tev,
                          groups=groups, allow_private=allow_private)
    engine.attach_conn(conn)          # 调用记录与纠偏样本都落这条（监控 loop 的）连接
    telemetry_sink = tev.sink         # 记录本运行时拥有的 sink，旧运行时收尾时据此判断
    classifier = build_pipeline_classifier(engine)

    # ---- 提醒调度 +  runner ----
    scheduler = ReminderScheduler(conn, deliverer, offsets=s.reminder_offsets,
                                  interval=s.reminder_interval)
    runner = Runner(s, groups, subs, deliverer, conn,
                    classifier=classifier,
                    reminder_hook=scheduler.schedule_for,
                    shadow_hook=engine.shadow_for,
                    briefing_hook=BriefingEngine(chat, engine.cfg).generate)
    await runner.restore_dedup()

    intake = SubmissionIntake(
        extractor=build_extractor(s, telemetry=tev, allow_private=allow_private),
        on_notice=lambda ev: runner.handle_event(ev), db=conn)
    return Runtime(settings=s, groups=groups, subs=subs, conn=conn,
                   runner=runner, intake=intake, scheduler=scheduler,
                   server=server, pollers={}, review=engine, telemetry=tev,
                   telemetry_sink=telemetry_sink)


async def spawn_web_pollers(runtime: Runtime) -> dict:
    """为所有 web 源创建轮询器并常驻运行；返回 {source_id: WebPoller}。"""
    pollers: dict = {}
    for src in load_web_sources(runtime.settings.config_dir / "web-sources.yml").sources:
        if not src.enabled:
            print(f"[web:{src.id}] 已停用（web-sources.yml enabled: false），跳过")
            continue
        seen = await queries.load_web_seen(runtime.conn, src.id)
        poller = WebPoller(
            source=WebSource(id=src.id, kind=src.kind, name=src.name,
                             root=src.root, interval=src.interval),
            scanner=SCANNERS[src.kind],
            seen=seen,
            on_notice=lambda ev: runtime.runner.handle_event(ev),
            mark_seen=lambda key, sid=src.id: queries.mark_web_seen(
                runtime.conn, sid, key),
        )
        pollers[src.id] = poller
        runtime.tasks.append(asyncio.create_task(poller.run_forever()))
    runtime.pollers = pollers
    return pollers


async def start_background(runtime: Runtime) -> None:
    """启动后台常驻任务：web 轮询 + 临期提醒调度（句柄都记在 runtime.tasks 上）。"""
    await spawn_web_pollers(runtime)
    runtime.tasks.append(asyncio.create_task(runtime.scheduler.run_forever()))


async def shutdown_runtime(runtime: Runtime) -> None:
    """收尾旧运行时：取消常驻任务 → 关模型客户端与数据库连接。

    热重启（ADR-037）与进程退出共用；任务取消失败只记日志，不阻塞重启。
    """
    tasks = list(getattr(runtime, "tasks", []) or [])
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    review = getattr(runtime, "review", None)
    for client in ([getattr(review, "jev", None)] +
                   list((getattr(review, "chat", None) or {}).values())):
        if client is not None and hasattr(client, "aclose"):
            try:
                await client.aclose()
            except Exception as e:
                print(f"[main] 关闭模型客户端失败: {e!r}")
    tev = getattr(runtime, "telemetry", None)
    if tev is not None:
        owned_sink = getattr(runtime, "telemetry_sink", None)
        # 热重启时新运行时可能已复用同一 Telemetry 并绑定新连接；
        # 旧运行时只能清掉自己注册的 sink，不能把新 sink 一起清掉。
        if owned_sink is None or tev.sink is owned_sink:
            tev.sink = None
    conn = getattr(runtime, "conn", None)
    if conn is not None:
        try:
            await conn.close()
        except Exception as e:
            print(f"[main] 关闭数据库连接失败: {e!r}")


def validate_bootstrap(s: Settings) -> None:
    """重启前先验证新配置能装配，避免把跑着的后台切换成起不来的状态。

    只做读取与校验，不建连接、不写盘；失败抛 ConfigError（文案可直接展示）。
    """
    tree = load_tree(s.config_dir / "tree.yml")
    load_groups(s.config_dir / "groups.yml", catalog=tree.catalog)
    load_subscriptions(s.config_dir / "subscriptions.yml", catalog=tree.catalog)
    load_web_sources(s.config_dir / "web-sources.yml")
    Settings.parse_deliver_modes(s.deliver_mode)


async def amain(seconds: int | None) -> int:
    s = Settings.from_env()
    rt = await build_runtime(s, with_server=True)
    runner, server = rt.runner, rt.server

    await spawn_web_pollers(rt)
    web_cfg = load_web_sources(s.config_dir / "web-sources.yml")

    await server.start()
    modes = " + ".join(Settings.parse_deliver_modes(s.deliver_mode))
    print(f"[main] 反向 WS 监听 ws://{s.onebot_host}:{s.onebot_port}，等 NapCat 连入")
    print(f"[main] 分发出口=[{modes}]；分类器={s.classifier}；提醒档位={s.reminder_offsets}h")
    print(f"[main] 审核口径：JEV={'已配置' if rt.review.jev and rt.review.jev.enabled else '未配置'}"
          f" · 大模型={'已配置' if rt.review.chat.get('big') and rt.review.chat['big'].enabled else '未配置'}"
          f" · 小模型={'已配置' if rt.review.chat.get('small') and rt.review.chat['small'].enabled else '未配置'}")
    print(f"[main] 画像群 {len(rt.groups.groups)} 个 · 订阅用户 {len(rt.subs.subs)} 个 · "
          f"web 源 {len(web_cfg.sources)} 个 · 提取链={s.submit_extract_chain}")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, ValueError):
            pass

    async def consume_group() -> None:
        async for ev in server.events():
            try:
                await runner.handle_event(ev)
            except Exception as e:
                print(f"[main] 事件处理失败: {e!r}")

    async def consume_private() -> None:
        async for pm in server.private_messages():
            try:
                reply = await handle_private(pm.user_id, pm.text, rt.groups,
                                             rt.subs,
                                             s.config_dir / "subscriptions.yml",
                                             rt.conn)
                if reply:
                    await server.call_action(
                        "send_private_msg",
                        {"user_id": int(pm.user_id), "message": reply})
            except Exception as e:
                print(f"[main] 私聊处理失败: {e!r}")

    async def watchdog() -> None:
        warned = False
        while not stop.is_set():
            await asyncio.sleep(30)
            if server.stats["connected"] == 0 and not warned:
                print("[watchdog] NapCat 未连接——检查反向 WS 配置与登录态")
                warned = True
            elif server.stats["connected"] > 0 and warned:
                print("[watchdog] NapCat 已连入")
                warned = False

    tasks = [asyncio.create_task(c) for c in
             (consume_group(), consume_private(), watchdog(),
              rt.scheduler.run_forever())]
    try:
        if seconds:
            await asyncio.wait_for(stop.wait(), timeout=seconds)
        else:
            await stop.wait()
    except asyncio.TimeoutError:
        pass
    finally:
        for t in tasks:
            t.cancel()
        await server.stop()
        await rt.conn.close()
        print(f"[main] 结束：{runner.stats}；连接统计 {server.stats}")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="seu_alert 主管道（ADR-023）")
    ap.add_argument("--seconds", type=int, default=0, help="运行秒数，0=持续")
    ap.add_argument("--forever", action="store_true", help="持续运行（默认）")
    args = ap.parse_args()
    raise SystemExit(asyncio.run(
        amain(None if (args.forever or not args.seconds) else args.seconds)))


if __name__ == "__main__":
    main()
