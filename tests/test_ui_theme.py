"""HarmonyOS Next 后台主题的静态回归契约。"""

from __future__ import annotations

import re

from seu_alert.admin import _PAGE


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
