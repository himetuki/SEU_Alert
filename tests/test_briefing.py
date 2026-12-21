"""个人简报引擎与展示测试。"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from seu_alert.config import Subscription
from seu_alert.contracts import ClassifiedEvent
from seu_alert.deliver.base import render_push
from seu_alert.pipeline.briefing import BriefingEngine

BRIEF = "高数第五章习题册已发布，截止11月15日23:59，请在学习通提交，逾期不计分。这份作业与你的作业订阅相关，建议按时完成并及时检查提交结果。"


class Client:
    def __init__(self, text=BRIEF, error=None):
        self.text = text
        self.error = error
        self.calls = []

    async def complete(self, system, user, **kwargs):
        self.calls.append((system, user, kwargs))
        if self.error:
            raise self.error
        return SimpleNamespace(text=self.text)


def item():
    return ClassifiedEvent(
        event_id="event-1", groups=["111"], cat="homework", cat2="homework",
        is_info=.9, urg=2, action="submit", has_ddl=True, course="高等数学",
        deadline="2026-11-15T23:59:00+08:00",
        raw_text="高等数学第五章习题册已发布，请于11月15日23:59前提交至学习通，逾期不计分。")


def sub(**kw):
    fields = dict(user_qq="10001", groups=("111",), cats=("homework",))
    fields.update(kw)
    return Subscription(**fields)


def test_small_success():
    async def scenario():
        small, big = Client(), Client()
        out = await BriefingEngine({"small": small, "big": big}).generate(item(), sub())
        assert out == BRIEF
        assert len(small.calls) == 1 and not big.calls
        assert small.calls[0][2] == {"stage": "brief", "ref": "event-1"}
        assert "高等数学第五章" in small.calls[0][1]
    asyncio.run(scenario())


def test_big_fallback_on_error_or_invalid():
    async def scenario():
        for failure in (RuntimeError("down"), ""):
            small = Client(error=failure) if isinstance(failure, Exception) else Client(failure)
            big = Client()
            out = await BriefingEngine({"small": small, "big": big}).generate(item(), sub())
            assert out == BRIEF
            assert len(big.calls) == 1
    asyncio.run(scenario())


def test_all_fail_empty():
    async def scenario():
        assert await BriefingEngine({"small": Client(error=RuntimeError())}).generate(item(), sub()) == ""
        assert await BriefingEngine({}).generate(item(), sub()) == ""
    asyncio.run(scenario())


def test_cache_event_user_preferences():
    async def scenario():
        small = Client()
        engine = BriefingEngine({"small": small})
        e = item()
        await engine.generate(e, sub())
        await engine.generate(e, sub())
        assert len(small.calls) == 1
        await engine.generate(e, sub(inc=("数学",)))
        await engine.generate(e, sub(user_qq="10002", groups=("111",), cats=("homework",)))
        await engine.generate(e, sub(), event_id="event-2")
        assert len(small.calls) == 4
    asyncio.run(scenario())


def test_preferences_and_fact_constraints_in_prompt():
    async def scenario():
        client = Client()
        await BriefingEngine({"small": client}).generate(item(), sub(inc=("数学建模",), exc=("讲座",)))
        _, user, _ = client.calls[0]
        assert "数学建模" in user and "讲座" in user
        assert "不得编造" in client.calls[0][0]
        assert "截止" in user and "原始消息" in user
    asyncio.run(scenario())


def test_render_push_briefing_above_raw():
    e = item()
    e.briefing = BRIEF
    text = render_push(e)
    assert "简报：" + BRIEF in text
    assert text.index("简报：") < text.index("高等数学第五章")
    assert "【作业】" in text
