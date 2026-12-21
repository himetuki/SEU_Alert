"""配置页折叠面板与动态主类别编辑器。"""

import re
import subprocess

from seu_alert.admin import _PAGE


def _page():
    return _PAGE


def test_config_sections_are_details_without_open():
    page = _page()
    sections = re.findall(r'<details class="cfg-section"[^>]*>', page)
    assert len(sections) >= 11
    assert all("open" not in section for section in sections)
    assert 'onclick="setConfigSections(true)"' in page
    assert 'onclick="setConfigSections(false)"' in page


def test_config_sections_have_stable_persistence_keys():
    page = _page()
    for key in ("sources", "wechat", "jwc", "lecture-site", "labor", "lectures",
                "push-test", "groups", "colleges", "tree", "classification"):
        assert f'data-config-section="{key}"' in page


def test_config_section_state_uses_local_storage():
    page = _page()
    assert 'const CONFIG_SECTION_STORAGE="seu_alert-config-sections-v1"' in page
    assert "localStorage.getItem(CONFIG_SECTION_STORAGE)" in page
    assert "localStorage.setItem(CONFIG_SECTION_STORAGE" in page
    assert "function restoreConfigSections()" in page
    assert "el.open=state[key]===true" in page
    assert "rememberConfigSection(key,el.open)" in page


def test_add_primary_category_updates_related_controls():
    page = _page()
    assert 'data-testid="add-primary-category"' in page
    assert "function addPrimaryCategory()" in page
    assert "function syncAddedCategoryUI(id)" in page
    assert "主类别最多 16 个" in page
    assert "sTreeCategories" in page


def test_config_javascript_syntax(tmp_path):
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", _page(), re.S)
    assert len(scripts) >= 3
    for index, script in enumerate(scripts):
        path = tmp_path / f"inline-{index}.js"
        path.write_text(script, encoding="utf-8")
        result = subprocess.run(["node", "--check", str(path)], text=True,
                                capture_output=True, timeout=30)
        assert result.returncode == 0, f"script #{index}: {result.stderr}"
