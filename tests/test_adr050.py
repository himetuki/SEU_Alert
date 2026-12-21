"""ADR-050：真实大模型批次输出的归一、选数组与逐条抢救。"""

import json

import pytest

from seu_alert.pipeline import review as rv


def _row(index=0, **changes):
    row = {"index": index, "cat": "notice", "is_info": 0.95, "urg": 1,
           "has_ddl": True, "action": "know", "confidence": 0.9,
           "reason": "原文明确"}
    row.update(changes)
    return row


@pytest.mark.parametrize("action,expected", [
    ("check", "know"), ("review", "know"), ("prepare", "attend"),
])
def test_new_real_action_aliases(action, expected):
    parsed = rv.parse_review(json.dumps([_row(action=action)]), 1,
                             require_secondary=False)
    assert parsed and parsed[0]["action"] == expected


def test_echoed_input_array_is_not_selected():
    text = json.dumps([_row()]) + "\n" + json.dumps([
        {"index": 0, "source": "web_crawl", "group": "学院", "text": "原文"}])
    parsed = rv.parse_review(text, 1, require_secondary=False)
    assert parsed and parsed[0]["cat"] == "notice"


def test_markdown_wrapped_batch_is_accepted():
    text = "```json\n" + json.dumps([_row(i, action="check") for i in range(6)]) + "\n```"
    parsed = rv.parse_review(text, 6, require_secondary=False)
    assert len(parsed) == 6 and all(r["action"] == "know" for r in parsed)


def test_partial_batch_keeps_valid_items():
    rows = [_row(0, action="check"), _row(1, action="review"),
            _row(2, action="prepare"), _row(3, action=None),
            _row(4, action="submit"), _row(5, action="acknowledge")]
    parsed = rv.parse_review(json.dumps(rows), 6, require_secondary=False, partial=True)
    assert parsed is not None
    assert [r is not None for r in parsed] == [True, True, True, False, True, True]
    assert rv.parse_review(json.dumps(rows), 6, require_secondary=False) is None


def test_missing_urg_does_not_poison_other_rows():
    rows = [_row(0), _row(1), _row(2), _row(3)]
    del rows[1]["urg"]
    parsed = rv.parse_review(json.dumps(rows), 4, require_secondary=False, partial=True)
    assert parsed[0] and parsed[1] is None and parsed[2] and parsed[3]


def test_first_stage_does_not_require_cat2():
    parsed = rv.parse_review(json.dumps([_row()]), 1, require_secondary=False)
    assert parsed and parsed[0]["cat"] == "notice"


def test_error_detail_reports_missing_urg_without_false_cat2():
    row = _row()
    del row["urg"]
    message = rv.review_error_detail(json.dumps([row]), 1, None,
                                     require_secondary=False)
    assert "urg" in message and "次类别" not in message
