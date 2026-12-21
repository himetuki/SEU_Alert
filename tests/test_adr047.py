"""ADR-047：低置信待复核口径与重审取数一致。"""

from seu_alert.review_page import REVIEW_HTML, REVIEW_JS


def test_pending_counter_uses_unlocked_low_conf():
    assert "st.low_conf_unlocked" in REVIEW_JS
    assert "pending_review" in REVIEW_JS
    assert 'id="rv-dist-low-note"' in REVIEW_HTML


def test_empty_low_conf_explains_locked_items():
    assert "没有可重审的低置信条目" in REVIEW_JS
    assert "条已锁定，自动跳过" in REVIEW_JS
    assert "当前可重审的低置信条目已变化" in REVIEW_JS


def test_low_conf_filter_shows_locked_count():
    assert "可重审 " in REVIEW_JS
    assert "已锁定 " in REVIEW_JS
