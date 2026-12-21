"""ADR-042：两层类别目录与两阶段分类。"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from seu_alert.config import ConfigError, load_tree
from seu_alert.contracts import RawEvent
from seu_alert.pipeline import review as rv
from seu_alert.pipeline import taxonomy as tx
from seu_alert.pipeline.jev import Answer, JevResult, root_questions, secondary_questions
from seu_alert.pipeline.llm import ChatClient, ChatError, ChatValidationError
from seu_alert.store import db as store_db
from seu_alert.store import queries

TREE = """
categories:
  homework: {label: 作业, criteria: "课程作业"}
  exam: {label: 考试, criteria: "考试安排"}
  notice: {label: 通知, criteria: "正式通知"}
  chat: {label: 闲聊, criteria: "闲聊"}
thresholds: {is_info_below: 0.6, low_conf_margin: 0.15}
root:
  questions: [is_info, cat, urg, has_ddl, action]
  drop_if: {is_info_below: 0.6, cat_in: [chat]}
  state_max_chars: 1500
branches: []
extract: {fields: {}}
"""


def _write_tree(root: Path, secondary=None):
    import yaml
    raw = yaml.safe_load(TREE)
    if secondary is not None:
        raw["secondary_categories"] = secondary
    (root / "tree.yml").write_text(yaml.safe_dump(raw, allow_unicode=True,
                                                   sort_keys=False), encoding="utf-8")


def _settings(root: Path):
    return SimpleNamespace(config_dir=root, data_dir=root / "data",
                           classifier="tree")


def _catalog():
    return tx.default_catalog()


class TestCatalog:
    def test_default_sets_are_distinct(self):
        cat = _catalog()
        seen = {}
        for parent, rows in cat.secondary.items():
            ids = frozenset(c.id for c in rows)
            assert ids not in seen, f"{parent} 与 {seen.get(ids)} 集合重复"
            seen[ids] = parent
            assert 1 <= len(rows) <= 16

    def test_custom_catalog_and_limits(self, tmp_path):
        _write_tree(tmp_path, {
            "homework": [{"id": "problem_set", "label": "习题"},
                         {"id": "lab_report", "label": "实验"}],
            "exam": [{"id": "midterm", "label": "期中"}],
            "notice": [{"id": "publicity", "label": "公示"}],
            "chat": [{"id": "casual", "label": "闲聊"}],
        })
        cat = load_tree(tmp_path / "tree.yml").catalog
        assert cat.default_secondary("homework") == "problem_set"
        assert cat.normalize_secondary("homework", "homework") == "problem_set"
        assert cat.normalize_secondary("homework", "") == "problem_set"
        assert cat.normalize_secondary("homework", "midterm") is None

    def test_more_than_16_rejected(self, tmp_path):
        _write_tree(tmp_path, {
            "homework": [{"id": f"sub{i}", "label": str(i)} for i in range(17)],
            "exam": [{"id": "midterm", "label": "期中"}],
            "notice": [{"id": "publicity", "label": "公示"}],
            "chat": [{"id": "casual", "label": "闲聊"}],
        })
        with pytest.raises(ConfigError, match="16"):
            load_tree(tmp_path / "tree.yml")

    def test_duplicate_ids_rejected(self, tmp_path):
        _write_tree(tmp_path, {
            "homework": [{"id": "same", "label": "a"}, {"id": "same", "label": "b"}],
            "exam": [{"id": "midterm", "label": "期中"}],
            "notice": [{"id": "publicity", "label": "公示"}],
            "chat": [{"id": "casual", "label": "闲聊"}],
        })
        with pytest.raises(ConfigError, match="重复"):
            load_tree(tmp_path / "tree.yml")

    def test_identical_sets_across_primaries_rejected(self, tmp_path):
        same = [{"id": "general", "label": "通用"}]
        _write_tree(tmp_path, {p: same for p in ("homework", "exam", "notice", "chat")})
        with pytest.raises(ConfigError, match="完全相同"):
            load_tree(tmp_path / "tree.yml")

    def test_category_refs_validation(self):
        cat = _catalog()
        assert tx.validate_category_refs(cat, ["homework", "exam:final"]) == [
            "homework", "exam:final"]
        with pytest.raises(ConfigError, match="不属于"):
            tx.validate_category_refs(cat, ["homework:final"])

    def test_prompt_contains_hierarchy(self):
        text = tx.category_prompt(_catalog(), allowed={"homework"})
        assert "主类别 homework" in text and "次类别 problem_set" in text
        assert "主类别 exam" not in text


class FakeJev:
    enabled = True
    model = "fake"
    base_url = "https://8.8.8.8/v1/systemone"
    api_key = "k"

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def set_timeout(self, t):
        pass

    async def decide(self, state, questions, *, stage="root", **kw):
        self.calls.append((stage, questions))
        answers = self.script.pop(0) if self.script else {}
        return JevResult(answers=answers, model=self.model)


def _root_answers(cat="homework", is_info=0.9):
    return {
        "is_info": Answer("noul", {}, noul=is_info),
        "cat": Answer("choice", {cat: 0.9, "notice": 0.1}, choice=cat, confidence=0.9),
        "urg": Answer("score", {"2": 1.0}, score=2, confidence=0.8),
        "has_ddl": Answer("noul", {}, noul=0.8),
        "action": Answer("choice", {"submit": 1.0}, choice="submit", confidence=0.9),
    }


def _ev(text="高数习题册作业，11月15日截止"):
    return RawEvent("qq_group", "111", "马原群", "1", "老师", "m", text, 0)


class TestTwoStageJev:
    def test_root_then_secondary(self, tmp_path):
        _write_tree(tmp_path)
        jev = FakeJev([
            _root_answers(),
            {"cat2": Answer("choice", {"problem_set": 0.95}, choice="problem_set", confidence=0.95)},
        ])
        eng = rv.ReviewEngine(_settings(tmp_path), jev=jev, chat={})
        v = asyncio.run(eng.classify(_ev(), "e1", None))
        assert [s for s, _ in jev.calls] == ["root", "secondary"]
        assert v.cat == "homework" and v.cat2 == "problem_set"
        assert set(jev.calls[1][1]["cat2"]["criteria"]) == {
            "problem_set", "lab_report", "course_paper"}
        assert "cat2" not in jev.calls[0][1]

    def test_drop_skips_secondary(self, tmp_path):
        _write_tree(tmp_path)
        jev = FakeJev([_root_answers(cat="chat", is_info=0.2)])
        eng = rv.ReviewEngine(_settings(tmp_path), jev=jev, chat={})
        result = asyncio.run(eng.classify(_ev(), "e2", None))
        assert isinstance(result, rv.Dropped)
        assert len(jev.calls) == 1

    def test_invalid_secondary_uses_default(self, tmp_path):
        _write_tree(tmp_path)
        jev = FakeJev([_root_answers(), {}])
        eng = rv.ReviewEngine(_settings(tmp_path), jev=jev, chat={})
        v = asyncio.run(eng.classify(_ev(), "e3", None))
        assert v.cat2 == "problem_set" and v.low_conf is True

    def test_secondary_options_capped(self):
        with pytest.raises(rv.JevError, match="16"):
            secondary_questions("homework", {f"s{i}": "" for i in range(17)})


class FakeChat:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.enabled = True
        self.model = "m"

    def set_timeout(self, t):
        pass

    async def complete(self, system, user, *, validate=None, **kw):
        self.calls.append(json.loads(user))
        text = self.replies.pop(0)
        if validate:
            validate(text)
        return SimpleNamespace(text=text)


def _primary_json(cat="homework"):
    return json.dumps([{"index": 0, "cat": cat, "is_info": 0.9, "urg": 2,
                        "has_ddl": True, "action": "submit",
                        "confidence": 0.9, "reason": "作业"}], ensure_ascii=False)


def _secondary_json(parent, child):
    return json.dumps([{"index": 0, "primary": parent, "cat2": child}],
                      ensure_ascii=False)


class TestTwoStageLlm:
    def test_two_calls_and_membership(self, tmp_path):
        _write_tree(tmp_path)
        chat = FakeChat([_primary_json(), _secondary_json("homework", "problem_set")])
        eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev([]), chat={"small": chat})
        rows = asyncio.run(eng.llm_review([{"text": "高数作业"}], eng.cfg(), "small"))
        assert len(chat.calls) == 2 and rows[0]["cat2"] == "problem_set"

    def test_wrong_parent_secondary_rejected(self, tmp_path):
        _write_tree(tmp_path)
        chat = FakeChat([_primary_json(), _secondary_json("exam", "final"),
                         _secondary_json("exam", "final")])
        eng = rv.ReviewEngine(_settings(tmp_path), jev=FakeJev([]), chat={"small": chat})
        rows = asyncio.run(eng.llm_review([{"text": "高数作业"}], eng.cfg(), "small"))
        # 次类失败 → 默认次类 + 低置信，主类仍有效
        assert rows[0]["cat"] == "homework" and rows[0]["cat2"] == "problem_set"
        assert rows[0].get("primary_only") is True


class TestHistoryCompat:
    def test_old_cat2_primary_normalized_on_read(self, tmp_path):
        _write_tree(tmp_path)
        s = _settings(tmp_path)

        async def scenario():
            conn = await store_db.connect(s)
            await store_db.init_schema(conn)
            from seu_alert.contracts import ClassifiedEvent
            await queries.insert_item(conn, ClassifiedEvent(
                event_id="old", groups=["111"], cat="homework", cat2="homework",
                is_info=1, urg=2, action="submit", has_ddl=False, raw_text="旧数据"))
            row = (await queries.review_item_rows(conn))[0][0]
            await conn.close()
            return row
        row = asyncio.run(scenario())
        # 查询层保留原值，由展示层按目录归一（admin_review 已接）
        assert row["cat2"] == "homework"

    def test_matcher_uses_primary_only(self):
        from seu_alert.pipeline.matcher import match
        from seu_alert.config import Subscription
        from seu_alert.contracts import ClassifiedEvent
        from datetime import datetime
        item = ClassifiedEvent(event_id="e", groups=["111"], cat="notice", cat2="homework",
                               is_info=1, urg=1, action="know", has_ddl=False, raw_text="x")
        sub = Subscription("u", ("111",), ("homework",))
        assert match(sub, item, datetime.now()) is None
