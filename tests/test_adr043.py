"""ADR-043：执行监控诊断、失败原因留存与就地纠偏。"""

from seu_alert.pipeline.telemetry import Telemetry
from seu_alert.review_page import REVIEW_HTML, REVIEW_JS


def test_partial_job_keeps_specific_failure_reason():
    tev = Telemetry()
    job = tev.start_job("rerun", "t", "small", "low_conf", 3)
    tev.progress(job, done=3, failed=1,
                 events=[{"title": "样本", "reason": "HTTP 404 接口不存在"}])
    assert tev.job(job).last_error == "HTTP 404 接口不存在"
    assert tev.job(job).to_dict()["last_error"] == "HTTP 404 接口不存在"
    tev.finish_job(job)
    rec = tev.snapshot()["history"][0]
    assert rec["status"] == "partial"
    assert rec["error"] == "HTTP 404 接口不存在"


def test_monitor_explains_warnings_and_failures():
    assert 'id="rv-health"' in REVIEW_HTML
    assert "活动期 400ms 刷新 · 空闲 4s" in REVIEW_HTML
    for text in ("为什么警告：", "失败原因：", "如何修复：", "无待审条目"):
        assert text in REVIEW_JS
    assert "var d = rvDiagnosis(c.err)" in REVIEW_JS
    assert "rvEsc(d.fix)" in REVIEW_JS


def test_inline_correction_scrolls_its_content_container():
    assert 'data-correct-panel' in REVIEW_JS
    assert 'id="rv-correct"' not in REVIEW_HTML
    assert "row.closest('.content')" in REVIEW_JS
    assert "container.scrollTop = Math.max(0, container.scrollTop + topDelta)" in REVIEW_JS
    assert "first.focus({ preventScroll: true })" in REVIEW_JS
    assert "function rvOpenCorrect" in REVIEW_JS


def test_inline_correction_controls_are_scoped_to_row():
    assert "var el = row.querySelector('[data-correct-' + name + ']')" in REVIEW_JS
    assert "rvRebuildCorrectSecondary(selected, root)" in REVIEW_JS
    assert "document.querySelectorAll('#rv-items-list [data-correct-panel]')" in REVIEW_JS
