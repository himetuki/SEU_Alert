"""控制台全量配置：.env 表单 + YAML 结构化字段 + 高级 YAML 编辑器。

返回给前端一份 schema（分组/控件/选项/范围）+ 当前值；保存时先全量校验，
再按文件的原子写落盘。复杂文件（groups/colleges/tree/classification）走
高级 YAML 编辑器，保存前必须能被 yaml.safe_load 解析。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import yaml

from . import settings_io
from .credentials import is_placeholder_api_key

# ---------------------------------------------------------------- env schema

ENV_SCHEMA: list[dict] = [
    # 运行
    {"key": "DELIVER_MODE", "section": "运行", "label": "分发方式", "type": "multi",
     "options": [["file", "文件落盘"], ["pushplus", "PushPlus"], ["qq", "QQ 私聊"]],
     "help": "可多选，至少一个"},
    {"key": "CLASSIFIER", "section": "运行", "label": "分类器", "type": "radio",
     "options": [["stub", "本地规则树"], ["tree", "JEV 分类树"]]},
    {"key": "ADMIN_QQ", "section": "运行", "label": "管理员 QQ", "type": "text",
     "help": "告警/复核接收人，可留空"},
    # OneBot
    {"key": "ONEBOT_REVERSE_HOST", "section": "OneBot", "label": "反向 WS 监听地址",
     "type": "text", "default": "127.0.0.1"},
    {"key": "ONEBOT_REVERSE_PORT", "section": "OneBot", "label": "反向 WS 端口",
     "type": "number", "min": 1, "max": 65535, "default": 3001},
    {"key": "ONEBOT_TOKEN", "section": "OneBot", "label": "OneBot Token",
     "type": "password", "secret": True},
    # 目录
    {"key": "DATA_DIR", "section": "目录", "label": "数据目录", "type": "text",
     "default": "./data"},
    {"key": "LOG_DIR", "section": "目录", "label": "日志目录", "type": "text",
     "default": "./data/logs"},
    {"key": "CONFIG_DIR", "section": "目录", "label": "配置目录", "type": "text",
     "default": "./config"},
    {"key": "OUTBOX_DIR", "section": "目录", "label": "分发输出目录", "type": "text",
     "default": "./data/outbox"},
    # 模型
    {"key": "JEV_BASE_URL", "section": "模型", "label": "JEV 接口地址（完整）", "type": "url",
     "help": "完整地址，如 https://host/v1/systemone；客户端不会自动补路径"},
    {"key": "JEV_API_KEY", "section": "模型", "label": "JEV API Key", "type": "password",
     "secret": True},
    {"key": "JEV_MODEL", "section": "模型", "label": "JEV 模型 ID", "type": "text",
     "default": "NeoHorse-Jev-4B",
     "help": "JEV 请求体里的 model，如 NeoHorse-Jev-4B；改完保存会自动重启后台生效"},
    {"key": "CHAT_BASE_URL", "section": "模型", "label": "对话模型接口地址（完整）", "type": "url",
     "help": "完整地址，如 https://host/v1/chat/completions；客户端不会自动补路径"},
    {"key": "CHAT_API_KEY", "section": "模型", "label": "对话模型 API Key", "type": "password",
     "secret": True},
    {"key": "CHAT_MODEL", "section": "模型", "label": "对话模型名", "type": "text"},
    {"key": "ALLOW_PRIVATE_MODEL_ENDPOINTS", "section": "模型", "label": "允许内网 / 本机模型端点",
     "type": "radio", "options": [["0", "禁止（默认）"], ["1", "允许"]],
     "help": "默认拒绝 localhost / 环回 / 私有 / 保留地址的模型端点；只有用本地模型时才允许"},
    # 投稿提取栈
    {"key": "SUBMIT_EXTRACT_CHAIN", "section": "投稿提取", "label": "提取链", "type": "multi",
     "options": [["vision", "视觉模型"], ["big", "大模型"], ["small", "小模型"]],
     "help": "按勾选顺序启用"},
    {"key": "VISION_BASE_URL", "section": "投稿提取", "label": "视觉接口地址（完整）", "type": "url",
     "help": "完整地址，如 …/v1/chat/completions"},
    {"key": "VISION_API_KEY", "section": "投稿提取", "label": "视觉 API Key",
     "type": "password", "secret": True},
    {"key": "VISION_MODEL", "section": "投稿提取", "label": "视觉模型名", "type": "text"},
    {"key": "BIG_BASE_URL", "section": "投稿提取", "label": "大模型接口地址（完整）", "type": "url",
     "help": "完整地址，如 …/v1/chat/completions"},
    {"key": "BIG_API_KEY", "section": "投稿提取", "label": "大模型 API Key",
     "type": "password", "secret": True},
    {"key": "BIG_MODEL", "section": "投稿提取", "label": "大模型名", "type": "text"},
    {"key": "SMALL_BASE_URL", "section": "投稿提取", "label": "小模型接口地址（完整）", "type": "url",
     "help": "完整地址，如 …/v1/chat/completions"},
    {"key": "SMALL_API_KEY", "section": "投稿提取", "label": "小模型 API Key",
     "type": "password", "secret": True},
    {"key": "SMALL_MODEL", "section": "投稿提取", "label": "小模型名", "type": "text",
     "default": "neohorse-1-9b"},
    # OCR
    {"key": "OCR_PROVIDER", "section": "OCR", "label": "OCR 提供方", "type": "radio",
     "options": [["none", "不用"], ["http", "通用 HTTP"], ["xunfei", "讯飞"]]},
    {"key": "OCR_BASE_URL", "section": "OCR", "label": "OCR 端点", "type": "url"},
    {"key": "OCR_API_KEY", "section": "OCR", "label": "OCR API Key", "type": "password",
     "secret": True},
    {"key": "OCR_API_SECRET", "section": "OCR", "label": "OCR APISecret",
     "type": "password", "secret": True},
    {"key": "OCR_ENGINE_ID", "section": "OCR", "label": "OCR 引擎 ID", "type": "text",
     "default": "sf8e6aca1"},
    # 推送
    {"key": "PUSHPLUS_TOKEN", "section": "PushPlus", "label": "Token",
     "type": "password", "secret": True},
    {"key": "PUSHPLUS_TOPIC", "section": "PushPlus", "label": "群组主题", "type": "text"},
    # 提醒
    {"key": "REMINDER_OFFSETS", "section": "临期提醒", "label": "提前提醒",
     "type": "offsets", "help": "两轮，单位小时（1–168）"},
    {"key": "REMINDER_INTERVAL", "section": "临期提醒", "label": "扫描间隔",
     "type": "slider", "min": 15, "max": 600, "step": 5, "unit": "秒", "default": 60},
    # 讲座会话
    {"key": "SEU_LECTURE_USERNAME", "section": "讲座会话", "label": "一卡通号",
     "type": "text"},
    {"key": "SEU_LECTURE_PASSWORD", "section": "讲座会话", "label": "统一认证密码",
     "type": "password", "secret": True},
    {"key": "SEU_LECTURE_COOKIES", "section": "讲座会话", "label": "Cookie",
     "type": "password", "secret": True},
    # 劳动教育
    {"key": "LABOR_USERNAME", "section": "劳动教育", "label": "一卡通号", "type": "text"},
    {"key": "LABOR_PASSWORD", "section": "劳动教育", "label": "统一认证密码",
     "type": "password", "secret": True},
    {"key": "LABOR_COOKIES", "section": "劳动教育", "label": "Cookie",
     "type": "password", "secret": True},
    {"key": "LABOR_COOKIE_FILE", "section": "劳动教育", "label": "Cookie 文件路径",
     "type": "text"},
]

_KNOWN = {item["key"] for item in ENV_SCHEMA}
_SECRET_RE = re.compile(r"TOKEN|SECRET|PASSWORD|COOKIES|API_KEY", re.I)

RAW_FILES = ("groups.yml", "colleges.yml", "tree.yml", "classification.yml")

CATS = ("homework", "exam", "competition", "research", "exchange",
        "lecture", "task", "notice", "chat")
MAX_CATEGORIES = 16
_CATEGORY_ID_RE = re.compile(r"[a-z][a-z0-9_]{0,47}")
KINDS = ("course", "grade", "cadre", "class", "program", "club", "web", "other")
SCOPES = ("course", "grade", "class", "school")
ACTIONS = ("submit", "signup", "attend", "know")
FILTER_MODES = ("off", "whitelist", "blacklist")


def _split(value: str) -> list[str]:
    return [x.strip() for x in str(value or "").split(",") if x.strip()]


def _int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _cats(value, allowed=None) -> list[str]:
    valid = set(allowed) if allowed is not None else set(CATS)
    return [str(x) for x in (value or []) if str(x) in valid]


def _category_set(raw: dict, fallback: Iterable[str] = CATS) -> tuple[str, ...]:
    """主类集合：优先使用本次 payload 的目录，否则沿用文件中的现有目录。"""
    cats = raw.get("categories")
    if cats is None:
        return tuple(fallback)
    if not isinstance(cats, dict) or not cats:
        raise ValueError("JEV 主类别必须是非空映射")
    out = []
    for cat in cats:
        cat = str(cat)
        if not _CATEGORY_ID_RE.fullmatch(cat):
            raise ValueError(f"主类别 ID 非法：{cat!r}（需为小写字母开头的字母/数字/下划线 ID）")
        if cat in out:
            raise ValueError(f"主类别 ID 重复：{cat}")
        out.append(cat)
    if len(out) > MAX_CATEGORIES:
        raise ValueError(f"JEV 主类别最多 {MAX_CATEGORIES} 个")
    return tuple(out)


def _validate_primary(ref, allowed, field: str) -> str:
    parent = str(ref).split(":", 1)[0]
    if parent not in allowed:
        raise ValueError(f"{field}含未知类别：{parent}")
    return str(ref)


def _norm_groups(raw: dict) -> dict:
    groups = []
    for gid, g in (raw.get("groups") or {}).items():
        if not isinstance(g, dict):
            continue
        sf = g.get("sender_filter") or {}
        roles = g.get("roles") or {}
        groups.append({
            "id": str(gid),
            "name": str(g.get("name") or ""),
            "kind": str(g.get("kind") or "other"),
            "course": str(g.get("course") or ""),
            "scope": str(g.get("scope") or "school"),
            "prefilter": [str(x) for x in (g.get("prefilter") or [])],
            "default_cats": [str(x) for x in (g.get("default_cats") or [])],
            "roles": [{"user_id": str(k), "role": str(v.get("role") or ""),
                       "note": str(v.get("note") or "")}
                      for k, v in roles.items() if isinstance(v, dict)],
            "filter_mode": str(sf.get("mode") or "off"),
            "whitelist": [str(x) for x in (sf.get("whitelist") or [])],
            "blacklist": [str(x) for x in (sf.get("blacklist") or [])],
            "roles_allow": [str(x) for x in ((sf.get("roles") or {}).get("allow") or [])],
            "roles_deny": [str(x) for x in ((sf.get("roles") or {}).get("deny") or [])],
            "dry_run": bool(sf.get("dry_run", False)),
            "log_filtered": bool(sf.get("log_filtered", True)),
        })
    prior = [{"role": str(k), "cats": [str(x) for x in (v or [])]}
             for k, v in (raw.get("role_prior") or {}).items()]
    return {"groups": groups, "role_prior": prior}


def _norm_colleges(raw: dict) -> list[dict]:
    out = []
    for c in raw.get("colleges") or []:
        if isinstance(c, dict):
            out.append({"key": str(c.get("key") or ""),
                        "name": str(c.get("name") or ""),
                        "list": str(c.get("list") or ""),
                        "prefilter": [str(x) for x in (c.get("prefilter") or [])],
                        "categories": list(c.get("categories") or []),
                        "secondary_categories": c.get("secondary_categories") or {}})
    return out


def _norm_tree(raw: dict) -> dict:
    allowed = _category_set(raw)
    cats = raw.get("categories") or {}
    categories = []
    for cat in allowed:
        item = cats.get(cat) or {}
        categories.append({"cat": cat,
                           "label": str(item.get("label") or cat),
                           "criteria": str(item.get("criteria") or "")})
    root = raw.get("root") or {}
    drop = root.get("drop_if") or {}
    branches = []
    for b in raw.get("branches") or []:
        if isinstance(b, dict):
            branches.append({
                "cats": _cats((b.get("when") or {}).get("cat"), allowed),
                "questions": [str(x) for x in (b.get("questions") or [])],
                "course_noul_when": str(b.get("course_noul_when") or ""),
            })
    extract = raw.get("extract") or {}
    fields = extract.get("fields") or {}
    return {
        "categories": categories,
        "secondary_categories": {
            p: [{"id": x.get("id", ""), "label": x.get("label", ""),
                 "criteria": x.get("criteria", "")}
                for x in (rows if isinstance(rows, list) else []) if isinstance(x, dict)]
            for p, rows in (raw.get("secondary_categories") or {}).items()
        },
        "cat2_policy": str(raw.get("cat2_policy") or ""),
        "thresholds": {"is_info_below": float((raw.get("thresholds") or {}).get("is_info_below", 0.6)),
                       "low_conf_margin": float((raw.get("thresholds") or {}).get("low_conf_margin", 0.15))},
        "root": {"call": str(root.get("call") or "jev"),
                 "questions": [str(x) for x in (root.get("questions") or [])],
                 "is_info_below": float(drop.get("is_info_below", 0.6)),
                 "drop_cats": _cats(drop.get("cat_in"), allowed),
                 "state_max_chars": int(root.get("state_max_chars") or 1500)},
        "branches": branches,
        "extract": {"trigger": str(extract.get("trigger") or ""),
                    "call": str(extract.get("call") or "chat"),
                    "fields": {cat: [str(x) for x in (fields.get(cat) or [])]
                               for cat in allowed},
                    "fallback": str(extract.get("fallback") or "")},
    }


def _norm_classification(raw: dict, allowed=None) -> dict:
    valid = set(allowed) if allowed is not None else set(CATS)
    ov = raw.get("overrides") or {}
    fb = raw.get("fallback") or {}
    source_cats = [{"source": str(k), "cats": _cats(v, valid)}
                   for k, v in (raw.get("source_categories") or {}).items()]
    group_cats = [{"group": str(k), "cats": _cats(v, valid)}
                  for k, v in (raw.get("group_categories") or {}).items()]
    prefix = [{"prefix": str(k), "cat": str(v)}
              for k, v in (raw.get("prefix_categories") or {}).items()
              if str(v) in valid]
    rules = []
    for r in raw.get("rules") or []:
        if not isinstance(r, dict) or str(r.get("cat")) not in valid:
            continue
        rules.append({
            "cat": str(r.get("cat")),
            "priority": int(r.get("priority") or 0),
            "urg": int(r.get("urg") or 1),
            "action": str(r.get("action") or "know"),
            "keywords": [str(x) for x in (r.get("keywords") or [])],
            "exclude": [str(x) for x in (r.get("exclude") or [])],
        })
    return {
        "version": int(raw.get("version") or 1),
        "fallback": {"cat": str(fb.get("cat") or "notice"),
                     "urg": int(fb.get("urg") or 1),
                     "action": str(fb.get("action") or "know")},
        "source_categories": source_cats,
        "group_categories": group_cats,
        "notice_title": [str(x) for x in (ov.get("notice_title") or [])],
        "news_title": [str(x) for x in (ov.get("news_title") or [])],
        "prefix_categories": prefix,
        "rules": rules,
    }


# ---------------------------------------------------------------- read

def read_settings(env_path: Path, config_dir: Path) -> dict:
    env = settings_io.read_env(env_path)
    values: dict[str, object] = {}
    secret_set: dict[str, bool] = {}
    for item in ENV_SCHEMA:
        key = item["key"]
        raw = env.get(key, "")
        if item.get("secret"):
            secret_set[key] = bool(raw)
            values[key] = ""
        elif item["type"] == "multi":
            values[key] = _split(raw)
        elif item["type"] == "offsets":
            offsets = []
            for x in _split(raw):
                try:
                    offsets.append(int(x))
                except ValueError:
                    continue
            values[key] = offsets or [24, 3]
        elif item["type"] in ("number", "slider"):
            values[key] = _int(raw, int(item.get("default", 0)))
        else:
            values[key] = raw
        if item.get("secret"):
            values[f"{key}_SET"] = secret_set[key]

    # 进程级安全/监听配置不通过页面修改：保存页面不会更新当前进程的认证中间件。
    process_only = {"ADMIN_TOKEN", "ADMIN_HOST", "ADMIN_PORT"}
    # 未在 schema 中的 .env 键：也放进「其他」，做到全量可见
    extras = []
    for key, raw in env.items():
        if key in _KNOWN or key in process_only:
            continue
        secret = bool(_SECRET_RE.search(key))
        extras.append({"key": key, "value": "" if secret else raw, "secret": secret,
                       "set": bool(raw) if secret else None})
        if secret:
            values[f"{key}_SET"] = bool(raw)

    wechat = settings_io.read_yaml(config_dir / "wechat-mp.yml")
    jwc = settings_io.read_yaml(config_dir / "jwc.yml")
    lecture_site = settings_io.read_yaml(config_dir / "lecture-site.yml")
    labor = settings_io.read_yaml(config_dir / "labor.yml")
    lectures = settings_io.read_yaml(config_dir / "seu-lectures.yml")

    def _accounts(value) -> list[dict]:
        out = []
        for a in value or []:
            if isinstance(a, dict):
                out.append({"key": str(a.get("key") or ""),
                            "name": str(a.get("name") or ""),
                            "group_id": str(a.get("group_id") or "")})
        return out

    def _columns(value) -> list[dict]:
        out = []
        for c in value or []:
            if isinstance(c, dict):
                out.append({"id": str(c.get("id") or ""),
                            "name": str(c.get("name") or ""),
                            "url": str(c.get("url") or "")})
        return out

    groups_raw = settings_io.read_yaml(config_dir / "groups.yml")
    colleges_raw = settings_io.read_yaml(config_dir / "colleges.yml")
    tree_raw = settings_io.read_yaml(config_dir / "tree.yml")
    cls_raw = settings_io.read_yaml(config_dir / "classification.yml")
    primary = _category_set(tree_raw)

    return {
        "env": values,
        "env_schema": ENV_SCHEMA,
        "env_extras": extras,
        "sources": [{
            "id": src.id, "name": src.name, "kind": src.kind,
            "enabled": src.enabled, "interval": src.interval,
        } for src in _sources(config_dir)],
        "yaml": {
            "wechat": {
                "accounts": _accounts(wechat.get("accounts")),
                "extract_layer": str(wechat.get("extract_layer") or "big"),
                "interval": _int(wechat.get("interval"), 1800),
            },
            "jwc": {
                "base_url": str(jwc.get("base_url") or "https://jwc.seu.edu.cn"),
                "columns": _columns(jwc.get("columns")),
            },
            "lecture_site": {
                "group_id": str(lecture_site.get("group_id") or "web-lecture"),
                "group_name": str(lecture_site.get("group_name") or "人文讲座"),
                "columns": _columns(lecture_site.get("columns")),
            },
            "labor": {
                "location_whitelist": [str(x) for x in
                                       ((labor.get("filters") or {}).get("location_whitelist") or [])],
                "category_blacklist": [str(x) for x in
                                       ((labor.get("filters") or {}).get("category_blacklist") or [])],
            },
            "seu_lectures": {"keyword": str(lectures.get("keyword") or "")},
        },
        "groups": _norm_groups(groups_raw),
        "colleges": _norm_colleges(colleges_raw),
        "tree": _norm_tree(tree_raw),
        "classification": _norm_classification(cls_raw, primary),
        "defaults": {
            "env": {
                "DELIVER_MODE": ["file"], "CLASSIFIER": "stub", "ADMIN_QQ": "",
                "REMINDER_OFFSETS": [24, 3], "REMINDER_INTERVAL": 60,
                "SUBMIT_EXTRACT_CHAIN": ["vision", "big", "small"],
                "CHAT_MODEL": "neohorse-1-9b",
                "ONEBOT_REVERSE_HOST": "127.0.0.1", "ONEBOT_REVERSE_PORT": 3001,
                **{item["key"]: item["default"]
                   for item in ENV_SCHEMA if "default" in item},
            },
            "source_interval": 900,
            "wechat": {"extract_layer": "big", "interval": 1800},
            "labor": {"location_whitelist": [], "category_blacklist": []},
            "seu_lectures": {"keyword": ""},
        },
    }


def _sources(config_dir: Path):
    from .config import load_web_sources
    return load_web_sources(config_dir / "web-sources.yml").sources


# ---------------------------------------------------------------- save

def _require_http(url: str, field: str) -> str:
    url = url.strip().rstrip("/")
    if url and not url.startswith(("http://", "https://")):
        raise ValueError(f"{field} 必须以 http:// 或 https:// 开头")
    return url


def _clean(value) -> str:
    text = str(value or "").strip()
    if "\n" in text or "\r" in text:
        raise ValueError("配置值不能包含换行")
    return text


def _str_list(value, field: str) -> list[str]:
    if not isinstance(value, list):
        value = _split(str(value or ""))
    return [_clean(x) for x in value if _clean(x)]


def _dump_with_header(path: Path, data: dict) -> str:
    header = settings_io.header_of(path)
    return header + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120)


def _build_groups(payload: dict) -> dict:
    data = payload.get("groups") or {}
    rows = data.get("groups") or []
    out: dict[str, dict] = {}
    for g in rows:
        gid = _clean(g.get("id"))
        name = _clean(g.get("name"))
        if not gid or not name:
            raise ValueError("群画像需要群号/群名")
        if gid in out:
            raise ValueError(f"群号重复：{gid}")
        kind = str(g.get("kind") or "other")
        if kind not in KINDS:
            raise ValueError(f"{gid} 的 kind 非法（可选 {'/'.join(KINDS)}）")
        scope = str(g.get("scope") or "school")
        if scope not in SCOPES:
            raise ValueError(f"{gid} 的 scope 非法")
        mode = str(g.get("filter_mode") or "off")
        if mode not in FILTER_MODES:
            raise ValueError(f"{gid} 的发送者过滤模式非法")
        item = {
            "name": name, "kind": kind, "scope": scope,
            "prefilter": _str_list(g.get("prefilter"), "prefilter"),
            "default_cats": _str_list(g.get("default_cats"), "default_cats"),
            "roles": {_clean(r.get("user_id")): {
                "role": _clean(r.get("role")), "note": _clean(r.get("note"))}
                for r in (g.get("roles") or []) if _clean(r.get("user_id"))},
            "sender_filter": {
                "mode": mode,
                "whitelist": _str_list(g.get("whitelist"), "whitelist"),
                "blacklist": _str_list(g.get("blacklist"), "blacklist"),
                "roles": {"allow": _str_list(g.get("roles_allow"), "roles.allow"),
                          "deny": _str_list(g.get("roles_deny"), "roles.deny")},
                "dry_run": bool(g.get("dry_run")),
                "log_filtered": bool(g.get("log_filtered", True)),
            },
        }
        course = _clean(g.get("course"))
        if course:
            item["course"] = course
        elif kind == "course":
            # 课程群必须绑定课程，否则 load_groups 会在下次启动时拒绝整个文件
            raise ValueError(f"群 {gid} 是课程群（kind=course），必须绑定课程名")
        out[gid] = item
    prior = {}
    for r in data.get("role_prior") or []:
        role = _clean(r.get("role"))
        if role:
            prior[role] = _str_list(r.get("cats"), "role_prior.cats")
    return {"groups": out, "role_prior": prior}


def _build_colleges(payload: list, allowed=None) -> dict:
    valid = set(allowed) if allowed is not None else set(CATS)
    out, seen = [], set()
    for c in payload or []:
        key, name = _clean(c.get("key")), _clean(c.get("name"))
        url = _require_http(_clean(c.get("list")), "学院列表页")
        if not key or not name or not url:
            raise ValueError("学院需要 key / name / list")
        if key in seen:
            raise ValueError(f"学院 key 重复：{key}")
        seen.add(key)
        item = {"key": key, "name": name, "list": url,
                "prefilter": _str_list(c.get("prefilter"), "prefilter")}
        cats = [_validate_primary(x, valid, f"学院 {key} 主类范围")
                for x in _str_list(c.get("categories"), "categories")]
        if cats:
            item["categories"] = cats
        sec = c.get("secondary_categories") or {}
        if isinstance(sec, dict) and sec:
            parents = {}
            for parent, ids in sec.items():
                parent = str(parent)
                _validate_primary(parent, valid, f"学院 {key} 次类范围")
                parents[parent] = [str(x) for x in (ids or []) if str(x)]
            item["secondary_categories"] = parents
        out.append(item)
    return {"colleges": out}


def _build_secondary_categories(raw, allowed=None) -> dict:
    from .pipeline.taxonomy import build_catalog, MAX_OPTIONS
    rows = raw or {}
    valid = set(allowed) if allowed is not None else set(CATS)
    if not isinstance(rows, dict):
        raise ValueError("secondary_categories 必须是主类别到次类别列表的映射")
    built = {}
    for parent, items in rows.items():
        parent = str(parent)
        if parent not in valid:
            raise ValueError(f"次类别所属主类别非法：{parent}")
        if not isinstance(items, list):
            raise ValueError(f"{parent} 的次类别必须是列表")
        if len(items) > MAX_OPTIONS:
            raise ValueError(f"{parent} 的次类别最多 {MAX_OPTIONS} 个")
        seen = set()
        out = []
        for item in items:
            cid = _clean(item.get("id"))
            if not cid or cid in seen:
                raise ValueError(f"{parent} 下次类别 ID 为空或重复：{cid!r}")
            seen.add(cid)
            out.append({"id": cid, "label": _clean(item.get("label")) or cid,
                        "criteria": _clean(item.get("criteria"))})
        built[parent] = out
    # 统一走 taxonomy 的跨主类集合校验与 ID 规则
    build_catalog({"categories": {c: {} for c in valid},
                   "secondary_categories": built})
    return built


def _build_tree(payload: dict, config_dir: Path | None = None) -> dict:
    rows = payload.get("categories") or []
    if isinstance(rows, dict):
        rows = [{"cat": cat, **item} for cat, item in rows.items()]
    cats = {str(c.get("cat")): {"label": _clean(c.get("label")),
                                "criteria": _clean(c.get("criteria"))}
            for c in rows}
    if not cats:
        raise ValueError("JEV 主类别不能为空")
    allowed = _category_set({"categories": cats})
    th = payload.get("thresholds") or {}
    is_info = float(th.get("is_info_below", 0.6))
    margin = float(th.get("low_conf_margin", 0.15))
    if not 0 <= is_info <= 1 or not 0 <= margin <= 1:
        raise ValueError("JEV 阈值需在 0–1 之间")
    root = payload.get("root") or {}
    chars = int(root.get("state_max_chars") or 1500)
    if not 200 <= chars <= 5000:
        raise ValueError("state_max_chars 需在 200–5000")
    branches = []
    for b in payload.get("branches") or []:
        bcats = [_validate_primary(x, allowed, "JEV 分支")
                 for x in _cats(b.get("cats"), allowed)]
        if not bcats:
            raise ValueError("JEV 分支至少选择一个类别")
        item = {"when": {"cat": bcats},
                "questions": _str_list(b.get("questions"), "questions")}
        note = _clean(b.get("course_noul_when"))
        if note:
            item["course_noul_when"] = note
        branches.append(item)
    ex = payload.get("extract") or {}
    fields = {cat: _str_list((ex.get("fields") or {}).get(cat), "fields")
              for cat in allowed}
    for cat in (ex.get("fields") or {}):
        if str(cat) not in allowed:
            raise ValueError(f"JEV 提取字段含未知类别：{cat}")
    result = {
        "categories": cats,
        "cat2_policy": _clean(payload.get("cat2_policy")),
        "thresholds": {"is_info_below": is_info, "low_conf_margin": margin},
        "root": {"call": _clean(root.get("call")) or "jev",
                 "questions": _str_list(root.get("questions"), "questions"),
                 "drop_if": {"is_info_below": float(root.get("is_info_below", is_info)),
                             "cat_in": [_validate_primary(x, allowed, "JEV 丢弃类别")
                                        for x in _cats(root.get("drop_cats"), allowed)]},
                 "state_max_chars": chars},
        "branches": branches,
        "extract": {"trigger": _clean(ex.get("trigger")),
                    "call": _clean(ex.get("call")) or "chat",
                    "fields": fields,
                    "fallback": _clean(ex.get("fallback"))},
    }
    secondary = payload.get("secondary_categories")
    if secondary is None:
        # 旧页面/旧客户端不带该字段：沿用文件中的现有次类目录，不写空值
        existing = settings_io.read_yaml(Path(config_dir) / "tree.yml") if config_dir else {}
        secondary = existing.get("secondary_categories") or {}
        if isinstance(secondary, dict):
            secondary = {p: rows for p, rows in secondary.items() if str(p) in allowed}
    if secondary is not None:
        result["secondary_categories"] = _build_secondary_categories(secondary or {}, allowed)
    return result


def _build_classification(payload: dict, allowed=None) -> dict:
    valid = set(allowed) if allowed is not None else set(CATS)
    rules = []
    for r in payload.get("rules") or []:
        cat = str(r.get("cat") or "")
        if cat not in valid:
            raise ValueError(f"规则类别非法：{cat}")
        action = str(r.get("action") or "know")
        if action not in ACTIONS:
            raise ValueError(f"规则动作非法：{action}")
        keywords = _str_list(r.get("keywords"), "keywords")
        if not keywords:
            raise ValueError(f"{cat} 规则的关键词不能为空")
        rules.append({"cat": cat, "priority": int(r.get("priority") or 0),
                      "urg": int(r.get("urg") or 0), "action": action,
                      "keywords": keywords,
                      "exclude": _str_list(r.get("exclude"), "exclude")})
    if not rules:
        raise ValueError("至少保留一条分类规则")

    source_cats = {}
    for row in payload.get("source_categories") or []:
        source = _clean(row.get("source"))
        cats = [_validate_primary(x, valid, "来源白名单")
                for x in _cats(row.get("cats"), valid)]
        if not source or not cats:
            raise ValueError("来源白名单需要来源名与至少一个类别")
        source_cats[source] = cats
    group_cats = {}
    for row in payload.get("group_categories") or []:
        group = _clean(row.get("group"))
        cats = [_validate_primary(x, valid, "频道白名单")
                for x in _cats(row.get("cats"), valid)]
        if not group or not cats:
            raise ValueError("频道白名单需要频道名与至少一个类别")
        group_cats[group] = cats
    prefix = {}
    for row in payload.get("prefix_categories") or []:
        name, cat = _clean(row.get("prefix")), str(row.get("cat") or "")
        if not name or cat not in valid:
            raise ValueError("栏目前缀映射非法")
        prefix[name] = cat
    fb = payload.get("fallback") or {}
    if str(fb.get("cat")) not in valid:
        raise ValueError("默认类别非法")
    return {
        "version": int(payload.get("version") or 1),
        "fallback": {"cat": str(fb.get("cat")), "urg": int(fb.get("urg") or 0),
                     "action": str(fb.get("action") or "know")},
        "source_categories": source_cats,
        "group_categories": group_cats,
        "overrides": {"notice_title": _str_list(payload.get("notice_title"), "notice_title"),
                      "news_title": _str_list(payload.get("news_title"), "news_title")},
        "prefix_categories": prefix,
        "rules": rules,
    }


def save_settings(env_path: Path, config_dir: Path, payload: dict) -> dict:
    env_in = payload.get("env") or {}
    updates: dict[str, str] = {}

    for item in ENV_SCHEMA:
        key, kind = item["key"], item["type"]
        if key not in env_in:
            continue
        val = env_in[key]
        if kind == "multi":
            allowed = [x[0] for x in item["options"]]
            chosen = [x for x in (val or []) if x in allowed]
            if not chosen:
                raise ValueError(f"{item['label']} 至少选择一个")
            updates[key] = ",".join(chosen)
        elif kind == "radio":
            allowed = [x[0] for x in item["options"]]
            if str(val) not in allowed:
                raise ValueError(f"{item['label']} 选项非法")
            updates[key] = str(val)
        elif kind in ("number", "slider"):
            v = int(val)
            if not int(item.get("min", v)) <= v <= int(item.get("max", v)):
                raise ValueError(f"{item['label']} 超出范围")
            updates[key] = str(v)
        elif kind == "offsets":
            offsets = [int(x) for x in (val or [])]
            if not offsets or len(offsets) > 4 or any(not 1 <= x <= 168 for x in offsets):
                raise ValueError("提醒提前量需 1–4 个、每个 1–168 小时")
            updates[key] = ",".join(str(x) for x in offsets)
        elif item.get("secret"):
            v = _clean(val)
            if v:                                   # 留空 = 保持原值
                if is_placeholder_api_key(v):
                    raise ValueError(f"{item['label']} 仍是模板占位值，请填写真实凭据；如需停用该层请清空对应配置")
                if not v.isascii():
                    raise ValueError(f"{item['label']} 必须为 ASCII 字符，不能包含中文或首尾空白")
                updates[key] = v
        elif kind == "url":
            updates[key] = _require_http(_clean(val), item["label"])
        else:
            updates[key] = _clean(val)

    # 其他（非 schema）键：允许更新 .env 中已存在的键，避免误写任意变量
    existing = set(settings_io.read_env(env_path))
    known = _KNOWN | existing | {x["key"] for x in (payload.get("env_extras") or [])}
    for key, val in env_in.items():
        if key in known and key not in updates and not key.endswith("_SET"):
            v = _clean(val)
            if v:
                updates[key] = v

    # ---- YAML 结构化 ----
    y = payload.get("yaml") or {}
    # 兼容旧 payload（wechat/lectures 顶层）
    if not y.get("wechat") and payload.get("wechat"):
        y["wechat"] = payload["wechat"]
    if not y.get("seu_lectures") and payload.get("lectures"):
        y["seu_lectures"] = payload["lectures"]
    writes: list[tuple[Path, str]] = []

    wechat_in = y.get("wechat") or {}
    if wechat_in:
        if "accounts" in wechat_in:
            raw_accounts = wechat_in.get("accounts") or []
        else:                                   # 只改 layer/interval 时保留原账号
            raw_accounts = (settings_io.read_yaml(
                config_dir / "wechat-mp.yml").get("accounts") or [])
        accounts = []
        for a in raw_accounts:
            name = _clean(a.get("name"))
            if not name:
                continue
            accounts.append({
                "key": _clean(a.get("key")) or re.sub(r"\W+", "", name)[:8],
                "name": name,
                "group_id": _clean(a.get("group_id")),
            })
        layer = str(wechat_in.get("extract_layer") or "big")
        if layer not in ("big", "small"):
            raise ValueError("公众号提取层只能是 big 或 small")
        interval = int(wechat_in.get("interval") or 1800)
        if not 60 <= interval <= 86400:
            raise ValueError("公众号扫描间隔需在 60–86400 秒")
        writes.append((config_dir / "wechat-mp.yml", _dump_with_header(
            config_dir / "wechat-mp.yml",
            {"accounts": accounts, "extract_layer": layer, "interval": interval})))

    jwc_in = y.get("jwc") or {}
    if jwc_in:
        columns = []
        for c in jwc_in.get("columns") or []:
            cid, name = _clean(c.get("id")), _clean(c.get("name"))
            url = _require_http(_clean(c.get("url")), "教务处栏目 URL")
            if cid and name and url:
                columns.append({"id": cid, "name": name, "url": url})
        if not columns:
            raise ValueError("教务处至少保留一个栏目")
        base = _require_http(_clean(jwc_in.get("base_url")), "教务处 Base URL")
        writes.append((config_dir / "jwc.yml", _dump_with_header(
            config_dir / "jwc.yml", {"base_url": base, "columns": columns})))

    ls_in = y.get("lecture_site") or {}
    if ls_in:
        columns = []
        for c in ls_in.get("columns") or []:
            cid, name = _clean(c.get("id")), _clean(c.get("name"))
            url = _require_http(_clean(c.get("url")), "讲座栏目 URL")
            if cid and name and url:
                columns.append({"id": cid, "name": name, "url": url})
        if not columns:
            raise ValueError("讲座网站至少保留一个栏目")
        writes.append((config_dir / "lecture-site.yml", _dump_with_header(
            config_dir / "lecture-site.yml", {
                "group_id": _clean(ls_in.get("group_id")) or "web-lecture",
                "group_name": _clean(ls_in.get("group_name")) or "人文讲座",
                "columns": columns,
            })))

    labor_in = y.get("labor") or {}
    if labor_in:
        writes.append((config_dir / "labor.yml", _dump_with_header(
            config_dir / "labor.yml", {"filters": {
                "location_whitelist": _str_list(
                    labor_in.get("location_whitelist"), "地点白名单"),
                "category_blacklist": _str_list(
                    labor_in.get("category_blacklist"), "类别黑名单"),
            }})))

    lec_in = y.get("seu_lectures") or {}
    if lec_in:
        settings_io.update_simple_yaml(
            config_dir / "seu-lectures.yml",
            {"keyword": _clean(lec_in.get("keyword"))})

    # 分组白名单
    valid_ids = {src.id for src in _sources(config_dir)}
    src_changes: dict[str, dict] = {}
    for item in payload.get("sources") or []:
        sid = _clean(item.get("id"))
        if sid not in valid_ids:
            raise ValueError(f"未知采集源：{sid}")
        interval = int(item.get("interval") or 900)
        if not 60 <= interval <= 86400:
            raise ValueError(f"{sid} 的扫描间隔需在 60–86400 秒")
        src_changes[sid] = {"enabled": bool(item.get("enabled")), "interval": interval}

    # 复杂 YAML：先构建并校验，再与其它文件一起落盘
    complex_writes: list[tuple[Path, str]] = []
    raw_tree = payload.get("tree")
    tree = _build_tree(raw_tree, config_dir) if raw_tree is not None else \
        settings_io.read_yaml(config_dir / "tree.yml")
    primary = _category_set(tree)
    if payload.get("groups") is not None:
        complex_writes.append((config_dir / "groups.yml", _dump_with_header(
            config_dir / "groups.yml", _build_groups(payload))))
    if payload.get("colleges") is not None:
        complex_writes.append((config_dir / "colleges.yml", _dump_with_header(
            config_dir / "colleges.yml",
            _build_colleges(payload.get("colleges"), primary))))
    if raw_tree is not None:
        complex_writes.append((config_dir / "tree.yml", _dump_with_header(
            config_dir / "tree.yml", tree)))
    if payload.get("classification") is not None:
        complex_writes.append((config_dir / "classification.yml", _dump_with_header(
            config_dir / "classification.yml",
            _build_classification(payload.get("classification"), primary))))

    # ---- 全部校验通过后落盘 ----
    _validate_category_references(config_dir, payload)
    settings_io.update_env(env_path, updates)
    settings_io.update_web_sources(config_dir / "web-sources.yml", src_changes)
    for path, text in writes:
        settings_io.write_text(path, text)
    for path, text in complex_writes:
        settings_io.write_text(path, text)

    return {"updated": ["env", "web-sources.yml"] +
            [p.name for p, _ in writes] + [p.name for p, _ in complex_writes]}


def _validate_category_references(config_dir: Path, payload: dict) -> None:
    """跨文件校验主/次类引用：目录变化后，群画像、角色先验与学院范围不得指向失效类别。"""
    from .pipeline.taxonomy import build_catalog, validate_category_refs
    tree = _build_tree(payload["tree"], config_dir) if payload.get("tree") is not None else \
        settings_io.read_yaml(config_dir / "tree.yml")
    catalog = build_catalog(tree)
    groups = payload.get("groups")
    if groups is not None:
        for g in groups.get("groups") or []:
            validate_category_refs(catalog, g.get("default_cats") or [],
                                   field=f"群 {g.get('id')} 默认类别")
        for r in groups.get("role_prior") or []:
            validate_category_refs(catalog, r.get("cats") or [],
                                   field=f"角色 {r.get('role')} 先验")
    colleges = payload.get("colleges")
    if colleges is None:
        colleges = settings_io.read_yaml(config_dir / "colleges.yml").get("colleges") or []
    for c in colleges:
        validate_category_refs(catalog, c.get("categories") or [],
                               field=f"学院 {c.get('key')} 主类范围")
        for parent, ids in (c.get("secondary_categories") or {}).items():
            validate_category_refs(catalog, [f"{parent}:{x}" for x in ids],
                                   field=f"学院 {c.get('key')} 次类范围")
    if payload.get("classification") is not None:
        cls = payload["classification"]
        validate_category_refs(catalog, [cls.get("fallback", {}).get("cat", "")],
                               field="classification 默认类别")
        for row in cls.get("rules") or []:
            validate_category_refs(catalog, [row.get("cat", "")],
                                   field="classification 规则类别")
        for row in cls.get("source_categories") or []:
            validate_category_refs(catalog, row.get("cats") or [],
                                   field="classification 来源类别")
        for row in cls.get("group_categories") or []:
            validate_category_refs(catalog, row.get("cats") or [],
                                   field="classification 频道类别")
        validate_category_refs(catalog, [r.get("cat", "") for r in
                                         cls.get("prefix_categories") or []],
                               field="classification 前缀类别")


def _fmt_threshold(value: float) -> str:
    return f"{float(value):.2f}".rstrip("0").rstrip(".") or "0"


def update_tree_thresholds(config_dir: Path, is_info_below: float,
                           low_conf_margin: float) -> None:
    """只改 tree.yml 的两个 JEV 阈值（后台「AI 语义审核」页的滑块）。

    行级替换以保留文件里的注释；thresholds.is_info_below 与 root.drop_if.is_info_below
    是同一个阈值的两种历史写法，这里一并同步。文件结构被手工改过、行级替换没覆盖到时，
    退回"读 → 改 → 整体写回"。
    """
    if not (isinstance(is_info_below, (int, float)) and isinstance(low_conf_margin, (int, float))):
        raise ValueError("JEV 阈值必须是数字")
    is_info_below, low_conf_margin = float(is_info_below), float(low_conf_margin)
    if not 0 <= is_info_below <= 1 or not 0 <= low_conf_margin <= 1:
        raise ValueError("JEV 阈值需在 0–1 之间")
    path = Path(config_dir) / "tree.yml"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    new = re.sub(r"(\bis_info_below:\s*)[0-9]*\.?[0-9]+",
                 lambda m: m.group(1) + _fmt_threshold(is_info_below), text)
    new = re.sub(r"(\blow_conf_margin:\s*)[0-9]*\.?[0-9]+",
                 lambda m: m.group(1) + _fmt_threshold(low_conf_margin), new)
    th = (yaml.safe_load(new) or {}).get("thresholds") or {}
    if (th.get("is_info_below") != is_info_below
            or th.get("low_conf_margin") != low_conf_margin):
        raw = yaml.safe_load(text) or {}
        thresholds = raw.setdefault("thresholds", {})
        thresholds["is_info_below"] = is_info_below
        thresholds["low_conf_margin"] = low_conf_margin
        raw.setdefault("root", {}).setdefault("drop_if", {})["is_info_below"] = is_info_below
        new = _dump_with_header(path, raw)
    settings_io.write_text(path, new)