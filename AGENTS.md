# SEU_Alert 工程约定

## 内联前端改动

- `src/seu_alert/admin.py` 的 `_PAGE_TEMPLATE` 与 `review_page.py` 最终拼成同一张页面，多个 `<script>` 共享全局名称。新增或重命名顶层函数前先搜索全页；**禁止同名函数声明**，后声明的会静默覆盖先声明的。`tests/test_ui_theme.py` 的 `test_inline_javascript_has_no_duplicate_function_names` 是硬门禁，不得删除或放宽。
- 采集源监控表 `renderSourceMonitor` 与配置页源编辑器 `renderSourceConfig` 是不同职责，不得合并或改回同名；`test_sources_monitor_and_config_use_separate_renderers` 锁定调用关系。
- 修改界面后运行完整测试：`.venv\Scripts\python.exe -m pytest -q`（CI 同样运行 `python -m pytest -q`）。仅静态测试通过不等于界面可用：涉及页面渲染时还须打开真实页面，确认目标行确实出现、浏览器无 JavaScript 异常、刷新与相关编辑功能无回归。
- 截图与文档交付必须来自修复后的源码重拍；不要手改导出位图，也不要删除用户的 `.annot.json` / `.annotated.png` 留档。
