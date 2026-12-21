"""ADR-035 测试：审核追踪 / JEV 协议 / 提示词与偏向热配置 / 语义复核强校验 / 重审纠偏。

原则：不发真实网络。模型端点用 httpx.MockTransport，JEV 用脚本化的假客户端，
数据库用临时目录里的真实 SQLite（aiosqlite）。
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import httpx
import pytest

from seu_alert.config import CATS, Settings, load_tree
from seu_alert.contracts import ClassifiedEvent, RawEvent
from seu_alert.deliver.file import FileDeliverer
from seu_alert.pipeline import extract as ex
from seu_alert.pipeline import netguard
from seu_alert.pipeline import review as rv
from seu_alert.pipeline.jev import (Answer, JevClient, JevError, JevResult,
                                    build_state, parse_answers, root_questions)
from seu_alert.pipeline.llm import ChatClient
from seu_alert.pipeline.runner import Runner
from seu_alert.pipeline.telemetry import LayerUnavailable, Telemetry
from seu_alert.store import db as store_db
from seu_alert.store import queries

TREE = """
categories:
  homework: {label: 作业, criteria: "课程作业、实验、报告"}
  lecture:  {label: 讲座, criteria: "参加型活动：讲座、宣讲会"}
  notice:   {label: 通知, criteria: "正式通知、公示"}
  chat:     {label: 闲聊, criteria: "寒暄、灌水"}
thresholds: { is_info_below: 0.6, low_conf_margin: 0.15 }
root:
  call: jev
  questions: [is_info, cat, cat2, urg, has_ddl, action]
  drop_if: { is_info_below: 0.6, cat_in: [chat] }
  state_max_chars: 1500
branches:
  - when: { cat: [homework] }
    questions: [channel, exam_type]
extract:
  fields: { homework: [deadline], lecture: [time, place] }
  trigger: "has_ddl"
"""

NOTICE = "高等数学第五章习题册作业已发布，请于12月15日(周二) 23:59 前提交至学习通，逾期不计分。"


def _settings(tmp_path: Path, *, classifier="tree") -> Settings:
    cfg = tmp_path / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    return Settings(
        data_dir=tmp_path / "data", log_dir=tmp_path / "data" / "logs",
        config_dir=cfg, outbox_dir=tmp_path / "data" / "outbox",
        onebot_host="127.0.0.1", onebot_port=0, onebot_token="",
        deliver_mode="file", classifier=classifier, admin_qq="",
        jev_base_url="https://8.8.8.8", jev_api_key="k",
        chat_base_url="https://8.8.8.8", chat_api_key="k", chat_model="m")


def _write_tree(tmp_path: Path, text: str = TREE) -> None:
    cfg = tmp_path / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "tree.yml").write_text(text, encoding="utf-8")


def _ev(text: str = NOTICE, source: str = "qq_group") -> RawEvent:
    return RawEvent(source, "111", "马原群", "10001", "王老师", "m1", text,
                    int(time.time()))


def _answers(*, is_info=0.9, cat="homework", cat2=None, urg=2.0, has_ddl=0.8,
             action="submit", probs=None, channel=None) -> dict:
    out = {
        "is_info": Answer("noul", {}, noul=is_info),
        "cat": Answer("choice", probs or {cat: 0.9, "notice": 0.1},
                      choice=cat, confidence=0.8),
        "cat2": Answer("choice", {cat2 or cat: 0.9, "notice": 0.1},
                       choice=cat2 or cat, confidence=0.8),
        "urg": Answer("score", {"0": 0.1, "1": 0.1, "2": 0.8}, score=urg, confidence=0.7),
        "has_ddl": Answer("noul", {}, noul=has_ddl),
        "action": Answer("choice", {action: 0.9}, choice=action, confidence=0.9),
    }
    if channel:
        out["channel"] = Answer("choice", {channel: 0.95}, choice=channel, confidence=0.95)
    return out


class FakeJev:
    """脚本化 JEV：按调用次数依次返回给定答案；可注入异常。"""

    def __init__(self, script: list, error: Exception | None = None) -> None:
        self.script = list(script)
        self.error = error
        self.calls: list[tuple[str, dict]] = []
        self.enabled = True
        self.model = "fake-jev"
        self.base_url = "https://8.8.8.8"
        self.api_key = "k"

    def set_timeout(self, seconds: float) -> None:
        self.timeout = seconds

    async def decide(self, state, questions, *, stage="root", ref="", title="",
                     verdict=None) -> JevResult:
        self.calls.append((stage, questions))
        if self.error is not None:
            raise self.error
        answers = self.script.pop(0) if self.script else _answers()
        if stage == "secondary" and "cat2" not in answers:
            options = questions.get("cat2", {}).get("criteria", {})
            chosen = next(iter(options), None)
            if chosen:
                answers = {**answers, "cat2": Answer("choice", {chosen: 0.95},
                                                     choice=chosen, confidence=0.95)}
        if stage == "branch" and not (set(answers) & {"channel", "exam_type", "stage", "scope", "format"}):
            # 旧夹具把分支响应写在第二位；两阶段后第二位用于次类，分支取下一份
            answers = self.script.pop(0) if self.script else answers
        if verdict is not None:
            try:
                verdict(JevResult(answers=answers, model=self.model))
            except Exception:
                pass
        return JevResult(answers=answers, model=self.model)


def _chat_client(replies, *, layer="small") -> ChatClient:
    """用 MockTransport 造一个真 ChatClient（走完整的请求构造与校验路径）。"""
    box = {"replies": list(replies)}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is False
        assert "reasoning" not in json.dumps(body)          # ADR-017
        if not box["replies"]:
            return httpx.Response(500, text="脚本已用完")
        content = box["replies"].pop(0)
        if isinstance(content, httpx.Response):
            return content
        return httpx.Response(200, json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 20}})

    return ChatClient("https://8.8.8.8", "k", "m", layer=layer,
                      client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
                      allow_private=True)


def _secondary_json(parent, child):
    return json.dumps([{"index": 0, "primary": parent, "cat2": child}], ensure_ascii=False)


def _verdict_json(n: int = 1, **over) -> str:
    rows = []
    for i in range(n):
        row = {"index": i, "cat": "homework", "cat2": "homework", "is_info": 0.95,
               "urg": 3, "has_ddl": True, "action": "submit", "confidence": 0.9,
               "reason": "习题册作业"}
        row.update(over)
        rows.append(row)
    return json.dumps(rows, ensure_ascii=False)


# ---------------------------------------------------------------- 配置与提示词

class TestReviewSettings:
    def test_missing_file_falls_back_to_defaults(self, tmp_path):
        cfg = rv.load_review_settings(tmp_path)
        assert cfg["bias"]["stance"] == "strict"
        assert cfg["jev"]["concurrency"] == 4

    def test_save_merges_partial_patch_and_reloads(self, tmp_path):
        saved, changed = rv.save_review_settings(
            tmp_path, {"bias": {"stance": "recall"}, "big": {"extra_prompt": "实验室组会算讲座"}})
        assert saved["bias"]["stance"] == "recall"
        assert saved["bias"]["confidence_floor"] == 0.6          # 未提交的字段保留默认
        assert "bias.stance" in changed and "big.extra_prompt" in changed
        again = rv.load_review_settings(tmp_path)
        assert again["big"]["extra_prompt"] == "实验室组会算讲座"

    def test_validate_rejects_bad_values(self):
        errs = rv.validate_patch({"bias": {"stance": "yolo"},
                                  "jev": {"concurrency": 99},
                                  "nope": {"x": 1}})
        assert any("bias.stance" in e for e in errs)
        assert any("jev.concurrency" in e for e in errs)
        assert any("nope" in e for e in errs)

    def test_save_rejects_unknown_field(self, tmp_path):
        with pytest.raises(ValueError):
            rv.save_review_settings(tmp_path, {"bias": {"bogus": True}})

    def test_thresholds_roundtrip_updates_both_spellings(self, tmp_path):
        _write_tree(tmp_path)
        th = rv.save_thresholds(tmp_path / "config", 0.7, 0.2)
        assert th == {"is_info_below": 0.7, "low_conf_margin": 0.2}
        raw = (tmp_path / "config" / "tree.yml").read_text(encoding="utf-8")
        assert "0.7" in raw and "0.2" in raw
        tree = load_tree(tmp_path / "config" / "tree.yml")
        assert tree.drop_is_info_below == 0.7 and tree.low_conf_margin == 0.2

    def test_thresholds_need_range(self, tmp_path):
        _write_tree(tmp_path)
        with pytest.raises(ValueError):
            rv.save_thresholds(tmp_path / "config", 1.5, 0.2)

    def test_prompt_layers_and_stance(self, tmp_path):
        _write_tree(tmp_path)
        cfg = rv.default_settings()
        system = rv.build_review_system(cfg, "small",
                                        categories={"homework": ("作业", "课程作业")})
        assert "homework 作业" in system and "边界判据" in system
        assert rv.STANCE_TEXT["strict"][:8] in system
        cfg["big"]["extra_prompt"] = "实验室组会通知一律判 lecture"
        cfg["bias"]["stance"] = "recall"
        system = rv.build_review_system(cfg, "big", samples=[
            {"text": "组会通知", "cat": "lecture", "wrong": "notice"}])
        assert "实验室组会通知一律判 lecture" in system
        assert "补充审核规则" in system and "组会通知" in system
        assert rv.STANCE_TEXT["recall"][:8] in system

    def test_jev_preamble_follows_stance_unless_custom(self):
        cfg = rv.default_settings()
        assert "宁漏勿误" in rv.jev_preamble(cfg)
        cfg["bias"]["stance"] = "recall"
        assert "宁可多留" in rv.jev_preamble(cfg)
        cfg["jev"]["preamble"] = "自定义口径"
        assert rv.jev_preamble(cfg) == "自定义口径"

    def test_jev_preamble_supports_override_and_extra_rules(self):
        """JEV 没有 chat 的 system 消息：整体口径与补充规则都拼进 state 开头的口径段。"""
        cfg = rv.default_settings()
        cfg["jev"]["system_prompt"] = "整体覆盖的判定倾向"
        assert rv.jev_preamble(cfg).startswith("整体覆盖的判定倾向")
        cfg["jev"]["extra_prompt"] = "实验室组会一律按讲座处理"
        text = rv.jev_preamble(cfg)
        assert "补充审核规则" in text and "实验室组会一律按讲座处理" in text
        cfg["jev"]["preamble"] = "preamble 优先"
        assert rv.jev_preamble(cfg).startswith("preamble 优先")
        cfg["jev"]["extra_prompt"] = "长" * 3000
        assert len(rv.jev_preamble(cfg)) <= 1500          # 不挤占正文预算

    def test_prompt_fields_accepted_model_moved_to_env(self):
        """模型 ID 已迁到 .env 的 JEV_MODEL（ADR-039），审核配置只收口径字段。"""
        assert rv.validate_patch({"jev": {"system_prompt": "口径",
                                          "extra_prompt": "规则"}}) == []
        errs = rv.validate_patch({"jev": {"model": "NeoHorse-Jev-4B"}})
        assert any("jev.model" in e for e in errs)

    def test_jev_model_comes_from_env(self, tmp_path, monkeypatch):
        from seu_alert import config as cfg_mod
        (tmp_path / ".env").write_text("JEV_MODEL=group/decision\n", encoding="utf-8")
        monkeypatch.setattr(cfg_mod, "runtime_root", lambda: tmp_path)
        monkeypatch.setattr(cfg_mod, "PROJECT_ROOT", tmp_path)
        monkeypatch.delenv("JEV_MODEL", raising=False)
        assert cfg_mod.Settings.from_env(override=True).jev_model == "group/decision"


# ---------------------------------------------------------------- 复核输出强校验

class TestStrictParse:
    def test_valid_payload(self):
        rows = rv.parse_review(_verdict_json(2), 2)
        assert rows and rows[1]["cat"] == "homework" and rows[1]["urg"] == 3

    @pytest.mark.parametrize("mutate,why", [
        (lambda a: [{**r, "is_info": "0.9"} for r in a], "字符串数值"),
        (lambda a: [{**r, "urg": "3"} for r in a], "字符串 urg"),
        (lambda a: [{**r, "has_ddl": "true"} for r in a], "字符串布尔"),
        (lambda a: [{**r, "cat": "invented"} for r in a], "非法类别"),
        (lambda a: [{**r, "action": "fly"} for r in a], "非法动作"),
        (lambda a: [{**r, "index": "0"} for r in a], "字符串索引"),
        (lambda a: [{**r, "index": 5} for r in a], "越界索引"),
        (lambda a: [a[0], a[0]], "重复索引"),
        (lambda a: a[:1], "漏判"),
        (lambda a: [], "空数组"),
        (lambda a: [{**r, "is_info": 1.4} for r in a], "越界置信"),
        (lambda a: [{**r, "confidence": None} for r in a], "缺置信度"),
    ])
    def test_invalid_payloads_rejected(self, mutate, why):
        base = json.loads(_verdict_json(2))
        assert rv.parse_review(json.dumps(mutate(base), ensure_ascii=False), 2) is None, why

    def test_non_array_rejected(self):
        assert rv.parse_review('{"cat":"homework"}', 1) is None
        assert rv.parse_review("模型说这条是作业", 1) is None

    def test_cat_outside_source_whitelist_demoted(self):
        rows = rv.parse_review(_verdict_json(1), 1, allowed={"notice", "lecture"})
        assert rows[0]["cat"] == "notice"
        assert rows[0]["confidence"] < 0.9          # 降级要体现为置信度下调

    def test_chat_secondary_collapses_to_primary(self):
        rows = rv.parse_review(_verdict_json(1, cat2="chat"), 1)
        assert rows[0]["cat2"] == rows[0]["cat"]


# ---------------------------------------------------------------- JEV 协议

class TestJevProtocol:
    def test_root_questions_respect_whitelist_and_cap(self):
        cats = {c: (c, "") for c in CATS}
        q = root_questions(["is_info", "cat", "cat2", "urg", "has_ddl", "action"],
                           cats, {"homework", "notice"})
        assert set(q["cat"]["criteria"]) == {"homework", "notice"}
        assert q["is_info"]["type"] == "noul" and q["urg"]["type"] == "score"
        assert all(isinstance(q[k], dict) for k in q)
        many = root_questions([f"q{i}" for i in range(20)], cats)
        assert len(many) <= 16 and many == {}      # 未知题名全跳过

    def test_parse_answers_strict(self):
        qs = {"is_info": {"type": "noul"}, "cat": {"type": "choice",
                                                   "criteria": {"homework": "", "notice": ""}}}
        good = {"is_info": {"noul": 0.93}, "cat": {"choice": "homework", "confidence": 0.8,
                                                   "probabilities": {"homework": 0.9, "notice": 0.1}}}
        out = parse_answers({"answers": good}, qs)
        assert out["is_info"].noul == 0.93 and out["cat"].choice == "homework"
        for bad in (
            {"answers": {}},
            {"answers": {"is_info": {"noul": 1.2}, "cat": good["cat"]}},
            {"answers": {"is_info": {"noul": 0.5}, "cat": {**good["cat"], "choice": "other"}}},
            {"answers": {"is_info": {"noul": 0.5}, "cat": {**good["cat"], "probabilities": {}}}},
            {"answers": {"is_info": {"noul": "0.5"}, "cat": good["cat"]}},
        ):
            with pytest.raises(JevError):
                parse_answers(bad, qs)

    def test_state_has_preamble_and_truncation(self):
        text = "很长的通知" * 500
        state = build_state(text=text, group_name="马原群", kind="course", course="马原",
                            sender_card="王老师", role="课程老师",
                            preamble="判定倾向：宁漏勿误。", max_chars=300)
        assert state.startswith("【审核口径】判定倾向")
        assert "画像：课程群·绑定课程 马原" in state and "（课程老师）" in state
        assert state.endswith("[已截断]") and len(state) < 400

    def test_client_success_and_cache(self):
        requests: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "model": "NeoHorse-Jev-4B",
                "answers": {"is_info": {"type": "noul", "noul": 0.9}},
                "usage": {"input_tokens": 120, "output_tokens": 12}})

        client = JevClient("https://8.8.8.8", "k",
                           client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
                           allow_private=True)
        qs = {"is_info": {"type": "noul", "instructions": "实质信息？"}}

        async def run():
            first = await client.decide("state", qs)
            second = await client.decide("state", qs)     # 同 state 同题 → 缓存
            return first, second
        first, second = asyncio.run(run())
        assert first.in_tokens == 120 and second.cached is True
        assert len(requests) == 1 and requests[0]["state"] == "state"

    def test_client_retries_on_429_then_fails_with_human_text(self):
        hits = {"n": 0}

        def handler(request):
            hits["n"] += 1
            return httpx.Response(429, json={"message": "容量限流"})

        client = JevClient("https://8.8.8.8", "k",
                           client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
                           allow_private=True)
        client.sleep = _nosleep
        with pytest.raises(JevError) as ei:
            asyncio.run(client.decide("s", {"is_info": {"type": "noul"}}))
        assert hits["n"] == 3                      # 1 次 + 2 次重试
        assert "429" in str(ei.value) and "容量限流" in str(ei.value)


async def _nosleep(_seconds: float) -> None:
    return None


# ---------------------------------------------------------------- 端点安全

class TestNetguard:
    @pytest.mark.parametrize("url", [
        "http://127.0.0.1:8000/v1", "https://localhost/v1", "http://10.1.2.3/v1",
        "http://192.168.1.5/v1", "http://169.254.169.254/latest", "http://[::1]/v1",
        "ftp://8.8.8.8/v1", "file:///etc/passwd",
    ])
    def test_blocked(self, url, monkeypatch):
        monkeypatch.delenv("ALLOW_PRIVATE_MODEL_ENDPOINTS", raising=False)
        with pytest.raises(netguard.EndpointBlocked):
            asyncio.run(netguard.check_endpoint(url))

    def test_public_literal_allowed(self):
        asyncio.run(netguard.check_endpoint("https://8.8.8.8/v1"))

    def test_private_allowed_when_explicit(self, monkeypatch):
        monkeypatch.setenv("ALLOW_PRIVATE_MODEL_ENDPOINTS", "1")
        asyncio.run(netguard.check_endpoint("http://127.0.0.1:1234/v1"))

    def test_ipv4_mapped_loopback_blocked(self):
        with pytest.raises(netguard.EndpointBlocked):
            asyncio.run(netguard.check_endpoint("http://[::ffff:127.0.0.1]/v1"))


# ---------------------------------------------------------------- 截止时间

class TestDeadline:
    def _now(self):
        from datetime import datetime
        return datetime(2026, 11, 24, 10, 0, tzinfo=ex.CST)

    def test_absolute_datetime(self):
        iso, raw = ex.rule_deadline("请于12月15日(周二) 23:59 前提交至学习通", self._now())
        assert iso == "2026-12-15T23:59:00+08:00"

    def test_date_only_defaults_to_end_of_day(self):
        iso, _ = ex.rule_deadline("截止 2026-12-01", self._now())
        assert iso == "2026-12-01T23:59:00+08:00"

    def test_relative_expression_not_guessed(self):
        iso, _ = ex.rule_deadline("请于本周五前加入项目联络群", self._now())
        assert iso is None

    def test_parse_extract_rejects_fabricated_time(self):
        out = ex.parse_extract('{"deadline":"明天下午","confidence":0.9}', self._now())
        assert out["deadline"] is None and out["ok"] is True

    def test_parse_extract_accepts_iso(self):
        out = ex.parse_extract(
            '{"deadline":"2026-12-05T18:00:00+08:00","raw_expr":"12月5日18:00",'
            '"confidence":0.8,"place":"人文楼"}', self._now())
        assert out["deadline"] == "2026-12-05T18:00:00+08:00" and out["place"] == "人文楼"


# ---------------------------------------------------------------- 追踪 / 闸 / 熔断

class TestFullEndpoint:
    """ADR-040：配置里给完整接口地址，客户端不自动拼路径。"""

    def test_clients_use_url_as_is(self):
        c = ChatClient("https://8.8.8.8/v1/chat/completions", "k", "m",
                       allow_private=True)
        assert c.endpoint() == "https://8.8.8.8/v1/chat/completions"
        j = JevClient("https://8.8.8.8/v1/systemone", "k", allow_private=True)
        assert j.endpoint() == "https://8.8.8.8/v1/systemone"

    def test_no_path_is_appended(self):
        """只写主机根地址时也原样请求——不再出现 /v1/v1/... 这类拼错（ADR-040 的起因）。"""
        c = ChatClient("https://8.8.8.8", "k", "m", allow_private=True)
        j = JevClient("https://8.8.8.8", "k", allow_private=True)
        assert c.endpoint() == "https://8.8.8.8"
        assert j.endpoint() == "https://8.8.8.8"


class TestTelemetry:
    def test_gate_serializes_and_releases(self):
        async def scenario():
            tev = Telemetry()
            tev.configure_layer("jev", concurrency=1, configured=True)
            order: list[str] = []

            async def job(name: str):
                async with tev.track("jev", "root", "m"):
                    order.append(f"{name}+")
                    await asyncio.sleep(0.01)
                    order.append(f"{name}-")

            await asyncio.gather(job("a"), job("b"))
            return order, tev
        order, tev = asyncio.run(scenario())
        # 同一层并发 1：必须严格交替，不能 a+ b+ a- b-
        assert order == ["a+", "a-", "b+", "b-"], order
        snap = tev.snapshot()
        assert snap["layers"][0]["calls"] == 2 and snap["layers"][0]["ok"] == 2

    def test_unavailable_layer_raises_and_records_skip(self):
        tev = Telemetry()
        tev.configure_layer("small", configured=False)

        async def scenario():
            with pytest.raises(LayerUnavailable):
                async with tev.track("small", "review", "m"):
                    pass
        asyncio.run(scenario())
        recent = tev.snapshot()["recent"]
        assert recent and recent[0]["skipped"] is True

    def test_breaker_trips_and_resets(self):
        tev = Telemetry()
        tev.configure_breaker(2, 60)
        tev.configure_layer("big", configured=True)

        async def fail_twice():
            for _ in range(2):
                with pytest.raises(RuntimeError):
                    async with tev.track("big", "review", "m"):
                        raise RuntimeError("boom")

        asyncio.run(fail_twice())
        ok, reason = tev.allow("big")
        assert ok is False and "熔断" in reason
        tev.reset_breaker("big")
        assert tev.allow("big")[0] is True

    def test_pause_blocks_calls(self):
        tev = Telemetry()
        tev.configure_layer("small", configured=True)
        tev.set_paused("small", True)
        ok, reason = tev.allow("small")
        assert ok is False and "暂停" in reason

    def test_config_error_does_not_trip_breaker(self):
        """401/403/404/422 是配置或权限问题：要报错，但不该把层熔断（ADR-040）。"""
        tev = Telemetry()
        tev.configure_breaker(1, 60)                 # 一次瞬时失败就熔断的严苛设置
        tev.configure_layer("jev", configured=True)

        async def go():
            for _ in range(2):
                with pytest.raises(JevError):
                    async with tev.track("jev", "root", "group/decision"):
                        raise JevError(
                            'HTTP 403: {"error":{"message":"may not use group/decision"}}',
                            403)
        asyncio.run(go())
        layer = tev.layer_states()[0]
        assert layer["state"] != "breaker"
        assert tev.allow("jev")[0] is True            # 仍可随时重试
        assert layer["consecutive_failures"] == 0
        assert "may not use group/decision" in layer["config_error"]
        assert "403" in layer["last_error"]           # 服务端原话透出，便于排障

    def test_error_text_keeps_server_hint(self):
        from seu_alert.pipeline.telemetry import _err_text
        text = _err_text(JevError(
            'HTTP 403: {"error":{"message":"the key may not use this model"}}', 403))
        assert "the key may not use this model" in text


class TestModelCallSink:
    def test_sink_writes_model_calls(self, tmp_path, settings):
        async def scenario():
            conn = await store_db.connect(settings)
            await store_db.init_schema(conn)
            tev = Telemetry()
            tev.sink = queries.make_call_sink(conn)
            tev.configure_layer("jev", configured=True)
            async with tev.track("jev", "root", "NeoHorse-Jev-4B",
                                 endpoint="jev", questions=6) as rec:
                rec.in_tokens, rec.out_tokens = 100, 10
                rec.verdict = {"cat": "homework", "is_info": 0.9}
            rows = await queries.recent_model_calls(conn, 5)
            await conn.close()
            return rows
        rows = asyncio.run(scenario())
        assert len(rows) == 1
        row = rows[0]
        assert row["layer"] == "jev" and row["stage"] == "root"
        assert row["ok"] is True and row["in_tokens"] == 100
        assert row["verdict"]["cat"] == "homework"


# ---------------------------------------------------------------- 引擎编排

def _engine(tmp_path, *, jev=None, replies=None, patch=None, classifier="tree"):
    s = _settings(tmp_path, classifier=classifier)
    _write_tree(tmp_path)
    if patch:
        rv.save_review_settings(tmp_path / "config", patch)
    chat = {"small": _chat_client(replies or [], layer="small")}
    return rv.ReviewEngine(s, jev=jev or FakeJev([_answers()]), chat=chat)


class TestEngineClassify:
    def test_jev_verdict_with_branch_and_rule_deadline(self, tmp_path):
        jev = FakeJev([_answers(), {"cat2": Answer("choice", {"problem_set": 0.95}, choice="problem_set", confidence=0.95)},
                       {"channel": Answer("choice", {"chaoxing": 0.95}, choice="chaoxing", confidence=0.9)}])
        eng = _engine(tmp_path, jev=jev)
        item = asyncio.run(eng.classify(_ev(), "e1", "马原"))
        assert isinstance(item, ClassifiedEvent)
        assert item.cat == "homework" and item.urg == 2 and item.channel == "chaoxing"
        from datetime import datetime, timedelta, timezone
        cst = timezone(timedelta(hours=8))
        now = datetime.now(cst)
        expected = datetime(now.year, 12, 15, 23, 59, tzinfo=cst)
        if expected < now - timedelta(days=1):
            expected = datetime(now.year + 1, 12, 15, 23, 59, tzinfo=cst)
        assert item.deadline == expected.isoformat()
        assert item.deadline_src == "regex"
        assert "jev:root" in item.model_calls and "jev:branch" in item.model_calls
        # 分支只问属于该分支且对该类别有意义的题
        stage, questions = next((s, q) for s, q in jev.calls if s == "branch")
        assert stage == "branch" and "channel" in questions and "exam_type" not in questions

    def test_low_confidence_escalates_to_small(self, tmp_path):
        jev = FakeJev([_answers(probs={"homework": 0.5, "notice": 0.45}, is_info=0.62)])
        eng = _engine(tmp_path, jev=jev, replies=[_verdict_json(1, is_info=0.97, urg=3),
                      _secondary_json("homework", "problem_set")],
                      patch={"bias": {"escalate_on_low_conf": "small"}})
        item = asyncio.run(eng.classify(_ev(), "e2", None))
        assert item.cat == "homework" and item.is_info == 0.97   # 复核同类别 → 采纳其紧急度/信息度
        assert "small:review" in item.model_calls

    def test_invalid_llm_output_keeps_jev_and_marks_low_conf(self, tmp_path):
        jev = FakeJev([_answers(probs={"homework": 0.5, "notice": 0.45}, is_info=0.62)])
        eng = _engine(tmp_path, jev=jev,
                      replies=['{"index":0,"cat":"homework"}',
                               '{"index":0,"cat":"homework"}'],   # 两次都不合约
                      patch={"bias": {"escalate_on_low_conf": "small"}})
        item = asyncio.run(eng.classify(_ev(), "e3", None))
        assert item.cat == "homework" and item.low_conf is True
        assert "small:review" not in item.model_calls

    def test_jev_drop_returns_dropped(self, tmp_path):
        eng = _engine(tmp_path, jev=FakeJev([_answers(cat="chat", cat2="chat", is_info=0.2)]))
        res = asyncio.run(eng.classify(_ev("哈哈哈"), "e4", None))
        assert isinstance(res, rv.Dropped) and res.verdict.cat == "chat"

    def test_fallback_to_rules_on_jev_error(self, tmp_path):
        eng = _engine(tmp_path, jev=FakeJev([], error=JevError("HTTP 429: 容量限流")),
                      patch={"bias": {"fallback_on_error": "rules"}})
        item = asyncio.run(eng.classify(_ev(), "e5", "马原"))
        assert item.cat == "homework" and item.low_conf is True
        assert "stub" in item.model_calls

    def test_fallback_to_llm_when_configured(self, tmp_path):
        eng = _engine(tmp_path, jev=FakeJev([], error=JevError("boom")),
                      replies=[_verdict_json(1, cat="lecture", cat2="lecture", urg=1)],
                      patch={"bias": {"fallback_on_error": "small"}})
        item = asyncio.run(eng.classify(_ev("【讲座】唐诗"), "e6", None))
        assert item.cat == "lecture" and item.low_conf is True
        assert "small:review" in item.model_calls

    def test_scope_excluded_source_skips_models(self, tmp_path):
        jev = FakeJev([_answers(cat="notice")])
        eng = _engine(tmp_path, jev=jev,
                      patch={"bias": {"scope_mode": "exclude", "scope_sources": ["qq_group"]}})
        item = asyncio.run(eng.classify(_ev(), "e7", None))
        assert jev.calls == []                       # 不送审
        assert item.cat == "homework" and item.low_conf is True

    def test_conflict_review_keeps_jev_marks_low_conf(self, tmp_path):
        jev = FakeJev([_answers(probs={"homework": 0.5, "notice": 0.45}, is_info=0.62)])
        eng = _engine(tmp_path, jev=jev,
                      replies=[_verdict_json(1, cat="lecture", cat2="lecture", urgency=1),
                               _secondary_json("lecture", "academic_lecture")],
                      patch={"bias": {"escalate_on_low_conf": "small",
                                      "conflict": "review"}})
        item = asyncio.run(eng.classify(_ev(), "e8", None))
        assert item.cat == "homework" and item.low_conf is True
        assert "small:review" in item.model_calls

    def test_shadow_records_label_only(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)
        rv.save_review_settings(tmp_path / "config",
                                {"bias": {"shadow_rate": 1.0, "shadow_layer": "jev"}})

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            eng = rv.ReviewEngine(s, jev=FakeJev([_answers(cat="lecture")]), chat={},
                                  groups=None)
            eng.attach_conn(conn)
            item = ClassifiedEvent(event_id="s1", groups=["111"], cat="notice",
                                   cat2="notice", is_info=1.0, urg=1, action="know",
                                   has_ddl=False, raw_text="x")
            await eng.shadow_for(_ev(), item)
            row = await (await conn.execute(
                "SELECT * FROM labels WHERE source='shadow'")).fetchone()
            await conn.close()
            return row
        row = asyncio.run(scenario())
        assert row is not None and row["cat"] == "lecture" and row["prev_cat"] == "notice"


class TestEngineStatus:
    def test_status_payload_shape(self, tmp_path):
        """页面整页数据：配置、层状态、统计、样本、遥测一次给全（回归：调用统计曾是字符串索引）。"""
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            eng = rv.ReviewEngine(s, jev=FakeJev([]), chat={}, groups=None)
            eng.attach_conn(conn)
            try:
                return await eng.status(conn)
            finally:
                await conn.close()

        d = asyncio.run(scenario())
        for key in ("settings", "defaults", "models", "layers", "thresholds",
                    "stats", "telemetry", "feedback", "pending_review", "jev_ready"):
            assert key in d, key
        assert d["classifier"] == "tree"
        assert [l["layer"] for l in d["layers"]] == ["jev", "big", "small"]
        assert d["stats"]["calls_24h"] == {}
        assert d["telemetry"]["running"] is False


class TestRerunAndCorrect:
    def _seed(self, conn, event_id="e1", cat="notice", low_conf=1, lock=0):
        item = ClassifiedEvent(event_id=event_id, groups=["111"], cat=cat, cat2=cat,
                               is_info=1.0, urg=1, action="know", has_ddl=False,
                               low_conf=bool(low_conf), raw_text=NOTICE,
                               model_calls=["stub"])
        return item, lock

    def test_rerun_low_conf_writes_back(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            item, _ = self._seed(conn)
            await queries.insert_item(conn, item)
            eng = rv.ReviewEngine(s, jev=FakeJev([_answers(cat="homework")]), chat={})
            eng.attach_conn(conn)
            job = await eng.rerun(conn, mode="low_conf", limit=20, layer="jev")
            deadline = time.time() + 5
            while eng.tev.job(job) is not None and time.time() < deadline:
                await asyncio.sleep(0.01)
            row = await (await conn.execute(
                "SELECT cat,urg FROM items WHERE event_id='e1'")).fetchone()
            history = eng.tev.snapshot()["history"]
            await conn.close()
            return row, history
        row, history = asyncio.run(scenario())
        assert row["cat"] == "homework" and row["urg"] == 2
        assert history and history[0]["kind"] == "rerun" and history[0]["changed"] == 1

    def test_rerun_default_auto_writes_back(self, tmp_path):
        """默认入口省略 layer 时必须走完整 auto 编排，不能因隐式变量失败。"""
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            try:
                item, _ = self._seed(conn)
                await queries.insert_item(conn, item)
                eng = rv.ReviewEngine(s, jev=FakeJev([_answers(cat="homework")]), chat={})
                eng.attach_conn(conn)
                job = await eng.rerun(conn, mode="low_conf", limit=20)
                deadline = time.time() + 5
                while eng.tev.job(job) is not None and time.time() < deadline:
                    await asyncio.sleep(0.01)
                row = await (await conn.execute(
                    "SELECT cat,urg FROM items WHERE event_id='e1'")).fetchone()
                history = eng.tev.snapshot()["history"]
                return row, history
            finally:
                await conn.close()

        row, history = asyncio.run(scenario())
        assert row["cat"] == "homework" and row["urg"] == 2
        assert history and history[0]["status"] == "success"
        assert history[0]["done"] == 1 and history[0]["changed"] == 1
        assert history[0]["error"] is None

    def test_rerun_skips_locked_items(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            item, _ = self._seed(conn)
            await queries.insert_item(conn, item)
            await queries.set_item_review(conn, "e1", lock=True, note="已确认")
            rows = await queries.items_for_rerun(conn, "low_conf", 20)
            stats = await queries.review_stats(conn, int(time.time()))
            await conn.close()
            return rows, stats
        rows, stats = asyncio.run(scenario())
        assert rows == []
        assert stats["low_conf"] == 1
        assert stats["low_conf_unlocked"] == 0
        assert stats["low_conf_locked"] == 1

    def test_pending_review_excludes_locked_items(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            await queries.insert_item(conn, self._seed(conn, "e1", lock=0)[0])
            await queries.insert_item(conn, self._seed(conn, "e2", lock=0)[0])
            await queries.set_item_review(conn, "e1", lock=True, note="已确认")
            eng = rv.ReviewEngine(s, jev=FakeJev([]), chat={}, groups=None)
            eng.attach_conn(conn)
            status = await eng.status(conn)
            await conn.close()
            return status
        status = asyncio.run(scenario())
        assert status["stats"]["low_conf"] == 2
        assert status["stats"]["low_conf_unlocked"] == 1
        assert status["pending_review"] == 1
        assert status["pending_review_locked"] == 1

    def test_dropped_events_can_be_restored(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            ev = _ev()
            await queries.insert_event(conn, ev, "d1", "h1")
            await queries.log_filtered(conn, "d1", "jev_drop", "is_info 0.2", "x")
            cand = await queries.dropped_events_for_rerun(conn, 10)
            eng = rv.ReviewEngine(s, jev=FakeJev([_answers(cat="homework")]), chat={})
            eng.attach_conn(conn)
            job = await eng.rerun(conn, mode="dropped", limit=20, layer="jev",
                                  restore=True)
            deadline = time.time() + 5
            while eng.tev.job(job) is not None and time.time() < deadline:
                await asyncio.sleep(0.01)
            row = await (await conn.execute(
                "SELECT cat FROM items WHERE event_id='d1'")).fetchone()
            await conn.close()
            return cand, row
        cand, row = asyncio.run(scenario())
        assert len(cand) == 1 and cand[0]["event_id"] == "d1"
        assert row is not None and row["cat"] == "homework"     # 只入库，不补发推送

    def test_correct_locks_and_records_sample(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            item, _ = self._seed(conn)
            await queries.insert_item(conn, item)
            eng = rv.ReviewEngine(s, jev=FakeJev([]), chat={})
            out = await eng.correct(conn, "e1", verdict="wrong", cat="lecture",
                                    cat2="lecture", urg=2, note="其实是讲座", apply=True)
            row = await (await conn.execute(
                "SELECT cat,urg,review_lock,review_note FROM items WHERE event_id='e1'")).fetchone()
            samples = await queries.review_samples(conn, 5)
            await conn.close()
            return out, row, samples
        out, row, samples = asyncio.run(scenario())
        assert out["applied"] is True and out["feedback"]["negative"] == 1
        assert row["cat"] == "lecture" and row["urg"] == 2 and row["review_lock"] == 1
        assert row["review_note"] == "其实是讲座"
        assert samples and samples[0]["wrong"] == "notice" and samples[0]["cat"] == "lecture"

    def test_correct_confirm_keeps_values(self, tmp_path):
        s = _settings(tmp_path)
        _write_tree(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            item, _ = self._seed(conn)
            await queries.insert_item(conn, item)
            eng = rv.ReviewEngine(s, jev=FakeJev([]), chat={})
            out = await eng.correct(conn, "e1", verdict="ok")
            row = await (await conn.execute(
                "SELECT cat,review_lock FROM items WHERE event_id='e1'")).fetchone()
            await conn.close()
            return out, row
        out, row = asyncio.run(scenario())
        assert out["feedback"]["positive"] == 1 and row["cat"] == "notice"
        assert row["review_lock"] == 1


# ---------------------------------------------------------------- Runner 集成

class TestRunnerIntegration:
    def test_dropped_event_keeps_events_row_and_logs(self, tmp_path, settings, groups_cfg, subs_cfg):
        class DropAll:
            async def __call__(self, ev, event_id, course=None):
                return rv.Dropped(reason="JEV 判定闲聊", verdict=None)

        async def scenario():
            conn = await store_db.connect(settings)
            await store_db.init_schema(conn)
            runner = Runner(settings, groups_cfg, subs_cfg,
                            FileDeliverer(settings.outbox_dir), conn,
                            classifier=DropAll())
            await runner.restore_dedup()
            try:
                await runner.handle_event(_ev())
            finally:
                await conn.close()
            conn2 = await store_db.connect(settings)
            try:
                ev = await (await conn2.execute("SELECT COUNT(*) AS n FROM events")).fetchone()
                items = await (await conn2.execute("SELECT COUNT(*) AS n FROM items")).fetchone()
                logs = await (await conn2.execute(
                    "SELECT stage,reason FROM filtered_log")).fetchall()
            finally:
                await conn2.close()
            return ev["n"], items["n"], [dict(r) for r in logs], runner.stats

        ev_n, item_n, logs, stats = asyncio.run(scenario())
        assert ev_n == 1 and item_n == 0
        assert logs[0]["stage"] == "jev_drop" and "闲聊" in logs[0]["reason"]
        assert stats["dropped"] == 1 and stats["passed"] == 0

    def test_async_classifier_supported(self, tmp_path, settings, groups_cfg, subs_cfg):
        async def async_clf(ev, event_id, course=None):
            return ClassifiedEvent(event_id=event_id, groups=[ev.group_id], cat="notice",
                                   cat2="notice", is_info=1.0, urg=1, action="know",
                                   has_ddl=False, raw_text=ev.text, model_calls=["jev:root"])

        async def scenario():
            conn = await store_db.connect(settings)
            await store_db.init_schema(conn)
            runner = Runner(settings, groups_cfg, subs_cfg,
                            FileDeliverer(settings.outbox_dir), conn,
                            classifier=async_clf)
            await runner.restore_dedup()
            try:
                await runner.handle_event(_ev())
            finally:
                await conn.close()
            return runner.stats
        stats = asyncio.run(scenario())
        assert stats["passed"] == 1


# ---------------------------------------------------------------- 后台接口

class _ReviewStub:
    """最小审核上下文桩：只验证路由接线与错误包装。"""

    def review_status(self):
        return {"ok": True, "settings": rv.default_settings(), "layers": []}

    def review_live(self):
        return {"ok": True, "telemetry": {"active": [], "history": [], "recent": [],
                                          "layers": [], "running": False}}

    def review_items(self, limit=40, flt="all", q=""):
        return {"ok": True, "total": 0, "items": []}

    def review_save_settings(self, payload):
        if (payload or {}).get("boom"):
            raise ValueError("配置项非法：bias.stance")
        return {"ok": True, "settings": rv.default_settings(),
                "thresholds": {"is_info_below": 0.6, "low_conf_margin": 0.15},
                "changed": ["bias.stance"]}

    def review_control(self, payload):
        return {"ok": True, "layers": []}

    def review_test(self, payload):
        return {"ok": True, "results": [], "layer": "auto"}

    def review_rerun(self, payload):
        return {"ok": True, "job_id": "job-1"}

    def review_cancel(self, payload):
        return {"ok": True}

    def review_correct(self, payload):
        return {"ok": True, "applied": True}


class TestAdminRoutes:
    @pytest.fixture
    def client(self):
        from seu_alert.admin import create_app
        app = create_app(_ReviewStub())
        app.config["TESTING"] = True
        with app.test_client() as c:
            yield c

    def test_page_contains_review_view(self, client):
        html = client.get("/").get_data(as_text=True)
        assert 'id="view-review"' in html and 'data-view="review"' in html
        assert "AI 语义审核" in html and "rv-layer-jev" in html

    def test_status_and_live(self, client):
        d = client.get("/api/review").get_json()
        assert d["ok"] is True and d["settings"]["bias"]["stance"] == "strict"
        d = client.get("/api/review/live").get_json()
        assert d["telemetry"]["running"] is False

    def test_items_filters(self, client):
        d = client.get("/api/review/items?filter=low_conf&q=作业&limit=10").get_json()
        assert d == {"ok": True, "total": 0, "items": []}

    def test_settings_patch(self, client):
        r = client.patch("/api/review/settings", json={"settings": {"bias": {"stance": "recall"}}})
        assert r.get_json()["changed"] == ["bias.stance"]

    def test_settings_error_is_natural_language(self, client):
        r = client.patch("/api/review/settings", json={"boom": True})
        assert r.status_code == 400
        assert "bias.stance" in r.get_json()["error"]

    def test_cross_origin_write_rejected(self, client):
        r = client.post("/api/review/control",
                        json={"layer": "jev", "action": "pause"},
                        headers={"Origin": "http://evil.example"})
        assert r.status_code == 400
        assert "跨站" in r.get_json()["error"]

    def test_same_origin_write_allowed(self, client):
        r = client.post("/api/review/control",
                        json={"layer": "jev", "action": "pause"},
                        headers={"Origin": "http://localhost"})
        assert r.get_json()["ok"] is True

    def test_rerun_and_cancel(self, client):
        assert client.post("/api/review/rerun", json={"mode": "low_conf"}).get_json()["job_id"]
        assert client.post("/api/review/cancel", json={"job_id": "job-1"}).get_json()["ok"]