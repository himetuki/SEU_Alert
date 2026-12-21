"""ADR-041：语义校验失败不得记成功；执行流水状态与计数必须如实。"""

from __future__ import annotations

import asyncio
import json
import time

import httpx
import pytest

from seu_alert.contracts import RawEvent
from seu_alert.pipeline import review as rv
from seu_alert.pipeline.jev import Answer, JevResult
from seu_alert.pipeline.llm import (ChatClient, ChatError, ChatValidationError)
from seu_alert.pipeline.telemetry import Telemetry
from seu_alert.store import db as store_db
from seu_alert.store import queries

TREE = """
categories:
  homework: {label: 作业, criteria: "课程作业"}
  notice: {label: 通知, criteria: "正式通知"}
  chat: {label: 闲聊, criteria: "闲聊"}
thresholds: {is_info_below: 0.6, low_conf_margin: 0.15}
root:
  questions: [is_info, cat, cat2, urg, has_ddl, action]
  drop_if: {is_info_below: 0.6, cat_in: [chat]}
  state_max_chars: 1500
extract: {fields: {}}
"""


def _verdict(action="know", **kw):
    row = {"index": 0, "cat": "notice", "cat2": "notice", "is_info": 0.9,
           "urg": 1, "has_ddl": False, "action": action,
           "confidence": 0.8, "reason": "仅需知晓"}
    row.update(kw)
    return json.dumps([row], ensure_ascii=False)


def _batch(action="read", n=3):
    rows = []
    for i in range(n):
        row = json.loads(_verdict(action))[0]
        row["index"] = i
        rows.append(row)
    return json.dumps(rows, ensure_ascii=False)


def _chat(replies, tev=None):
    box = {"replies": list(replies)}

    def handler(request):
        if not box["replies"]:
            return httpx.Response(500, text="脚本耗尽")
        text = box["replies"].pop(0)
        if isinstance(text, httpx.Response):
            return text
        return httpx.Response(200, json={
            "choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}})

    return ChatClient("https://8.8.8.8/v1/chat/completions", "k", "m",
                      layer="small", client=httpx.AsyncClient(
                          transport=httpx.MockTransport(handler)),
                      allow_private=True, telemetry=tev)


class TestActionAliases:
    @pytest.mark.parametrize("raw,expected", [
        ("none", "know"), ("read", "know"), ("view", "know"),
        ("acknowledge", "know"), ("no_action", "know"),
        ("apply", "submit"), ("fill_form", "submit"), ("fill_in", "submit"),
        ("complete_form", "submit"), ("submit_materials", "submit"),
        ("submit_documents", "submit"),
        ("submit_material", "submit"), ("register", "signup"),
        ("participate", "attend"), ("join", "attend"),
        ("submit", "submit"), ("signup", "signup"),
        ("attend", "attend"), ("know", "know"),
    ])
    def test_known_actions_normalized(self, raw, expected):
        parsed = rv.parse_review(_verdict(raw), 1)
        assert parsed is not None and parsed[0]["action"] == expected

    def test_empty_secondary_category_means_same_as_primary(self):
        parsed = rv.parse_review(_verdict(cat2=""), 1)
        assert parsed and parsed[0]["cat2"] == parsed[0]["cat"] == "notice"

    def test_unknown_action_still_rejected(self):
        assert rv.parse_review(_verdict("dance"), 1) is None

    def test_real_model_responses_with_none_read_view(self):
        """复现真实失败响应里的动作词：它们此前导致整批被拒。"""
        arr = []
        for i, action in enumerate(("none", "read", "view")):
            row = json.loads(_verdict(action))[0]
            row["index"] = i
            arr.append(row)
        parsed = rv.parse_review(json.dumps(arr, ensure_ascii=False), 3)
        assert parsed and all(p["action"] == "know" for p in parsed)


class TestValidationInsideTrack:
    def test_invalid_business_output_is_failed_not_success(self):
        tev = Telemetry()
        tev.configure_layer("small", configured=True)
        client = _chat([_verdict(action="dance")], tev)

        def validate(text):
            parsed = rv.parse_review(text, 1)
            if parsed is None:
                raise ChatValidationError("动作非法")
            return {"cat": parsed[0]["cat"]}

        async def run():
            with pytest.raises(ChatValidationError):
                await client.complete("s", "u", validate=validate)
        asyncio.run(run())
        snap = tev.snapshot()
        rec = snap["recent"][0]
        assert rec["ok"] is False
        assert "动作非法" in rec["err"]
        assert snap["layers"][2]["fail"] == 1 and snap["layers"][2]["ok"] == 0

    def test_validation_error_does_not_trip_breaker(self):
        tev = Telemetry()
        tev.configure_breaker(1, 60)
        tev.configure_layer("small", configured=True)
        client = _chat([_verdict("dance"), _verdict("dance")], tev)

        def validate(text):
            raise ChatValidationError("契约不通过")

        async def run():
            for _ in range(2):
                with pytest.raises(ChatValidationError):
                    await client.complete("s", "u", validate=validate)
        asyncio.run(run())
        assert tev.allow("small")[0] is True
        assert tev.layer_states()[2]["consecutive_failures"] == 0

    def test_http_500_is_still_failed(self):
        tev = Telemetry()
        tev.configure_layer("small", configured=True)
        client = _chat([httpx.Response(500, text="boom")], tev)
        client.retries = 0
        with pytest.raises(ChatError):
            asyncio.run(client.complete("s", "u"))
        assert tev.snapshot()["recent"][0]["ok"] is False

    def test_validation_success_is_success(self):
        tev = Telemetry()
        tev.configure_layer("small", configured=True)
        client = _chat([_verdict()], tev)

        def validate(text):
            assert rv.parse_review(text, 1)
            return {"cat": "notice"}

        asyncio.run(client.complete("s", "u", validate=validate))
        rec = tev.snapshot()["recent"][0]
        assert rec["ok"] is True and rec["in_tokens"] == 10


class TestErrorDetail:
    def test_bad_action_explained(self):
        msg = rv.review_error_detail(_verdict("view_else"), 1, None)
        assert "view_else" in msg and "动作" in msg

    def test_count_mismatch_explained(self):
        assert "应为 2 条" in rv.review_error_detail(_verdict(), 2, None)

    def test_non_json_explained(self):
        assert "JSON 数组" in rv.review_error_detail("无法返回", 1, None)


class FakeJev:
    enabled = True
    model = "m"
    base_url = "https://8.8.8.8"
    api_key = "k"

    def set_timeout(self, t):
        pass

    async def decide(self, state, questions, **kw):
        raise AssertionError("本轮重审不用 JEV")


def _settings(tmp_path):
    from types import SimpleNamespace
    return SimpleNamespace(config_dir=tmp_path, data_dir=tmp_path / "data")


class TestRerunStatus:
    def _seed(self, settings):
        async def setup():
            conn = await store_db.connect(settings)
            await store_db.init_schema(conn)
            for i in range(3):
                from seu_alert.contracts import ClassifiedEvent
                item = ClassifiedEvent(
                    event_id=f"e{i}", groups=["111"], cat="notice", cat2="notice",
                    is_info=1.0, urg=1, action="know", has_ddl=False,
                    low_conf=True, raw_text=f"通知 {i}")
                await queries.insert_item(conn, item)
            return conn
        return asyncio.run(setup())

    def test_failed_batch_marks_job_failed_and_error(self, tmp_path):
        settings = _settings(tmp_path)
        (tmp_path / "tree.yml").write_text(TREE, encoding="utf-8")
        conn = self._seed(settings)
        eng = rv.ReviewEngine(settings, jev=FakeJev(), chat={
            "small": _chat([_batch("dance"), _batch("dance"), _batch("dance")])})
        eng.attach_conn(conn)

        async def run():
            job = await eng.rerun(conn, mode="low_conf", limit=20, layer="small")
            deadline = time.time() + 5
            while eng.tev.job(job) is not None and time.time() < deadline:
                await asyncio.sleep(0.01)
            return eng.tev.snapshot()["history"][0]
        record = asyncio.run(run())
        asyncio.run(conn.close())
        assert record["done"] == 3 and record["failed"] == 3
        assert record["succeeded"] == 0 and record["status"] == "failed"
        assert record["error"] and "3 条" in record["error"]
        assert record["duration_ms"] > 0              # 不能是 epoch 混算导致的 0

    def test_valid_batch_marks_success(self, tmp_path):
        settings = _settings(tmp_path)
        (tmp_path / "tree.yml").write_text(TREE, encoding="utf-8")
        conn = self._seed(settings)
        eng = rv.ReviewEngine(settings, jev=FakeJev(), chat={
            "small": _chat([_batch("read")])})
        eng.attach_conn(conn)

        async def run():
            job = await eng.rerun(conn, mode="low_conf", limit=20, layer="small")
            deadline = time.time() + 5
            while eng.tev.job(job) is not None and time.time() < deadline:
                await asyncio.sleep(0.01)
            return eng.tev.snapshot()["history"][0]
        record = asyncio.run(run())
        asyncio.run(conn.close())
        assert record["failed"] == 0 and record["succeeded"] == 3
        assert record["status"] == "success" and record["error"] is None

    def test_job_duration_uses_monotonic_clock(self):
        tev = Telemetry()
        job = tev.start_job("rerun", "t", "small", "recent", 0)
        time.sleep(0.02)
        tev.finish_job(job)
        rec = tev.snapshot()["history"][0]
        assert 10 <= rec["duration_ms"] < 1000

    def test_empty_job_is_not_success(self):
        tev = Telemetry()
        job = tev.start_job("rerun", "t", "small", "low_conf", 0)
        tev.finish_job(job)
        assert tev.snapshot()["history"][0]["status"] == "empty"

    def test_partial_job_status(self):
        tev = Telemetry()
        job = tev.start_job("rerun", "t", "small", "low_conf", 3)
        tev.progress(job, done=3, failed=1)
        tev.finish_job(job, error="1 条失败")
        rec = tev.snapshot()["history"][0]
        assert rec["status"] == "partial" and rec["succeeded"] == 2
