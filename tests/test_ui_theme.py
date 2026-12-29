"""HarmonyOS Next 后台主题的静态回归契约。"""

from __future__ import annotations

import base64
import hashlib
import re
import struct
from collections import Counter

from seu_alert.admin import _PAGE
from seu_alert.ui_brand import SEU_EMBLEM_BASE64, SEU_EMBLEM_DATA_URI, SEU_EMBLEM_SHA256


def test_theme_boots_before_styles():
    page = _PAGE
    assert page.index("matchMedia('(prefers-color-scheme: dark)')") < page.index("<style>")
    assert 'data-theme="light"' in page
    assert "color-scheme:dark" in page
    assert "color-scheme:light" in page


def test_liquid_glass_and_spring_tokens_exist():
    page = _PAGE
    for token in ("--surface:", "--glass-border:", "--glass-highlight:",
                  "--spring:cubic-bezier", "backdrop-filter:blur", "inset 0 1px 0"):
        assert token in page


def test_planet_orbit_and_view_transition_are_wired():
    page = _PAGE
    assert 'class="orbit-backdrop"' in page
    assert 'class="planet-system"' in page
    assert "document.startViewTransition" in page
    assert "view-transition-name:orbital-backdrop" in page
    assert "window.harmonyStagger(sec)" in page


def test_reduced_motion_and_mobile_navigation_exist():
    page = _PAGE
    assert "prefers-reduced-motion:reduce" in page
    assert "position:fixed;left:12px;right:12px;bottom:12px" in page
    assert "height:100dvh" in page


def test_review_page_uses_shared_theme_tokens():
    page = _PAGE
    assert "--rv-surface:var(--surface)" in page
    assert "/*--HARMONY_REVIEW_CSS--*/" not in page  # 占位符必须已替换
    assert ".rv-panel,.rv-layer,.rv-job" in page


def test_page_has_no_external_runtime_assets():
    page = _PAGE
    assert not re.search(r"<script[^>]+src=", page, re.I)
    assert not re.search(r"<link[^>]+rel=[\"']stylesheet", page, re.I)
    assert not re.search(r"<img[^>]+src=[\"']https?://", page, re.I)


def test_ui_brand_is_seu_message_hub():
    page = _PAGE
    assert "<title>SEU 消息集散 · 后台管理</title>" in page
    assert "<h1>SEU 消息集散</h1>" in page
    assert "QQ消息集散" not in page


def test_core_selectors_and_routes_remain():
    page = _PAGE
    for view in ("dashboard", "reminders", "stream", "sources",
                 "subscriptions", "review", "config"):
        assert f'id="view-{view}"' in page
        assert f'data-view="{view}"' in page
    for selector in ("rv-root", "rv-items-list", "settingsForm", "drawerNav"):
        assert f'id="{selector}"' in page


def test_dashboard_delivery_card_spans_two_columns():
    """首排 2+1+1+2：分发模式卡片必须跨两列，填满桌面六列 Bento 的剩余空间。"""
    match = re.search(
        r'<div class="panel([^"]*)">\s*'
        r'<h3><span data-icon="send"></span>分发模式</h3>',
        _PAGE,
    )
    assert match is not None
    assert "span-2" in match.group(1).split()


def test_desktop_sidebar_embeds_official_seu_emblem():
    """侧栏展示位必须内嵌官方校标原图，不改色不重绘，且不引入外链。"""
    raw = base64.b64decode(SEU_EMBLEM_BASE64, validate=True)
    assert hashlib.sha256(raw).hexdigest() == SEU_EMBLEM_SHA256
    assert SEU_EMBLEM_SHA256 == "1d314a240444f3cd4309256e8cee1a11c0d09d1333cccdd55082ad655289dec7"
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", raw[16:24]) == (578, 578)
    assert SEU_EMBLEM_DATA_URI == "data:image/png;base64," + SEU_EMBLEM_BASE64
    assert SEU_EMBLEM_DATA_URI in _PAGE
    assert 'class="drawer-brand"' in _PAGE
    assert 'class="seu-emblem"' in _PAGE
    assert 'alt="东南大学校标"' in _PAGE
    assert ".drawer-brand{" in _PAGE
    assert ".drawer-brand{display:none}" in _PAGE


def test_inline_javascript_has_no_duplicate_function_names():
    """后声明的同名函数会静默覆盖前者；配置页曾因此覆盖采集源监控表渲染器。"""
    names = re.findall(
        r"^\s*(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(",
        _PAGE,
        re.M,
    )
    duplicates = {name: count for name, count in Counter(names).items() if count > 1}
    assert duplicates == {}


def test_sources_monitor_and_config_use_separate_renderers():
    assert "function renderSourceMonitor()" in _PAGE
    assert "function renderSourceConfig(d)" in _PAGE
    monitor = _PAGE[_PAGE.index("function renderSourceMonitor()"):_PAGE.index("/* ═══ 信息流视图 ═══ */")]
    config = _PAGE[_PAGE.index("function renderSourceConfig(d)"):_PAGE.index("function renderWechat(d)")]
    assert '$("sourcesBody").innerHTML=srcs.map' in monitor
    assert '$("sSources").innerHTML=(d.sources||[]).map' in config
    assert "renderEnv(d); renderSourceConfig(d); renderWechat(d); renderJwc(d); renderLs(d);" in _PAGE
    assert "[renderDashboard,renderSourceMonitor,renderStream,renderReminders,renderSubs]" in _PAGE
