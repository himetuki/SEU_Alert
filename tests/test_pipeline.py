"""ADR-049：规则/JEV → 大模型 → 小模型 → 提取 → 个人简报长流水线。"""

import asyncio
import json
from types import SimpleNamespace

from seu_alert.config import Settings
from seu_alert.contracts import RawEvent
from seu_alert.pipeline import review as rv
from seu_alert.pipeline.runner import Runner


class FakeJev:
    def __init__(self, low=True, error=None):
        self.low, self.error, self.calls = low, error, []

    @property
    def model(self):
        return "fake-jev"

    @property
    def enabled(self):
        return True

    def set_timeout(self, value):
        pass

    async def decide(self, state, questions, **kwargs):
        self.calls.append((kwargs.get("stage"), questions))
        if self.error:
            raise self.error
        if "cat" in questions:
            probs = {"homework": 0.5, "notice": 0.45} if self.low else {"homework": 0.99}
            return SimpleNamespace(answers={
                "is_info": rv.jev_mod.Answer("noul", 0.7),
                "cat": rv.jev_mod.Answer("choice", probs, choice="homework", confidence=probs["homework"]),
                "urg": rv.jev_mod.Answer("noul", 2),
                "has_ddl": rv.jev_mod.Answer("noul", 0.0),
                "action": rv.jev_mod.Answer("choice", {"submit": 0.9}, choice="submit"),
            })
        if "cat2" in questions:
            return SimpleNamespace(answers={"cat2": rv.jev_mod.Answer(
                "choice", {"problem_set": 0.99}, choice="problem_set", confidence=0.99)})
        return SimpleNamespace(answers={})


class FakeChat:
    def __init__(self, replies, error=None, stages=None):
        self.replies, self.error, self.calls = list(replies), error, []
        self.stages = list(stages or [])
        self.enabled = True
        self.model = "fake"
        self.base_url = "https://example.test/v1/chat/completions"
        self.api_key = "test"

    def set_timeout(self, value):
        pass

    async def complete(self, system, user, **kwargs):
        self.calls.append((system, user, kwargs))
        if self.error:
            raise self.error
        stage = kwargs.get("stage")
        if self.stages and stage in [s[0] for s in self.stages]:
            idx = next(i for i, s in enumerate(self.stages) if s[0] == stage)
            reply = self.stages.pop(idx)[1]
            text = reply if isinstance(reply, str) else json.dumps(reply)
            if kwargs.get("validate") is not None:
                kwargs["validate"](text)
            return SimpleNamespace(text=text, model=self.model, latency_ms=1,
                                   out_tokens=0, raw={}, trace_id="")
        text = self.replies.pop(0) if self.replies else json.dumps(
            {"index": 0, "cat": "homework", "is_info": 0.95, "urg": 2,
             "has_ddl": False, "action": "submit", "confidence": 0.95,
             "reason": "原文明确"})
        if stage == "secondary" and not self.stages:
            text = json.dumps({"index": 0, "primary": "homework", "cat2": "problem_set"})
        if kwargs.get("validate") is not None:
            kwargs["validate"](text)
        return SimpleNamespace(text=text, model=self.model, latency_ms=1,
                               in_tokens=0, out_tokens=0, raw={}, trace_id="")


def _verdict(cat="homework", confidence=0.95):
    return json.dumps({"index": 0, "cat": cat, "is_info": 0.95, "urg": 2,
                       "has_ddl": False, "action": "submit",
                       "confidence": confidence, "reason": "语义明确"}, ensure_ascii=False)


def _secondary(cat="homework"):
    ids = {"homework": "problem_set", "notice": "schedule_notice", "lecture": "academic_lecture"}
    return json.dumps({"index": 0, "primary": cat, "cat2": ids.get(cat, "problem_set")})


def _settings(tmp_path):
    return Settings(
        data_dir=tmp_path, log_dir=tmp_path / "logs", config_dir=tmp_path / "config",
        outbox_dir=tmp_path / "outbox", onebot_host="127.0.0.1", onebot_port=3001,
        onebot_token="", deliver_mode="file", classifier="tree", admin_qq="",
        jev_base_url="https://example.test/v1/systemone", jev_api_key="test",
        chat_base_url="https://example.test/v1/chat/completions", chat_api_key="test",
        chat_model="fake")


def _tree(tmp_path):
    config = tmp_path / "config"
    config.mkdir(exist_ok=True)
    (config / "tree.yml").write_text(
        "categories:\n  homework: {label: 作业}\n  notice: {label: 通知}\n  lecture: {label: 讲座}\n"
        "root:\n  questions: [is_info, cat, urg, has_ddl, action]\n"
        "secondary_categories:\n  homework:\n    - {id: problem_set, label: 习题}\n"
        "  notice:\n    - {id: schedule_notice, label: 日程}\n"
        "  lecture:\n    - {id: academic_lecture, label: 学术讲座}\n",
        encoding="utf-8")


def _event():
    return RawEvent("qq_group", "111", "课程群", "1", "同学", "m1",
                    "请提交高等数学第五章习题，截止12月15日23:59。", 1)


def test_auto_escalates_big_then_small(tmp_path):
    _tree(tmp_path)
    big = FakeChat([], stages=[("review", _verdict(cat="lecture", confidence=0.55)), ("secondary", _secondary("lecture"))])
    small = FakeChat([], stages=[("review", _verdict(cat="lecture")), ("secondary", _secondary("lecture"))])
    eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev(low=True),
                          chat={"big": big, "small": small},
                          )
    rv.save_review_settings(tmp_path / "config", {"bias": {"conflict": "llm"}})
    item = asyncio.run(eng.classify(_event(), "e1"))
    assert big.calls and small.calls
    assert "big:review" in item.model_calls and "small:review" in item.model_calls
    assert item.low_conf is True
    assert "深度分析" in big.calls[0][0]


def test_auto_stops_when_big_resolves_uncertainty(tmp_path):
    _tree(tmp_path)
    big = FakeChat([], stages=[("review", _verdict()), ("secondary", _secondary())])
    small = FakeChat([])
    eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev(low=True),
                          chat={"big": big, "small": small})
    item = asyncio.run(eng.classify(_event(), "e2"))
    assert "big:review" in item.model_calls
    assert "small:review" not in item.model_calls
    assert small.calls == []


def test_big_failure_falls_through_to_small(tmp_path):
    _tree(tmp_path)
    small = FakeChat([], stages=[("review", _verdict()), ("secondary", _secondary())])
    eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev(low=True),
                          chat={"big": FakeChat([], error=rv.ChatError("boom")),
                                "small": small})
    item = asyncio.run(eng.classify(_event(), "e3"))
    assert small.calls and "small:review" in item.model_calls


def test_jev_failure_uses_auto_deep_fallback(tmp_path):
    _tree(tmp_path)
    big = FakeChat([], stages=[("review", _verdict()), ("secondary", _secondary())])
    eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev(error=rv.JevError("boom")),
                          chat={"big": big, "small": FakeChat([])})
    item = asyncio.run(eng.classify(_event(), "e4"))
    assert "big:review" in item.model_calls and item.low_conf is True


def test_rules_only_mode_still_enters_deep_pipeline(tmp_path):
    _tree(tmp_path)
    settings = _settings(tmp_path)
    object.__setattr__(settings, "classifier", "stub")
    eng = rv.ReviewEngine(settings, jev=FakeJev(), chat={"small": FakeChat([], stages=[("review", _verdict()), ("secondary", _secondary())])})
    item = asyncio.run(eng.classify_pipeline(_event(), "e5"))
    assert item.cat == "homework" and "stub" in item.model_calls
    assert "small:review" in item.model_calls


def test_none_setting_disables_escalation(tmp_path):
    _tree(tmp_path)
    small = FakeChat([])
    eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev(low=True),
                          chat={"small": small})
    rv.save_review_settings(tmp_path / "config", {"bias": {"escalate_on_low_conf": "none"}})
    item = asyncio.run(eng.classify(_event(), "e6"))
    assert small.calls == [] and item.low_conf is True


def test_briefing_is_personalized_per_subscriber(tmp_path, monkeypatch):
    captured = []

    class Deliverer:
        async def deliver(self, user, item, kind):
            captured.append((user, getattr(item, "briefing", "")))
            return "test"

    async def briefing(item, sub):
        return f"简报-{sub.user_qq}"

    async def run():
        conn = SimpleNamespace()
        sub = SimpleNamespace(user_qq="10001", groups=("*all",), cats=("homework",),
                              inc=(), exc=(), quiet=(), digest=True, instant_min_urg=2)
        runner = Runner(_settings(tmp_path), SimpleNamespace(generic_words=()),
                        SimpleNamespace(subs={"10001": sub}), Deliverer(), conn,
                        briefing_hook=briefing)
        runner.now_fn = lambda: __import__("datetime").datetime(2026, 1, 1, 12)
        item = SimpleNamespace(event_id="e", groups=["111"], cat="homework",
                               raw_text="作业", urg=3, deadline=None)
        runner.reminder_hook = None
        monkeypatch.setattr("seu_alert.store.queries.insert_delivery",
                            lambda *a, **k: _async_none())
        await runner._deliver(item, set())
        return getattr(item, "briefing", None)

    async def _async_none():
        return None

    asyncio.run(run())
    assert captured == [("10001", "简报-10001")]
