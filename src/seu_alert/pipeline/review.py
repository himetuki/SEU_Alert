"""审核引擎（ADR-035）：热配置口径与偏向、LLM 语义复核、编排、历史重审、试算、纠偏。

三条模型工作流在这里汇合（分工不变，ADR-003/004：封闭集判断仍由 JEV 主判）：

    JEV 分类树（L2 主判）─┬─ 低置信 → 按配置升级到大模型 / 小模型语义复核
                         ├─ 调用失败 / 熔断 / 暂停 → 按配置兜底到 LLM 复核
                         └─ 都不可用 → 规则分类器兜底并标低置信

提示词分层（config/ai-review.yml，保存即热生效）：

    [system_prompt 覆盖 || 内置默认口径]
    + 类别清单与边界判据（取自 tree.yml 的 categories，单一权威）
    + 审核偏向（bias.stance）
    + 补充审核规则（extra_prompt）
    + 纠偏样本（管理员改过的正例 / 模型判错的反例）

设计参考 freebie-radar 的 ai-settings.ts / ai-admin.ts（MIT，见 NOTICE），此为 Python 独立实现。
"""

from __future__ import annotations

import asyncio
import copy
import json
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

import yaml

from ..config import CATS, ConfigError, Settings, TreeConfig, load_tree
from ..contracts import ClassifiedEvent, RawEvent
from ..store import queries
from .. import settings_io
from . import jev as jev_mod
from .classifier_stub import _DATE_RE as _HAS_DATE_RE
from .classifier_stub import classify_text, load_rules
from .extract import EXTRACT_SYSTEM, extract_user, parse_extract, rule_deadline
from .jev import (JevClient, JevError, build_state, branch_questions, root_questions,
                  urg_level)
from .llm import ChatClient, ChatError, ChatValidationError
from .telemetry import LayerUnavailable, Telemetry
from .taxonomy import category_prompt, validate_category_refs

SETTINGS_FILE = "ai-review.yml"
LAYERS = ("jev", "big", "small")
LLM_LAYERS = ("big", "small")
SOURCES = ("qq_group", "web_crawl", "user_report")
SOURCE_LABEL = {"qq_group": "QQ 群", "web_crawl": "网站采集", "user_report": "用户投稿"}
LAYER_LABEL = {"jev": "JEV", "big": "大模型", "small": "小模型", "rules": "规则树"}
STANCES = ("strict", "balanced", "recall")
REVIEW_BATCH = 6                  # 每次请求打包的条数
RERUN_LIMITS = (20, 50, 100, 200)
CAT_LABEL = {"homework": "作业", "exam": "考试", "competition": "竞赛",
             "research": "科研", "exchange": "交流", "lecture": "讲座",
             "task": "任务", "notice": "通知", "chat": "闲聊"}

TRIAL_SAMPLES = (
    ("高等数学第五章习题册作业已发布，请于11月15日(周五) 23:59 前提交至学习通，逾期不计分。", "qq_group", "计科2201班群"),
    ("【九龙湖校区】六朝松大师讲堂：《唐诗的意境》，11月20日 14:00 于人文楼报告厅举行。", "web_crawl", "web-lecture"),
    ("2026年大学生数学建模竞赛开始报名，请于11月10日18:00前在竞赛官网完成报名，三人组队。", "qq_group", "2024级年级群"),
    ("哈哈今天天气真不错啊大家歇歇", "qq_group", "2024级年级群"),
)


class ReviewBusy(Exception):
    """已有同类任务在执行。"""


# ================================================================ 配置

DEFAULT_SETTINGS: dict[str, Any] = {
    "version": 1,
    "jev": {"enabled": True, "timeout_sec": 20, "concurrency": 4,
            "preamble": "",
            "is_info_instructions": "", "has_ddl_instructions": "",
            "system_prompt": "", "extra_prompt": ""},
    "big": {"enabled": True, "timeout_sec": 60, "concurrency": 2,
            "temperature": None, "system_prompt": "", "extra_prompt": ""},
    "small": {"enabled": True, "timeout_sec": 60, "concurrency": 2,
              "temperature": None, "system_prompt": "", "extra_prompt": ""},
    "bias": {"stance": "strict", "escalate_on_low_conf": "auto",
             "fallback_on_error": "auto", "conflict": "review",
             "confidence_floor": 0.6, "learn_from_review": True, "sample_limit": 6,
             "shadow_rate": 0.0, "shadow_layer": "jev",
             "breaker_failures": 3, "breaker_cooldown_sec": 60,
             "scope_mode": "all", "scope_sources": []},
}


@dataclass(frozen=True)
class _Spec:
    """一个配置字段的规格：合法性判断 + 宽容规范化 + 出错时的中文说明。"""
    ok: Callable[[Any], bool]
    what: str
    norm: Callable[[Any], Any] = lambda v: v


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _B() -> _Spec:
    return _Spec(lambda v: isinstance(v, bool), "布尔值（true / false）",
                 lambda v: bool(v) if isinstance(v, bool) else None)


def _I(lo: int, hi: int) -> _Spec:
    def norm(v: Any) -> Any:
        try:
            x = int(round(float(v)))
        except (TypeError, ValueError):
            return None
        return min(hi, max(lo, x))
    return _Spec(lambda v: isinstance(v, int) and not isinstance(v, bool)
                 and lo <= v <= hi, f"{lo}–{hi} 的整数", norm)


def _N(lo: float, hi: float) -> _Spec:
    def norm(v: Any) -> Any:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return None
        return min(hi, max(lo, x))
    return _Spec(lambda v: _is_num(v) and lo <= v <= hi, f"{lo}–{hi} 的数字", norm)


def _S(max_len: int) -> _Spec:
    def norm(v: Any) -> Any:
        return str(v)[:max_len] if v is not None else ""
    return _Spec(lambda v: isinstance(v, str) and len(v) <= max_len,
                 f"不超过 {max_len} 字的文本", norm)


def _T() -> _Spec:
    def norm(v: Any) -> Any:
        return None if v is None else min(2.0, max(0.0, float(v)))
    return _Spec(lambda v: v is None or (_is_num(v) and 0 <= v <= 2),
                 "留空（null）或 0–2 的数字", norm)


def _E(*vals: str) -> _Spec:
    return _Spec(lambda v: v in vals, " / ".join(vals))


def _L(inner: _Spec) -> _Spec:
    def norm(v: Any) -> Any:
        if not isinstance(v, list):
            return None
        out: list[Any] = []
        for x in v:
            n = inner.norm(x)
            if n is not None and n not in out:
                out.append(n)
        return out
    return _Spec(lambda v: isinstance(v, list) and all(inner.ok(x) for x in v),
                 f"{inner.what}组成的列表", norm)


_LLM_SPEC = {"enabled": _B(), "timeout_sec": _I(5, 180), "concurrency": _I(1, 8),
             "temperature": _T(), "system_prompt": _S(8000),
             "extra_prompt": _S(4000)}
_SPEC: dict[str, dict[str, _Spec]] = {
    "version": {"version": _I(1, 99)},
    "jev": {"enabled": _B(), "timeout_sec": _I(5, 120), "concurrency": _I(1, 16),
            # 模型 ID 不在这里：它属于模型连接，放 .env 的 JEV_MODEL（「配置概览」页，ADR-039）
            "preamble": _S(1500),
            "is_info_instructions": _S(400), "has_ddl_instructions": _S(400),
            # JEV 没有 chat 的 system prompt，但同样允许"整体口径覆盖"与"补充规则"：
            # 前者替换内置判定倾向，后者追加在口径之后（都注入 state 开头，ADR-035）
            "system_prompt": _S(4000), "extra_prompt": _S(2000)},
    "big": _LLM_SPEC,
    "small": _LLM_SPEC,
    "bias": {"stance": _E(*STANCES),
             "escalate_on_low_conf": _E("auto", "none", "small", "big"),
             "fallback_on_error": _E("auto", "rules", "small", "big"),
             "conflict": _E("jev", "llm", "review"),
             "confidence_floor": _N(0.0, 1.0), "learn_from_review": _B(),
             "sample_limit": _I(0, 15), "shadow_rate": _N(0.0, 1.0),
             "shadow_layer": _E("jev", "big", "small"),
             "breaker_failures": _I(0, 50),
             "breaker_cooldown_sec": _I(5, 3600),
             "scope_mode": _E("all", "exclude", "only"),
             "scope_sources": _L(_E(*SOURCES))},
}


def default_settings() -> dict:
    return copy.deepcopy(DEFAULT_SETTINGS)


def _merge(base: dict, patch: Optional[dict]) -> dict:
    """深合并补丁；未知字段忽略（防止把无关内容写进配置文件）。"""
    out = copy.deepcopy(base)
    for key, val in (patch or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], val)
        elif key in out and not isinstance(val, dict):
            out[key] = val
    return out


def normalize_settings(raw: dict, base: Optional[dict] = None) -> dict:
    """宽容规范化：类型不对或越界的字段回退到 base（加载文件时用，不带病失败）。"""
    out = copy.deepcopy(base or DEFAULT_SETTINGS)
    for section, fields in _SPEC.items():
        src = raw.get(section)
        if not isinstance(src, dict):
            continue
        for key, spec in fields.items():
            if key not in src:
                continue
            value = spec.norm(src[key])
            if value is not None:
                out[section][key] = value
    return out


def validate_patch(patch: Optional[dict]) -> list[str]:
    """严格校验一份补丁，返回错误说明（空列表 = 通过）。保存前用。"""
    errors: list[str] = []
    for section, value in (patch or {}).items():
        fields = _SPEC.get(section)
        if fields is None:
            errors.append(f"未知配置项：{section}")
            continue
        if section == "version":
            continue                               # 版本号不接受外部修改
        if not isinstance(value, dict):
            errors.append(f"{section} 必须是一个配置块")
            continue
        for key, val in value.items():
            spec = fields.get(key)
            if spec is None:
                errors.append(f"未知配置项：{section}.{key}")
            elif not spec.ok(val):
                errors.append(f"{section}.{key} 必须是{spec.what}")
    return errors


def _leaves(d: dict, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, val in d.items():
        name = f"{prefix}{key}"
        if isinstance(val, dict):
            out.update(_leaves(val, name + "."))
        else:
            out[name] = val
    return out


# (路径, mtime, 规范化后的配置)；文件不存在或解析失败不缓存
_settings_cache: Optional[tuple[str, int, dict]] = None


def settings_path(config_dir: Path | str) -> Path:
    return Path(config_dir) / SETTINGS_FILE


def load_review_settings(config_dir: Path | str) -> dict:
    """读取审核配置；按 mtime 热重载。文件缺失或损坏时退回内置默认（不落盘）。"""
    global _settings_cache
    path = settings_path(config_dir)
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        _settings_cache = None
        return default_settings()
    key = str(path.resolve())
    if _settings_cache and _settings_cache[0] == key and _settings_cache[1] == mtime:
        return copy.deepcopy(_settings_cache[2])
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, OSError) as e:
        print(f"[review] {SETTINGS_FILE} 解析失败，暂用默认审核口径: {e!r}")
        return default_settings()
    if not isinstance(raw, dict):
        raw = {}
    settings = normalize_settings(raw)
    _settings_cache = (key, mtime, settings)
    return copy.deepcopy(settings)


def save_review_settings(config_dir: Path | str, patch: Optional[dict]
                         ) -> tuple[dict, list[str]]:
    """校验并合并补丁，原子写回；返回 (最新配置, 发生变化的字段)。"""
    errors = validate_patch(patch)
    if errors:
        raise ValueError("；".join(errors))
    current = load_review_settings(config_dir)
    merged = _merge(current, patch)
    head = ("# AI 语义审核引擎配置（ADR-035）。后台「AI 语义审核」页可视化编辑，\n"
            "# 保存后热生效，无需重启。字段说明见 docs/config.md。\n")
    settings_io.write_text(settings_path(config_dir), head + yaml.safe_dump(
        merged, allow_unicode=True, sort_keys=False, width=120))
    old, new = _leaves(current), _leaves(merged)
    return merged, [k for k, v in new.items() if old.get(k, object()) != v]


def load_thresholds(config_dir: Path | str) -> dict:
    """JEV 阈值：权威在 tree.yml 的 thresholds（审核页滑块改的就是它）。"""
    try:
        tree = load_tree(Path(config_dir) / "tree.yml")
    except ConfigError:
        return {"is_info_below": 0.6, "low_conf_margin": 0.15}
    return {"is_info_below": tree.drop_is_info_below,
            "low_conf_margin": tree.low_conf_margin}


def save_thresholds(config_dir: Path | str, is_info_below: float,
                    low_conf_margin: float) -> dict:
    from ..settings_schema import update_tree_thresholds   # tree.yml 写回集中在那里
    update_tree_thresholds(Path(config_dir), is_info_below, low_conf_margin)
    return load_thresholds(config_dir)


# ================================================================ 提示词

DEFAULT_REVIEW_PROMPT = """你是校园信息聚合引擎的语义复核员。逐条阅读输入的消息（来自 QQ 群、学校网站或用户投稿），判断它是否包含学生需要知晓或采取行动的实质性信息，并给出类别、紧急程度与所需动作。你只做复核，不要改写、不要续写消息内容。

判定要点：
- 闲聊、灌水、表情、与校园事务无关的转发：cat=chat，is_info 给低分。
- 公示、名单、获奖结果、新闻稿、工作报道属于 notice（仅需知晓），不要因为有"竞赛""获奖"字样就判成 competition。
- 紧急程度 urg：0 无时限或闲聊；1 本周内需关注；2 三天内需行动；3 当天截止或已截止。拿不准时间时不要抬高紧急度。
- cat2 是主类别下的次类别，必须属于本轮选定的主类别；次类别集合见下方目录。
- confidence 是你对自己这次判断的把握，0 到 1；信息含糊、被截断或自相矛盾时给低值。
- reason 用不超过 30 个字的中文说明依据，只引用消息里出现的事实，不要编造。
"""

BOUNDARY = ("边界判据：lecture 与 task 的区别是「去参加」与「做一个动作」；"
            "homework 与 task 的区别是「课程提交物」与「事务动作」；"
            "competition 与 research 的区别是「评选/排名性质」与「项目制流程（立项→阶段→结题）」；"
            "notice 与 task 的区别是「仅需知晓」与「需要动作」。")

STANCE_TEXT = {
    "strict": ("审核偏向：宁漏勿误。拿不准是否实质信息时判为 chat 或 notice 并降低 is_info；"
               "紧急度就低不就高。"),
    "balanced": "审核偏向：按原文事实判断，不额外从严或从宽。",
    "recall": ("审核偏向：宁可多留。只要可能与学习、事务或校园活动相关就判为信息并抬高 is_info；"
               "紧急度就高不就低。"),
}

JEV_PREAMBLE = {
    "strict": ("判定倾向：宁漏勿误。只有消息明确包含需要学生知晓或行动的实质信息时才判为信息，"
               "拿不准时判为非信息；紧急度就低不就高。"),
    "balanced": "判定倾向：按原文事实判断，不额外从严或从宽。",
    "recall": ("判定倾向：宁可多留。只要可能与学习、事务或校园活动相关就判为信息；"
               "紧急度就高不就低。"),
}


def jev_preamble(cfg: dict) -> str:
    """JEV 的审核口径：preamble → system_prompt 覆盖 → 内置（随偏向），再追加补充规则。

    JEV 没有 chat 的 system 消息，口径统一注入 state 开头；过长会挤占正文预算，
    所以整段限制在 1500 字以内（正文另有截断标记）。
    """
    jev_cfg = cfg.get("jev") or {}
    stance = (cfg.get("bias") or {}).get("stance", "strict")
    base = (jev_cfg.get("preamble") or "").strip()
    if not base:
        base = (jev_cfg.get("system_prompt") or "").strip()
    if not base:
        base = JEV_PREAMBLE.get(stance, JEV_PREAMBLE["strict"])
    extra = (jev_cfg.get("extra_prompt") or "").strip()
    if extra:
        base = f"{base}\n补充审核规则（务必优先遵守）：{extra}"
    return base[:1500]


def category_block(categories: dict[str, tuple[str, str]],
                   allowed: Optional[set] = None) -> str:
    cats = categories or {c: (CAT_LABEL[c], "") for c in CATS}
    lines = ["类别（cat / cat2 只能取以下值；★ 表示本来源可能出现的类别）："]
    for cat in CATS:
        if cat not in cats:
            continue
        label, criteria = cats[cat]
        mark = "★ " if (allowed is None or cat in allowed) else "  "
        lines.append(f"{mark}{cat} {label}：{criteria or label}")
    return "\n".join(lines) if len(lines) > 1 else ""


def sample_block(samples: list[dict]) -> str:
    if not samples:
        return ""
    lines = ["以下是管理员纠正过的真实示例（务必贴合这些判定）："]
    for s in samples:
        if s.get("wrong"):
            lines.append(f"- 「{s['text']}」→ 正确类别是 {s['cat']}；"
                         f"模型当时判成 {s['wrong']} 是错的")
        else:
            lines.append(f"- 「{s['text']}」→ 类别 {s['cat']}（管理员已确认）")
    return "\n".join(lines)


def build_review_system(cfg: dict, layer: str, *, categories: Optional[dict] = None,
                        allowed: Optional[set] = None,
                        samples: Optional[list[dict]] = None,
                        catalog=None, secondary_only: bool = False,
                        deep: bool = False) -> str:
    """组装某一层的复核口径：覆盖/默认 → 类别清单 → 边界 → 偏向 → 补充规则 → 样本。"""
    layer_cfg = cfg.get(layer) or {}
    bias = cfg.get("bias") or {}
    parts = [(layer_cfg.get("system_prompt") or "").strip() or DEFAULT_REVIEW_PROMPT]
    if deep:
        parts += ["", "这是低置信升级的深度分析：请仔细核对原文语义、类别边界、信息度、紧急度、"
                  "是否需要行动及截止时间；不要仅依赖字面关键词。若仍无法确定，confidence 应偏低。"]
    if catalog is not None:
        if secondary_only:
            primary_ids = sorted({s.get("cat") for s in (samples or []) if isinstance(s, dict) and s.get("cat")})
            parts += ["", "本轮只判断次类别；每条输入的 primary 已确定，cat2 只能从该主类别的次类别中选择："]
            for parent in primary_ids:
                opts = catalog.secondary_options(parent)
                parts.append(f"{parent}: " + " | ".join(f"{c.id}={c.label}（{c.criteria}）" for c in opts))
        else:
            parts += ["", category_prompt(catalog, allowed=allowed, include_secondary=True), BOUNDARY]
    else:
        block = category_block(categories or {}, allowed)
        parts += ["", block, BOUNDARY]
    parts += ["", STANCE_TEXT.get(bias.get("stance", "strict"), STANCE_TEXT["strict"])]
    extra = (layer_cfg.get("extra_prompt") or "").strip()
    if extra:
        parts += ["", "补充审核规则（务必优先遵守）：", extra]
    if bias.get("learn_from_review", True) and samples:
        text = sample_block(samples)
        if text:
            parts += ["", text]
    if secondary_only:
        parts += ["", '本轮只判断次类别；只输出 JSON 数组，元素形如 {"index":0,"primary":"homework","cat2":"problem_set"}。']
    else:
        parts += ["", '本轮只判断主类别，不输出 cat2（次类由下一阶段单独判定）；只输出 JSON 数组，每个输入条目对应一个元素，形如 {"index":0,"cat":"homework","is_info":0.95,"urg":3,"has_ddl":true,"action":"submit","confidence":0.85,"reason":"依据"}。',
                  "action 只能使用 submit（提交材料/填表/申请）、signup（报名）、attend（参加/到场/备考）、know（仅需知晓/查看/核对）。不要使用 check、review、prepare、acknowledge 等同义词。urg 为 0–3 的整数。"]
    parts.append("不要输出任何多余文字。")
    return "\n".join(parts)


# ================================================================ 复核输出校验

def _num01(v: Any) -> Optional[float]:
    if not _is_num(v) or not 0.0 <= v <= 1.0:
        return None
    return float(v)


def _in_cats(v: Any, catalog=None) -> bool:
    return isinstance(v, str) and (v in catalog.primary if catalog is not None else v in CATS)


def _demote(cat: str, allowed: Optional[set]) -> tuple[str, bool]:
    """合法类别但不在本来源白名单内（如网站通知被判成作业）→ 降级到白名单内的 notice。"""
    if allowed is None or cat in allowed:
        return cat, False
    return ("notice" if "notice" in allowed else next(iter(sorted(allowed)))), True


def _review_arrays(text: str) -> list[list[dict]]:
    """提取所有完整结果数组，跳过 Markdown 包裹与模型回显的输入数组。"""
    arrays: list[list[dict]] = []
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\[", text or ""):
        try:
            value, _ = decoder.raw_decode((text or "")[match.start():])
        except ValueError:
            continue
        if isinstance(value, list) and value and all(isinstance(x, dict) for x in value):
            arrays.append(value)
    return arrays


def parse_review(text: str, expected: int, allowed: Optional[set] = None,
                 catalog=None, *, require_secondary: bool = True,
                 secondary_only: Optional[set] = None, partial: bool = False
                 ) -> Optional[list[dict]]:
    """校验一次复核输出；partial=True 时保留合法条目，坏条目不拖垮整批。

    - 提取结果数组，跳过 Markdown 包裹与模型回显的输入数组；
    - index 必须唯一且属于本批；类别、数值、动作与次类归属严格校验；
    - partial 返回长度等于 expected 的列表，坏条目位置为 None。
    """
    arrays = _review_arrays(text)
    if not arrays and expected == 1:
        m = re.search(r"\{.*\}", text or "", re.S)
        if m:
            try:
                value = json.loads(m.group(0))
                if isinstance(value, dict):
                    arrays = [[value]]
            except ValueError:
                pass
    # 优先选真正包含判定字段的结果数组，不选模型回显的输入数组
    result_arrays = [a for a in arrays if any(
        "cat" in row or "is_info" in row or "confidence" in row for row in a)]
    arr = next((a for a in result_arrays if len(a) == expected),
               result_arrays[0] if result_arrays else None)
    if arr is None:
        return None
    rows: dict[int, dict] = {}
    for raw in arr:
        if not isinstance(raw, dict):
            if partial:
                continue
            return None
        idx = raw.get("index")
        if (isinstance(idx, bool) or not isinstance(idx, int)
                or not 0 <= idx < expected or idx in rows):
            if partial:
                continue
            return None
        cat2_value = raw.get("cat2")
        # 第一层只选主类；第二层只选次类；旧 cat2=主类/空值在目录层归一
        if catalog is not None and not require_secondary:
            cat2_value = None
        elif catalog is not None and isinstance(cat2_value, str) and cat2_value in catalog.primary:
            cat2_value = None
        elif cat2_value in (None, ""):
            cat2_value = raw.get("cat") if require_secondary else None
        action = normalize_action(raw.get("action"))
        valid_cat = _in_cats(raw.get("cat"), catalog)
        if not require_secondary:
            valid_cat2 = True
        elif catalog is not None:
            valid_cat2 = cat2_value is None or cat2_value in {
                c.id for c in catalog.secondary_options(raw.get("cat"))}
        else:
            valid_cat2 = _in_cats(cat2_value)
        if (not valid_cat or not valid_cat2
                or action not in _ACTIONS
                or not isinstance(raw.get("has_ddl"), bool)
                or not isinstance(raw.get("reason"), str)):
            if partial:
                continue
            return None
        is_info, conf = _num01(raw.get("is_info")), _num01(raw.get("confidence"))
        urg = raw.get("urg")
        if is_info is None or conf is None:
            if partial:
                continue
            return None
        if not _is_num(urg) or float(urg) != int(urg) or not 0 <= urg <= 3:
            if partial:
                continue
            return None
        cat, demoted = _demote(raw["cat"], allowed)
        if catalog is not None:
            cat2 = catalog.normalize_secondary(cat, cat2_value)
            if cat2 is None:
                if partial:
                    continue
                return None
        else:
            cat2, _ = _demote(cat2_value, allowed)
            if cat2 == "chat":
                cat2 = cat
        rows[idx] = {"cat": cat, "cat2": cat2, "is_info": is_info, "urg": int(urg),
                     "has_ddl": raw["has_ddl"], "action": action,
                     "confidence": round(conf * (0.8 if demoted else 1.0), 4),
                     "reason": raw["reason"].strip()[:60],
                     "primary_only": bool(catalog is not None and not require_secondary)}
    if not rows or (not partial and len(rows) != expected):
        return None
    return [rows.get(i) for i in range(expected)] if partial else [rows[i] for i in range(expected)]


def review_error_detail(text: str, expected: int, allowed: Optional[set],
                        *, catalog=None, require_secondary: bool = True) -> str:
    """把契约失败定位到字段，供调用流和批次流水显示可行动原因（ADR-041）。"""
    arrays = _review_arrays(text)
    result = next((a for a in arrays if any("cat" in r or "is_info" in r for r in a)), None)
    if result is None and expected == 1:
        m = re.search(r"\{.*\}", text or "", re.S)
        if m:
            try:
                value = json.loads(m.group(0))
                if isinstance(value, dict):
                    result = [value]
            except ValueError:
                pass
    arr = result
    if arr is None:
        return "模型未返回 JSON 数组"
    if len(arr) != expected:
        return f"返回条数不匹配：应为 {expected} 条，实际 {len(arr)} 条"
    issues = []
    for pos, row in enumerate(arr):
        if not isinstance(row, dict):
            issues.append(f"第 {pos + 1} 条不是对象")
            continue
        if row.get("index") != pos:
            issues.append(f"第 {pos + 1} 条 index 无效：{row.get('index')!r}")
        if row.get("cat") not in CATS:
            issues.append(f"第 {pos + 1} 条类别非法：{row.get('cat')!r}")
        cat2 = row.get("cat") if row.get("cat2") == "" else row.get("cat2")
        if require_secondary and not _in_cats(cat2, catalog):
            issues.append(f"第 {pos + 1} 条次类别非法：{row.get('cat2')!r}")
        if "urg" not in row:
            issues.append(f"第 {pos + 1} 条缺少紧急度 urg")
        if normalize_action(row.get("action")) not in _ACTIONS:
            issues.append(f"第 {pos + 1} 条动作非法：{row.get('action')!r}")
    if issues:
        return "模型输出不符合契约：" + "；".join(issues[:3])
    return "模型输出缺少字段或字段类型错误（is_info/confidence/urg/has_ddl/reason）"


def _summarize_batch(text: str) -> dict:
    """调用记录里的批次摘要（不参与判定，只给面板看个大概）。"""
    m = re.search(r"\[[\s\S]*\]", text or "")
    try:
        arr = json.loads(m.group(0)) if m else []
    except ValueError:
        arr = []
    if not isinstance(arr, list):
        arr = []
    first = arr[0] if arr and isinstance(arr[0], dict) else {}
    return {"batch": len(arr), "cat": first.get("cat", ""),
            "is_info": first.get("is_info"), "urg": first.get("urg"),
            "by": "llm"}


# ================================================================ 判定

@dataclass
class Verdict:
    """一条消息经过审核引擎后的判定（JEV / LLM 复核 / 规则兜底共用）。"""
    cat: str
    cat2: str
    is_info: float
    urg: int
    has_ddl: bool
    action: str
    confidence: float = 1.0
    reason: str = ""
    by: str = "jev"                     # jev | big | small | rules
    low_conf: bool = False
    dropped: bool = False
    prob: dict[str, float] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)
    fields: dict[str, Any] = field(default_factory=dict)
    primary_only: bool = False         # 仅主类有效，次类阶段未完成

    def summary(self, title: str = "") -> dict:
        return {"title": title, "cat": self.cat, "cat2": self.cat2,
                "is_info": round(self.is_info, 4), "urg": self.urg,
                "has_ddl": self.has_ddl, "action": self.action,
                "low_conf": self.low_conf, "dropped": self.dropped, "by": self.by,
                "reason": self.reason, "confidence": round(self.confidence, 4)}


@dataclass(frozen=True)
class Dropped:
    """分类器判定"不入库"（JEV is_info 低于阈值或 cat=chat）。"""
    reason: str
    verdict: Verdict


_DEFAULT_URG = {"homework": 2, "exam": 3, "competition": 2, "research": 2,
                "exchange": 2, "lecture": 1, "task": 2, "notice": 1, "chat": 0}
_DEFAULT_ACTION = {"homework": "submit", "exam": "attend", "competition": "signup",
                   "research": "submit", "exchange": "signup", "lecture": "attend",
                   "task": "submit", "notice": "know", "chat": "know"}
_ACTIONS = ("submit", "signup", "attend", "know")
# 模型常用但未写在契约里的"无需行动"同义词；只归一明确的同义动作，未知值仍拒绝
_ACTION_ALIASES = {"none": "know", "read": "know", "view": "know",
                   "acknowledge": "know", "no_action": "know",
                   "check": "know", "review": "know", "confirm": "know",
                   "prepare": "attend", "attend_exam": "attend",
                   "apply": "submit", "fill_form": "submit",
                   "submit_materials": "submit", "submit_documents": "submit",
                   "fill_in": "submit", "complete_form": "submit",
                   "submit_material": "submit", "register": "signup",
                   "participate": "attend", "join": "attend"}


def normalize_action(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    return _ACTION_ALIASES.get(value.strip().lower(), value.strip().lower())


def _title(text: str, n: int = 40) -> str:
    return (text or "").strip().split("\n", 1)[0][:n]


def _chunks(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)]


class ReviewEngine:
    """三条审核工作流的编排与调控入口；后台、Runner、试算与历史重审都走它。"""

    def __init__(self, settings: Settings, *, jev: Optional[JevClient] = None,
                 chat: Optional[dict[str, ChatClient]] = None,
                 telemetry: Optional[Telemetry] = None,
                 groups=None, allow_private: Optional[bool] = None) -> None:
        self.settings = settings
        self.config_dir = Path(settings.config_dir)
        self.tev = telemetry or Telemetry()
        self.jev = jev
        # 大/小模型客户端：没配置的大模型回退到 CHAT_*，小模型回退到大模型
        self.chat: dict[str, ChatClient] = dict(chat or {})
        self.groups = groups
        self._allow_private = allow_private
        self._tree_cache: Optional[tuple[int, TreeConfig]] = None
        self._rules_cache: Optional[tuple[int, Any]] = None
        self._samples_cache: Optional[tuple[int, list[dict]]] = None
        self.sync()

    # ------------------------------------------------------------ 配置与状态

    def cfg(self, draft: Optional[dict] = None) -> dict:
        """当前生效的审核配置；draft 用于试算（未保存的草稿）。"""
        base = load_review_settings(self.config_dir)
        cfg = normalize_settings(_merge(base, draft)) if draft else base
        self.sync(cfg)
        return cfg

    def sync(self, cfg: Optional[dict] = None) -> dict:
        """把配置推给追踪层与客户端：并发、超时、启停、熔断、模型名。

        文件热重载与后台保存都会走到这里，所以改完口径/并发，下一次调用即生效。
        """
        cfg = cfg or load_review_settings(self.config_dir)
        bias = cfg.get("bias") or {}
        self.tev.configure_breaker(bias.get("breaker_failures", 3),
                                   bias.get("breaker_cooldown_sec", 60))
        jev_cfg = cfg.get("jev") or {}
        if self.jev is not None:
            self.jev.set_timeout(jev_cfg.get("timeout_sec", 20))

        self.tev.configure_layer(
            "jev", concurrency=jev_cfg.get("concurrency", 4),
            timeout_sec=jev_cfg.get("timeout_sec", 20),
            enabled=bool(jev_cfg.get("enabled", True)),
            configured=bool(self.jev is not None and self.jev.enabled),
            # 模型 ID 来自 .env 的 JEV_MODEL（ADR-039），这里只透传给面板
            model=str(self.jev.model if self.jev else ""))
        for layer in LLM_LAYERS:
            c = cfg.get(layer) or {}
            client = self.chat.get(layer)
            if client is not None:
                client.set_timeout(c.get("timeout_sec", 60))
                client.temperature = c.get("temperature")
            self.tev.configure_layer(
                layer, concurrency=c.get("concurrency", 2),
                timeout_sec=c.get("timeout_sec", 60),
                enabled=bool(c.get("enabled", True)),
                configured=bool(client is not None and client.enabled),
                model=str(client.model if client else ""))
        return cfg

    def tree(self) -> Optional[TreeConfig]:
        """tree.yml（按 mtime 缓存）；文件缺失或非法返回 None → 走规则兜底。"""
        path = self.config_dir / "tree.yml"
        try:
            mtime = path.stat().st_mtime_ns
        except OSError:
            return None
        if self._tree_cache and self._tree_cache[0] == mtime:
            return self._tree_cache[1]
        try:
            tree = load_tree(path)
        except ConfigError as e:
            print(f"[review] tree.yml 不可用，JEV 分类树停用: {e}")
            return None
        self._tree_cache = (mtime, tree)
        return tree

    def rules(self):
        path = self.config_dir / "classification.yml"
        try:
            mtime = path.stat().st_mtime_ns
        except OSError:
            return load_rules(path)
        if self._rules_cache and self._rules_cache[0] == mtime:
            return self._rules_cache[1]
        rs = load_rules(path)
        self._rules_cache = (mtime, rs)
        return rs

    def allowed_for(self, group_id: str, source: str) -> Optional[set]:
        """来源 / 频道白名单（网站通知不出现 homework）；空表示不限制。"""
        rs = self.rules()
        cats = rs.group_cats.get(group_id) or rs.source_cats.get(source) or ()
        return set(cats) or None

    def category_scope(self, ev: RawEvent, profile=None):
        """合并来源、学院、群默认类别与角色先验，返回 (主类白名单, 次类白名单, 说明)。

        ADR-042：这些配置真正参与模型选项收窄与 state，不再只是后台展示。
        """
        from ..config import parse_category_refs
        allowed = self.allowed_for(ev.group_id, ev.source)
        secondary: dict[str, set[str]] = {}
        notes: list[str] = []
        refs: list[str] = []
        if profile is not None:
            refs.extend(parse_category_refs(getattr(profile, "default_cats", ())))
            role = profile.role_of(ev.sender_id)
            if self.groups is not None:
                refs.extend(parse_category_refs(self.groups.role_prior.get(role, ())))
        # 学院采集配置：web-<key> → colleges.yml
        if ev.group_id.startswith("web-"):
            try:
                raw = yaml.safe_load((self.config_dir / "colleges.yml").read_text(encoding="utf-8")) or {}
                key = ev.group_id[4:]
                college = next((c for c in raw.get("colleges", []) if c.get("key") == key), {})
                if college.get("categories"):
                    college_allowed = set(college["categories"])
                    allowed = college_allowed if allowed is None else allowed & college_allowed
                    notes.append("学院主类范围：" + ",".join(sorted(college_allowed)))
                for parent, ids in (college.get("secondary_categories") or {}).items():
                    secondary.setdefault(parent, set()).update(ids)
                refs.extend(college.get("default_cats") or [])
            except (OSError, yaml.YAMLError, TypeError):
                pass
        for ref in refs:
            parent, _, child = str(ref).partition(":")
            if child:
                secondary.setdefault(parent, set()).add(child)
        if refs:
            primary_refs = {str(r).split(":", 1)[0] for r in refs}
            allowed = primary_refs if allowed is None else allowed & primary_refs
            notes.append("群/角色先验：" + ",".join(sorted(primary_refs)))
        return allowed, secondary, "；".join(notes)

    def scope_allows(self, source: str, cfg: Optional[dict] = None) -> bool:
        bias = (cfg or self.cfg()).get("bias") or {}
        mode = bias.get("scope_mode", "all")
        sources = set(bias.get("scope_sources") or [])
        if mode == "exclude":
            return source not in sources
        if mode == "only":
            return source in sources
        return True

    async def ensure_samples(self, cfg: dict) -> list[dict]:
        """纠偏样本：30 秒内复用，避免每条消息都查库；注入 LLM 复核口径。"""
        bias = cfg.get("bias") or {}
        limit = int(bias.get("sample_limit", 6))
        if (not bias.get("learn_from_review", True) or limit <= 0
                or self._samples_conn is None):
            self._samples_out = []
            return []
        now = time.monotonic()
        if (self._samples_ts and now - self._samples_ts < 30
                and self._samples_limit == limit):
            return self._samples_out
        try:
            self._samples_out = await queries.review_samples(self._samples_conn, limit)
        except Exception as e:                  # 样本是增强，读不到就不注入
            print(f"[review] 读取纠偏样本失败: {e!r}")
            self._samples_out = []
        self._samples_ts, self._samples_limit = now, limit
        return self._samples_out

    def attach_conn(self, conn) -> None:
        """接入数据库连接：纠偏样本与模型调用记录都落到这条连接上。"""
        self._samples_conn = conn
        self.tev.sink = queries.make_call_sink(conn) if conn is not None else None

    # ------------------------------------------------------------ 规则兜底

    def rules_verdict(self, ev: RawEvent, *, reason: str = "") -> Verdict:
        rs = self.rules()
        allowed = self.allowed_for(ev.group_id, ev.source)
        title = ev.text.split("\n", 1)[0]
        allow_body = ev.source != "web_crawl"
        cat, urg, action, _hits = classify_text(
            ev.text, rs, title=title, allow_body=allow_body, allowed=allowed)
        catalog = self.tree().catalog if self.tree() else None
        cat2 = catalog.normalize_secondary(cat, None) if catalog else cat
        deadline, raw = rule_deadline(ev.text)
        fields: dict[str, Any] = {"deadline_src": "regex" if deadline else "none"}
        if deadline:
            fields["deadline"] = deadline
            fields["deadline_raw"] = raw or ""
        return Verdict(cat=cat, cat2=cat2 or cat,
                       is_info=1.0, urg=urg,
                       has_ddl=bool(_HAS_DATE_RE.search(ev.text)), action=action,
                       confidence=0.0, by="rules", low_conf=True,
                       reason=reason or "规则分类（未经模型判定）",
                       calls=["stub"], fields=fields)

    # ------------------------------------------------------------ JEV 判定

    async def jev_verdict(self, ev: RawEvent, cfg: dict, *, tree: TreeConfig,
                          thresholds: Optional[dict] = None,
                          ref: str = "", title: str = "") -> Verdict:
        """L2 根调用 → 阈值丢弃 / 低置信 → L3 分支 → L4 提取。失败抛 JevError。"""
        if self.jev is None:
            raise JevError("JEV 客户端未配置")
        th = thresholds or {"is_info_below": tree.drop_is_info_below,
                            "low_conf_margin": tree.low_conf_margin}
        profile = self.groups.profile_of(ev.group_id) if self.groups else None
        allowed, secondary_scope, scope_note = self.category_scope(ev, profile)
        state = build_state(
            text=ev.text,
            group_name=_group_name(ev, profile),
            kind=getattr(profile, "kind", "") if profile else "web",
            course=getattr(profile, "course", None) if profile else None,
            sender_card=ev.sender_card,
            role=profile.role_of(ev.sender_id) if profile else "unknown",
            preamble=jev_preamble(cfg) + (("\n【分类范围】" + scope_note) if scope_note else ""),
            max_chars=tree.state_max_chars)
        categories = {c.id: (c.label, c.criteria) for c in tree.catalog.primary_options(allowed)}
        questions = root_questions(
            tree.root_questions, categories, allowed,
            is_info_instructions=(cfg.get("jev") or {}).get("is_info_instructions", ""),
            has_ddl_instructions=(cfg.get("jev") or {}).get("has_ddl_instructions", ""))
        if not questions:
            raise JevError("tree.yml 的 root.questions 没有可用的题目")
        res = await self.jev.decide(
            state, questions, stage="root", ref=ref, title=title,
            verdict=lambda r: jev_mod._summary(r.answers))
        a = res.answers
        cat = (a["cat"].choice if "cat" in a and a["cat"].choice else "notice")
        cat, _ = _demote(cat, allowed)
        cat2 = self.tree().catalog.normalize_secondary(cat, None)
        is_info = a["is_info"].noul if "is_info" in a and a["is_info"].noul is not None else 1.0
        urg = urg_level(a["urg"]) if "urg" in a else _DEFAULT_URG.get(cat, 1)
        has_ddl = (a["has_ddl"].noul or 0) >= 0.5 if "has_ddl" in a else \
            bool(_HAS_DATE_RE.search(ev.text))
        action = a["action"].choice if "action" in a and a["action"].choice in _ACTIONS \
            else _DEFAULT_ACTION.get(cat, "know")
        margin = a["cat"].margin() if "cat" in a else 1.0
        low_conf = margin < float(th.get("low_conf_margin", 0.15))
        if abs(is_info - float(th.get("is_info_below", 0.6))) < 0.08:
            low_conf = True
        calls = ["jev:root"]
        fields: dict[str, Any] = {}
        dropped = (is_info < float(th.get("is_info_below", 0.6))
                   or cat in tree.drop_cats)
        verdict = Verdict(
            cat=cat, cat2=cat2, is_info=is_info, urg=urg, has_ddl=has_ddl,
            action=action,
            confidence=(a["cat"].confidence if "cat" in a
                        and a["cat"].confidence is not None else is_info),
            reason=f"JEV 判定（类别边际 {margin:.2f}）", by="jev",
            low_conf=low_conf, dropped=dropped,
            prob=dict(a["cat"].probabilities) if "cat" in a else {},
            calls=calls, fields=fields)
        if dropped:
            return verdict
        # ---- 第二层分类：只在该主类别的次类别集合内选一个（ADR-042） ----
        options = {c.id: c.criteria or c.label
                   for c in tree.catalog.secondary_options(cat)
                   if not secondary_scope.get(cat) or c.id in secondary_scope[cat]}
        sq = jev_mod.secondary_questions(cat, options)
        if sq:
            try:
                sres = await self.jev.decide(state, sq, stage="secondary",
                                             ref=ref, title=title,
                                             verdict=lambda r: jev_mod._summary(r.answers))
                if "cat2" not in sres.answers:
                    raise JevError("次类别响应缺少 cat2")
                chosen = sres.answers["cat2"].choice
                cat2 = self.tree().catalog.normalize_secondary(cat, chosen) or cat2
                calls.append("jev:secondary")
                verdict.low_conf = verdict.low_conf or sres.answers["cat2"].margin() < float(
                    th.get("low_conf_margin", 0.15))
            except (JevError, KeyError) as e:
                print(f"[review] 次类别判定失败（使用默认次类）: {e}")
                verdict.low_conf = True
        verdict.cat2 = cat2 or cat
        # ---- L3 分支：只对通过的消息再问一次，失败只丢分支字段 ----
        branch = next((b for b in tree.branches if cat in b.when_cats), None)
        if branch is not None:
            bq = branch_questions(branch.questions, cat,
                                  bound_course=bool(getattr(profile, "course", None)))
            if bq:
                try:
                    bres = await self.jev.decide(
                        state, bq, stage="branch", ref=ref, title=title,
                        verdict=lambda r: jev_mod._summary(r.answers))
                    calls.append("jev:branch")
                    for name, field_name in jev_mod.BRANCH_FIELDS.items():
                        ans = bres.answers.get(name)
                        if ans is not None and ans.choice:
                            fields[field_name] = ans.choice
                    if "reg_ddl" in bres.answers and bres.answers["reg_ddl"].noul:
                        fields["reg_ddl"] = round(bres.answers["reg_ddl"].noul, 3)
                    if "final_ddl" in bres.answers and bres.answers["final_ddl"].noul:
                        fields["final_ddl"] = round(bres.answers["final_ddl"].noul, 3)
                except JevError as e:
                    print(f"[review] 分支判定失败（只丢分支字段）: {e}")
        # ---- L4：截止时间（规则优先，拿不到再问小模型） ----
        deadline, raw = rule_deadline(ev.text)
        if deadline:
            fields.update(deadline=deadline, deadline_src="regex", deadline_raw=raw or "")
        elif has_ddl and cat in tree.extract_fields:
            await self.extract_fields(ev, cfg, tree, cat, verdict, ref=ref, title=title)
        return verdict

    async def extract_fields(self, ev: RawEvent, cfg: dict, tree: TreeConfig, cat: str,
                             verdict: Verdict, *, ref: str = "", title: str = "") -> None:
        """L4 小模型归一化；模型给的时间不可信时留空并压低置信（绝不写编造的时间）。"""
        fields_wanted = tree.extract_fields.get(cat) or ()
        client = self.chat.get("small")
        if client is None or not client.enabled or not fields_wanted:
            return
        if len(ev.text) > 1500:
            return
        try:
            r = await client.complete(
                EXTRACT_SYSTEM, extract_user(ev.text, cat, fields_wanted),
                stage="extract", ref=ref, title=title,
                verdict=lambda text: {"by": "small", **parse_extract(text)})
        except (ChatError, LayerUnavailable) as e:
            print(f"[review] L4 提取失败: {e}")
            verdict.low_conf = True
            return
        parsed = parse_extract(r.text)
        verdict.calls.append("small:extract")
        if parsed["deadline"]:
            verdict.fields.update(deadline=parsed["deadline"], deadline_src="llm",
                                  deadline_raw=parsed["raw_expr"])
            if parsed["confidence"] < 0.5:
                verdict.low_conf = True
        elif parsed["ok"]:
            verdict.low_conf = True
        for key in ("time", "place", "deadline2"):
            if parsed.get(key):
                verdict.fields[key] = parsed[key]

    # ------------------------------------------------------------ LLM 语义复核

    def _secondary_system(self, cfg: dict, layer: str, catalog, parents=None) -> str:
        parents = list(parents or catalog.primary)
        return build_review_system({**cfg, "bias": {**cfg.get("bias", {}),
                                                   "learn_from_review": False}},
                                   layer, catalog=catalog, secondary_only=True,
                                   samples=[{"cat": p, "text": ""} for p in parents])

    async def _llm_secondary(self, client, cfg, layer, catalog, rows, stage,
                             secondary_scope=None):
        """第二阶段：按 primary 分组，仅在各主类的次类集合内选择。"""
        out: dict[int, str] = {}

        def validate(text: str) -> dict:
            m = re.search(r"\[[\s\S]*\]", text or "")
            if not m and len(rows) == 1:
                m = re.search(r"\{.*\}", text or "", re.S)
            try:
                arr = json.loads(m.group(0)) if m else None
            except ValueError:
                arr = None
            if isinstance(arr, dict) and len(rows) == 1:
                arr = [arr]
            if not isinstance(arr, list) or len(arr) != len(rows):
                raise ChatValidationError("次类别返回条数不匹配")
            seen = set()
            for pos, row in enumerate(arr):
                if not isinstance(row, dict) or row.get("index") != pos or pos in seen:
                    raise ChatValidationError("次类别索引无效或重复")
                seen.add(pos)
                parent = rows[pos]["cat"]
                if row.get("primary") not in (None, parent):
                    raise ChatValidationError(f"次类别主类不匹配：{row.get('primary')!r}")
                options = {c.id for c in catalog.secondary_options(
                    parent, (secondary_scope or {}).get(parent))}
                chosen = catalog.normalize_secondary(parent, row.get("cat2"))
                if chosen is None or row.get("cat2") not in options:
                    raise ChatValidationError(f"次类别 {row.get('cat2')!r} 不属于主类 {parent}")
                out[pos] = chosen
            return {"batch": len(arr), "by": layer, "stage": "secondary"}

        for attempt in (0, 1):
            out.clear()
            try:
                await client.complete(
                    self._secondary_system(cfg, layer, catalog,
                                           sorted({r["cat"] for r in rows})),
                    json.dumps([{"index": i, "primary": r["cat"],
                                 "text": (r.get("text") or "")[:800]}
                                for i, r in enumerate(rows)], ensure_ascii=False),
                    stage="secondary", ref=str(rows[0].get("ref", "")),
                    title=f"{len(rows)} 条 · 次类别判定", validate=validate)
                return dict(out)
            except (ChatError, LayerUnavailable):
                if attempt == 1:
                    return {}
        return {}

    async def llm_review(self, items: list[dict], cfg: dict, layer: str, *,
                         allowed: Optional[set] = None,
                         samples: Optional[list[dict]] = None,
                         stage: str = "review",
                         secondary_scope: Optional[dict] = None,
                         on_batch=None, deep: bool = False) -> list[Optional[dict]]:
        """批量送审并逐条强校验；无效批次重试一次，仍无效则该批结果为 None。

        items: [{"text", "source", "group", "ref", "title"}]
        on_batch: 可选回调 (start, count, parsed_or_None, err) —— 用于任务进度与实时流。
        """
        client = self.chat.get(layer)
        if client is None or not client.enabled:
            raise ChatError(f"{layer} 未配置")
        tree = self.tree()
        catalog = tree.catalog if tree else None
        categories = tree.categories if tree else {}
        system = build_review_system(cfg, layer, categories=categories,
                                     allowed=allowed, samples=samples, catalog=catalog,
                                     deep=deep)
        concurrency = max(1, int((cfg.get(layer) or {}).get("concurrency", 2)))
        out: list[Optional[dict]] = [None] * len(items)
        batches = _chunks(list(range(len(items))), REVIEW_BATCH)

        async def run_one(span: list[int]) -> None:
            payload = [{"index": i, "source": items[i].get("source", ""),
                        "group": items[i].get("group", ""),
                        "text": (items[i].get("text") or "")[:800]} for i in span]

            def validate_batch(text: str) -> dict:
                parsed = parse_review(text, len(span), allowed, catalog,
                                      require_secondary=False, partial=True)
                if parsed is None or not any(parsed):
                    raise ChatValidationError(review_error_detail(
                        text, len(span), allowed, catalog=catalog, require_secondary=False))
                good = sum(row is not None for row in parsed)
                return {"batch": good, "by": layer,
                        "cat": next(row["cat"] for row in parsed if row),
                        "is_info": next(row["is_info"] for row in parsed if row),
                        "partial": good < len(span)}

            err = ""
            for attempt in (0, 1):
                try:
                    r = await client.complete(
                        system, json.dumps(payload, ensure_ascii=False),
                        stage=stage, ref=items[span[0]].get("ref", ""),
                        title=f"{len(span)} 条 · {items[span[0]].get('title', '')}",
                        validate=validate_batch)
                    # complete 内已完成同一份强校验；这里只映射回批次
                    parsed = parse_review(r.text, len(span), allowed, catalog,
                                          require_secondary=False, partial=True)
                    if parsed is not None and any(parsed):
                        # 第二阶段：仅对主类有效的条目判定次类；坏条目不拖垮整批
                        valid = [(j, p) for j, p in zip(span, parsed) if p is not None]
                        rows = [{"cat": p["cat"], "text": items[j].get("text", ""),
                                 "ref": items[j].get("ref", "")}
                                for j, p in valid]
                        secondary = await self._llm_secondary(
                            client, cfg, layer, catalog, rows, "secondary",
                            secondary_scope=secondary_scope)
                        for offset, (j, verdict) in enumerate(valid):
                            if offset in secondary:
                                verdict["cat2"] = secondary[offset]
                                verdict["primary_only"] = False
                            elif catalog is not None:
                                verdict["cat2"] = catalog.default_secondary(verdict["cat"])
                                verdict["primary_only"] = True   # 主类有效，次类待复核
                            out[j] = verdict
                        if on_batch:
                            on_batch(span[0], len(span), parsed, "")
                        return
                    err = review_error_detail(r.text, len(span), allowed,
                                              catalog=catalog, require_secondary=False)
                except (ChatError, LayerUnavailable) as e:
                    err = str(e)
                    if isinstance(e, LayerUnavailable):
                        break                      # 暂停 / 熔断：重试没有意义
                    if isinstance(e, ChatValidationError) and attempt == 0:
                        err += "（将重试一次）"
                    continue
            if on_batch:
                on_batch(span[0], len(span), None, err or "复核失败")

        for wave in _chunks(batches, concurrency):
            await asyncio.gather(*(run_one(span) for span in wave))
        return out

    async def _llm_one(self, ev: RawEvent, cfg: dict, layer: str,
                       allowed: Optional[set], samples: Optional[list[dict]],
                       *, ref: str, title: str, stage: str = "review",
                       secondary_scope: Optional[dict] = None,
                       deep: bool = False
                       ) -> Optional[Verdict]:
        profile = self.groups.profile_of(ev.group_id) if self.groups else None
        scoped_allowed, scoped_secondary, _ = self.category_scope(ev, profile)
        got = await self.llm_review(
            [{"text": ev.text, "source": ev.source,
              "group": _group_name(ev, profile), "group_id": ev.group_id,
              "ref": ref, "title": title}],
            cfg, layer, allowed=scoped_allowed, samples=samples, stage=stage,
            secondary_scope=secondary_scope if secondary_scope is not None else scoped_secondary,
            deep=deep)
        row = got[0] if got else None
        if row is None:
            return None
        return Verdict(cat=row["cat"], cat2=row["cat2"], is_info=row["is_info"],
                       urg=row["urg"], has_ddl=row["has_ddl"], action=row["action"],
                       confidence=row["confidence"], reason=row["reason"], by=layer,
                       low_conf=bool(row.get("primary_only")) or row["confidence"] < float(
                           (cfg.get("bias") or {}).get("confidence_floor", 0.6)),
                       primary_only=bool(row.get("primary_only")),
                       calls=[f"{layer}:{stage}"],
                       fields={"deadline_src": "none"})

    # ------------------------------------------------------------ 编排

    async def classify_pipeline(self, ev: RawEvent, event_id: str,
                                profile_course: Optional[str] = None):
        """完整长流水线：规则初判 → （有 JEV 时）两层分类 → 大/小模型递进深析。"""
        if self.settings.classifier == "tree" and self.tree() is not None:
            return await self.classify(ev, event_id, profile_course)
        cfg = self.cfg()
        await self.ensure_samples(cfg)
        verdict = self.rules_verdict(ev)
        if not self.scope_allows(ev.source, cfg):
            return self._to_event(ev, event_id, verdict, profile_course)
        if verdict.low_conf:
            verdict = await self._deep_review(
                ev, cfg, cfg.get("bias") or {}, ref=event_id, title=_title(ev.text),
                base=verdict, target=(cfg.get("bias") or {}).get("escalate_on_low_conf", "auto"))
        return self._to_event(ev, event_id, verdict, profile_course)

    async def _deep_review(self, ev: RawEvent, cfg: dict, bias: dict, *,
                           ref: str, title: str, base: Optional[Verdict] = None,
                           secondary_scope: Optional[dict] = None,
                           target: Optional[str] = None) -> Optional[Verdict]:
        """低置信/失败后的递进复核：auto = 大模型 → 小模型，直到结论稳定。"""
        target = target or bias.get("escalate_on_low_conf", "auto")
        if target == "none":
            return base
        order = ("big", "small") if target == "auto" else (target,)
        allowed = self.allowed_for(ev.group_id, ev.source)
        verdict = base
        for layer in order:
            client = self.chat.get(layer)
            if client is None or not client.enabled or not (cfg.get(layer) or {}).get("enabled", True):
                continue
            try:
                llm = await self._llm_one(ev, cfg, layer, allowed, self._samples_out,
                                          ref=ref, title=title, stage="deep_review",
                                          secondary_scope=secondary_scope, deep=True)
            except (ChatError, LayerUnavailable) as e:
                print(f"[review] {layer} 深度分析失败，继续递进: {e}")
                continue
            if llm is None:
                continue
            llm.calls = [c.replace(":deep_review", ":review") for c in llm.calls]
            verdict = self._merge_verdict(verdict, llm, bias) if verdict is not None else llm
            if not verdict.low_conf:
                break
        return verdict

    async def classify(self, ev: RawEvent, event_id: str,
                       profile_course: Optional[str] = None):
        """分类器入口（CLASSIFIER=tree）：返回 ClassifiedEvent 或 Dropped。"""
        cfg = self.cfg()
        tree = self.tree()
        bias = cfg.get("bias") or {}
        title = _title(ev.text)
        await self.ensure_samples(cfg)
        if not self.scope_allows(ev.source, cfg) or tree is None:
            return self._to_event(ev, event_id, self.rules_verdict(
                ev, reason="该来源不送审，按规则分类" if tree else "JEV 分类树不可用，按规则分类"),
                profile_course)
        profile = self.groups.profile_of(ev.group_id) if self.groups else None
        _, secondary_scope, _ = self.category_scope(ev, profile)
        thresholds = {"is_info_below": tree.drop_is_info_below,
                      "low_conf_margin": tree.low_conf_margin}
        try:
            verdict = await self.jev_verdict(ev, cfg, tree=tree,
                                             thresholds=thresholds, ref=event_id,
                                             title=title)
        except (JevError, LayerUnavailable) as e:
            print(f"[review] JEV 判定失败，进入递进兜底: {e}")
            verdict = None
            target = bias.get("fallback_on_error", "auto")
            if target in LLM_LAYERS or target == "auto":
                verdict = await self._deep_review(
                    ev, cfg, bias, ref=event_id, title=title,
                    secondary_scope=self.category_scope(ev, self.groups.profile_of(
                        ev.group_id) if self.groups else None)[1], target=target)
            if verdict is None:
                verdict = self.rules_verdict(ev, reason=f"JEV 不可用（{str(e)[:40]}），规则兜底")
            verdict.low_conf = True
            return self._to_event(ev, event_id, verdict, profile_course)

        if verdict.dropped:
            return Dropped(reason=verdict.reason, verdict=verdict)

        if verdict.low_conf:
            verdict = await self._deep_review(
                ev, cfg, bias, ref=event_id, title=title, base=verdict,
                secondary_scope=secondary_scope,
                target=bias.get("escalate_on_low_conf", "auto"))
        await self._maybe_shadow(ev, event_id, verdict)
        return self._to_event(ev, event_id, verdict, profile_course)

    async def _fallback_verdict(self, ev: RawEvent, cfg: dict, bias: dict, *,
                                ref: str, title: str, reason: str,
                                secondary_scope: Optional[dict] = None) -> Optional[Verdict]:
        target = bias.get("fallback_on_error", "small")
        if target in LLM_LAYERS:
            allowed = self.allowed_for(ev.group_id, ev.source)
            try:
                v = await self._llm_one(ev, cfg, target, allowed, self._samples_out,
                                        ref=ref, title=title, stage="review",
                                        secondary_scope=secondary_scope)
            except (ChatError, LayerUnavailable) as e:
                print(f"[review] 兜底复核失败: {e}")
                v = None
            if v is not None:
                v.reason = (v.reason or "") + "（JEV 不可用，复核兜底）"
                v.low_conf = True
                return v
        return self.rules_verdict(ev, reason=f"JEV 不可用（{reason[:40]}），规则兜底")

    @staticmethod
    def _merge_verdict(jev: Verdict, llm: Verdict, bias: dict) -> Verdict:
        """JEV 与复核不一致时按配置取舍；默认保持 JEV 的类别并标低置信。"""
        floor = float(bias.get("confidence_floor", 0.6))
        conflict = bias.get("conflict", "review")
        # 同一主类的复核可补齐信息度/紧急度，即使次类阶段失败也不丢弃有效主类结论
        if llm.cat == jev.cat:
            jev.is_info = llm.is_info
            jev.urg = llm.urg
            jev.has_ddl = llm.has_ddl
            jev.action = llm.action
            jev.cat2 = llm.cat2 or jev.cat2
            jev.confidence = max(jev.confidence, llm.confidence)
            jev.low_conf = llm.low_conf
            jev.primary_only = llm.primary_only
            jev.calls = jev.calls + [c for c in llm.calls if c not in jev.calls]
            jev.fields.update(llm.fields or {})
            jev.reason = f"{jev.reason}；复核一致：{llm.reason}"
            return jev
        if llm.confidence < floor:
            jev.low_conf = True
            return jev
        if conflict == "llm":
            llm.calls = jev.calls + llm.calls
            llm.low_conf = True
            llm.reason = f"复核改判 {jev.cat}→{llm.cat}：{llm.reason}"
            return llm
        jev.low_conf = True
        jev.calls = jev.calls + llm.calls
        jev.reason = f"{jev.reason}；复核认为 {llm.cat}，待人工确认"
        return jev

    async def shadow_for(self, ev: RawEvent, item: ClassifiedEvent,
                         conn=None) -> None:
        """规则树（CLASSIFIER=stub）下的影子抽样入口：按比例送模型，只记录不生效。

        拿来对照"规则 vs 模型"的分歧，零风险地评估换模型能带来多少改判。
        """
        cfg = self.cfg()
        bias = cfg.get("bias") or {}
        if float(bias.get("shadow_rate", 0.0)) <= 0:
            return
        if not self.scope_allows(ev.source, cfg):
            return
        await self.ensure_samples(cfg)
        verdict = Verdict(cat=item.cat, cat2=item.cat2, is_info=item.is_info,
                          urg=item.urg, has_ddl=item.has_ddl, action=item.action,
                          by="rules", low_conf=bool(item.low_conf),
                          calls=list(item.model_calls or []))
        await self._maybe_shadow(ev, item.event_id, verdict)

    async def _maybe_shadow(self, ev: RawEvent, event_id: str, verdict: Verdict) -> None:
        """影子抽样：按比例再判一次，只记录不生效（规则树/新口径的零风险对照）。"""
        cfg = self.cfg()
        bias = cfg.get("bias") or {}
        rate = float(bias.get("shadow_rate", 0.0))
        if rate <= 0 or verdict.by in LLM_LAYERS:
            return
        if secrets.randbelow(1_000_000) / 1_000_000 >= rate:
            return
        layer = bias.get("shadow_layer", "jev")
        try:
            if layer == "jev":
                tree = self.tree()
                if tree is None:
                    return
                shadow = await self.jev_verdict(ev, cfg, tree=tree, ref=event_id,
                                                title=_title(ev.text))
            else:
                shadow = await self._llm_one(ev, cfg, layer,
                                             self.allowed_for(ev.group_id, ev.source),
                                             self._samples_out, ref=event_id,
                                             title=_title(ev.text), stage="review")
        except (JevError, ChatError, LayerUnavailable) as e:
            print(f"[review] 影子判定失败: {e}")
            return
        if shadow is None or self._samples_conn is None:
            return
        try:
            await queries.insert_review_label(
                self._samples_conn, event_id, "shadow", cat=shadow.cat,
                cat2=shadow.cat2, urg=shadow.urg,
                note=f"{layer} 影子判定；当时分类 {verdict.cat}",
                prev_cat=verdict.cat)
        except Exception as e:                  # 影子是旁路，绝不影响主流程
            print(f"[review] 影子记录失败: {e!r}")

    def _to_event(self, ev: RawEvent, event_id: str, v: Verdict,
                  profile_course: Optional[str]) -> ClassifiedEvent:
        fields = v.fields or {}
        deadline = fields.get("deadline")
        return ClassifiedEvent(
            event_id=event_id, groups=[ev.group_id], cat=v.cat, cat2=v.cat2,
            is_info=v.is_info, urg=v.urg, action=v.action, has_ddl=v.has_ddl,
            course=profile_course, scope=fields.get("scope"),
            channel=fields.get("channel"), stage=fields.get("stage"),
            deadline=deadline,
            deadline_src=str(fields.get("deadline_src") or ("regex" if deadline else "none")),
            low_conf=v.low_conf, raw_text=ev.text, model_calls=list(v.calls))

    # ------------------------------------------------------------ 状态与实时

    async def status(self, conn) -> dict:
        """审核页整页数据（较重）：配置、层状态、统计、样本、遥测快照。"""
        cfg = self.cfg()
        thresholds = load_thresholds(self.config_dir)
        tree = self.tree()
        week = int(time.time()) - 7 * 86400
        day = int(time.time()) - 86400
        stats = await queries.review_stats(conn, week)
        feedback = await queries.review_feedback_counts(conn)
        limit = max(1, int((cfg.get("bias") or {}).get("sample_limit", 6)))
        samples = (await queries.review_samples(conn, limit)
                   if (cfg.get("bias") or {}).get("learn_from_review", True) else [])
        calls = await queries.model_call_counts(conn, day)
        stats["calls_24h"] = calls
        pending = stats.get("low_conf_unlocked", 0)
        locked_pending = stats.get("low_conf_locked", 0)
        catalog = tree.catalog if tree else None
        taxonomy = {
            "primary": [{"id": c.id, "label": c.label, "criteria": c.criteria}
                        for c in catalog.primary.values()] if catalog else [],
            "secondary": {p: [{"id": c.id, "label": c.label, "criteria": c.criteria}
                              for c in rows] for p, rows in catalog.secondary.items()}
            if catalog else {},
        }
        return {
            "ok": True, "server_time": time.time(), "taxonomy": taxonomy,
            "classifier": self.settings.classifier,
            "jev_ready": bool(tree is not None and self.jev is not None
                              and self.jev.enabled),
            "settings": cfg, "defaults": default_settings(),
            "models": self._models(cfg), "layers": self.tev.layer_states(),
            "thresholds": thresholds, "stats": stats,
            "telemetry": self.tev.snapshot(),
            "feedback": {"positive": feedback["positive"],
                         "negative": feedback["negative"], "samples": samples},
            "pending_review": pending,
            "pending_review_locked": locked_pending,
        }

    def live(self) -> dict:
        return {"ok": True, "server_time": time.time(), "telemetry": self.tev.snapshot()}

    def _models(self, cfg: dict) -> dict:
        def _host(url: str) -> str:
            from urllib.parse import urlsplit
            try:
                return urlsplit(url).hostname or ""
            except ValueError:
                return ""

        out = {}
        for layer, client in (("jev", self.jev), ("big", self.chat.get("big")),
                              ("small", self.chat.get("small"))):
            key = getattr(client, "api_key", "") if client else ""
            model = client.model if client is not None else ""
            # 密钥只回末四位提示；占位符（如「你的平台密钥」）不含可展示的末四位
            hint = ""
            if key and not key.isascii():
                hint = "密钥格式无效（须为 ASCII）"
            elif key:
                hint = "••••" + key[-4:]
            out[layer] = {"configured": bool(client is not None and client.enabled),
                          "model": model,
                          "host": _host(getattr(client, "base_url", "") if client else ""),
                          "key_hint": hint}
        return out

    # ------------------------------------------------------------ 试算

    async def trial(self, *, layer: str = "auto", draft: Optional[dict] = None,
                    thresholds: Optional[dict] = None,
                    text: Optional[str] = None) -> dict:
        """用当前或草稿口径跑内置样例（或一条自定义消息），返回每条的判定。"""
        cfg = self.cfg(draft)
        th = thresholds or load_thresholds(self.config_dir)
        await self.ensure_samples(cfg)
        wanted = layer if layer in ("jev", "big", "small") else "auto"
        samples = [(text, "qq_group", "试算")] if text and text.strip() else list(TRIAL_SAMPLES)
        job = self.tev.start_job("test", "连通试算", wanted, "test", len(samples))
        results: list[dict] = []
        t0 = time.monotonic()
        try:
            for raw_text, source, group in samples:
                ev = RawEvent(source=source, group_id=group, group_name=group,
                              sender_id="sample", sender_card="示例", msg_id="trial",
                              text=raw_text, ts=int(time.time()))
                title = _title(raw_text)
                started = time.monotonic()
                try:
                    v, prob = await self._trial_one(ev, cfg, th, wanted,
                                                    ref="trial", title=title)
                except (JevError, ChatError, LayerUnavailable) as e:
                    results.append({"title": title, "text": raw_text[:120],
                                    "source": source, "by": wanted, "ms": 0,
                                    "prob": None, "error": str(e), "verdict": None})
                    self.tev.progress(job, done=1, failed=1)
                    continue
                ms = int((time.monotonic() - started) * 1000)
                results.append({"title": title, "text": raw_text[:120],
                                "source": source, "by": v.by, "ms": ms,
                                "prob": prob or None, "verdict": {
                                    "cat": v.cat, "cat2": v.cat2, "is_info": v.is_info,
                                    "urg": v.urg, "has_ddl": v.has_ddl,
                                    "action": v.action, "low_conf": v.low_conf,
                                    "dropped": v.dropped, "confidence": v.confidence,
                                    "reason": v.reason}})
                self.tev.progress(job, done=1, batches=1, ttfb_ms=ms,
                                  events=[v.summary(title)])
            ok = any(r.get("verdict") for r in results)
            model = (self._models(cfg).get(wanted if wanted != "auto" else "jev") or {}).get(
                "model", "")
            return {"ok": ok, "ms": int((time.monotonic() - t0) * 1000),
                    "layer": wanted, "model": model, "results": results,
                    "job_id": job,
                    "error": "" if ok else (results[0].get("error") if results
                                            else "没有可用结果")}
        finally:
            self.tev.finish_job(job)

    async def _trial_one(self, ev: RawEvent, cfg: dict, th: dict, layer: str, *,
                         ref: str, title: str) -> tuple[Verdict, Optional[dict]]:
        tree = self.tree()
        if layer == "jev" or (layer == "auto" and tree is not None):
            if tree is None:
                raise JevError("tree.yml 不可用")
            v = await self.jev_verdict(ev, cfg, tree=tree, thresholds=th,
                                       ref=ref, title=title)
            return v, v.prob
        if layer == "auto":
            layer = "small"
        v = await self._llm_one(ev, cfg, layer,
                                self.allowed_for(ev.group_id, ev.source),
                                self._samples_out, ref=ref, title=title)
        if v is None:
            raise ChatError("模型返回不符合契约")
        return v, None

    # ------------------------------------------------------------ 历史重审

    async def rerun(self, conn, *, mode: str, limit: int, layer: str = "auto",
                    dry_run: bool = False, restore: bool = False) -> str:
        """启动历史重审任务（后台异步跑），返回 job_id。"""
        if mode not in ("low_conf", "recent", "dropped"):
            raise ValueError("重审模式只能是 low_conf / recent / dropped")
        if layer not in ("auto",) + LAYERS:
            raise ValueError("重审层只能是 auto / jev / big / small")
        if self.tev.is_running("rerun"):
            raise ReviewBusy("已有重审任务在执行，请等它结束或先取消")
        cap = min(RERUN_LIMITS[-1], max(1, int(limit)))
        if layer == "jev" and self.tree() is None:
            raise ValueError("tree.yml 不可用，无法用 JEV 重审（可改选 auto 或大/小模型）")
        if mode == "dropped":
            rows = await queries.dropped_events_for_rerun(conn, cap)
        else:
            rows = await queries.items_for_rerun(conn, mode, cap)
        label = {"low_conf": "低置信条目重审", "recent": "最近条目重审",
                 "dropped": "复核被丢弃条目"}[mode]
        batches = (max(1, len(rows) // REVIEW_BATCH + 1)
                   if layer == "auto" or layer in LLM_LAYERS else max(1, len(rows)))
        job = self.tev.start_job("rerun", label, layer, mode, len(rows),
                                 total_batches=batches, dry_run=dry_run)
        asyncio.create_task(self._run_rerun(conn, job, rows, mode=mode, layer=layer,
                                            dry_run=dry_run, restore=restore))
        return job

    async def _run_rerun(self, conn, job: str, rows: list[dict], *, mode: str,
                         layer: str, dry_run: bool, restore: bool) -> None:
        cfg = self.cfg()
        th = load_thresholds(self.config_dir)
        tree = self.tree()
        await self.ensure_samples(cfg)
        error = None
        try:
            chunks = _chunks(rows, REVIEW_BATCH) if layer in LLM_LAYERS else [[r] for r in rows]
            for chunk in chunks:
                if self.tev.job(job) is None or self.tev.job(job).cancelled:
                    error = "已取消"
                    break
                if layer == "auto":
                    await self._rerun_chunk(conn, job, chunk, "auto", cfg, mode,
                                            dry_run, restore)
                elif layer in LLM_LAYERS:
                    use_layer = layer if layer in LLM_LAYERS else "small"
                    await self._rerun_chunk(conn, job, chunk, use_layer, cfg, mode,
                                            dry_run, restore)
                else:
                    for row in chunk:
                        if self.tev.job(job) is None or self.tev.job(job).cancelled:
                            error = "已取消"
                            break
                        await self._rerun_one(conn, job, row, "jev", cfg, mode,
                                              dry_run, restore, tree=tree, thresholds=th)
        except Exception as e:                  # 任务失败要落进流水，别静默
            import traceback
            traceback.print_exc()
            error = f"{type(e).__name__}: {e}"[:160]
            print(f"[review] 重审任务失败: {e!r}")
        finally:
            # 批次级失败（JSON 契约不通过）不抛到任务顶层，但必须写进执行流水，
            # 不能以 error=null 结束（ADR-041）
            cur = self.tev.job(job)
            if error is None and cur is not None and cur.failed and not cur.last_error:
                error = f"{cur.failed} 条复核失败（模型输出未通过契约）"
            self.tev.finish_job(job, error=error)

    def _row_event(self, row: dict) -> RawEvent:
        return RawEvent(
            source=row.get("source") or "qq_group",
            group_id=str(row.get("group_id") or ""),
            group_name=str(row.get("group_name") or ""),
            sender_id=str(row.get("sender_id") or ""),
            sender_card=str(row.get("sender_card") or ""),
            msg_id=str(row.get("event_id") or ""),
            text=str(row.get("raw_text") or ""),
            ts=int(row.get("ts") or 0), at_all=bool(row.get("at_all")))

    async def _rerun_chunk(self, conn, job: str, chunk: list[dict], layer: str,
                           cfg: dict, mode: str, dry_run: bool, restore: bool) -> None:
        if layer == "auto":
            # auto 是完整编排：JEV 或规则初判后，逐条按低置信递进大/小模型。
            # 小批量可避免一次深析请求拖住整批任务，同时保持调用可追踪。
            for row in chunk:
                if self.tev.job(job) is None or self.tev.job(job).cancelled:
                    return
                await self._rerun_one(conn, job, row, "auto", cfg, mode,
                                      dry_run, restore)
            return
        items = [{"text": r.get("raw_text") or "", "source": r.get("source") or "",
                  "group": r.get("group_name") or "", "group_id": r.get("group_id") or "",
                  "ref": r.get("event_id"), "title": _title(r.get("raw_text") or "")}
                 for r in chunk]
        # 不同群/学院的类别范围可能不同，分组后各自构造提示词与校验白名单
        grouped: dict[tuple, list] = {}
        scopes: dict[str, tuple] = {}
        for item, row in zip(items, chunk):
            ev = self._row_event(row)
            profile = self.groups.profile_of(ev.group_id) if self.groups else None
            scoped_allowed, scoped_secondary, _ = self.category_scope(ev, profile)
            scopes[item["ref"]] = (scoped_allowed, scoped_secondary)
            grouped.setdefault((str(scoped_allowed), json.dumps(scoped_secondary, sort_keys=True)), []).append(item)
        parsed: list[Optional[dict]] = [None] * len(chunk)
        for group_items in grouped.values():
            scoped_allowed, scoped_secondary = scopes[group_items[0]["ref"]]
            rows = await self.llm_review(group_items, cfg, layer, allowed=scoped_allowed,
                                         samples=self._samples_out, stage="review",
                                         secondary_scope=scoped_secondary)
            for item, verdict in zip(group_items, rows):
                parsed[next(i for i, r in enumerate(chunk) if r.get("event_id") == item["ref"])] = verdict
        events: list[dict] = []
        changed = failed = 0
        for row, got in zip(chunk, parsed):
            if got is None:
                failed += 1
                continue
            v = Verdict(cat=got["cat"], cat2=got["cat2"], is_info=got["is_info"],
                        urg=got["urg"], has_ddl=got["has_ddl"], action=got["action"],
                        confidence=got["confidence"], reason=got["reason"], by=layer,
                        low_conf=got["confidence"] < float(
                            (cfg.get("bias") or {}).get("confidence_floor", 0.6)),
                        calls=[f"{layer}:review"], fields={})
            changed += await self._apply_row(conn, row, v, mode, dry_run, restore)
            events.append(v.summary(_title(row.get("raw_text") or "")))
        self.tev.progress(job, done=len(chunk), changed=changed, failed=failed,
                          batches=1, events=events)

    async def _rerun_one(self, conn, job: str, row: dict, layer: str, cfg: dict,
                         mode: str, dry_run: bool, restore: bool, *,
                         tree=None, thresholds=None) -> None:
        ev = self._row_event(row)
        title = _title(ev.text)
        th = thresholds or {"is_info_below": 0.6, "low_conf_margin": 0.15}
        try:
            if layer == "auto":
                result = await self.classify_pipeline(ev, str(row.get("event_id")), None)
                if isinstance(result, Dropped):
                    v = result.verdict
                else:
                    v = Verdict(cat=result.cat, cat2=result.cat2, is_info=result.is_info,
                                urg=result.urg, has_ddl=result.has_ddl, action=result.action,
                                low_conf=result.low_conf, dropped=False,
                                reason="按引擎编排递进复核", by="pipeline",
                                calls=list(result.model_calls), fields={
                                    "deadline": result.deadline,
                                    "deadline_src": result.deadline_src,
                                    "channel": result.channel, "scope": result.scope,
                                    "stage": result.stage})
            else:
                v = await self.jev_verdict(ev, cfg, tree=tree, thresholds=th,
                                           ref=str(row.get("event_id")), title=title)
        except (JevError, LayerUnavailable) as e:
            self.tev.progress(job, done=1, failed=1,
                              events=[{"title": title, "cat": "-", "cat2": "-",
                                       "is_info": 0, "urg": 0, "low_conf": True,
                                       "dropped": False, "by": "jev",
                                       "reason": str(e)[:60]}])
            return
        if v.dropped and mode != "dropped":
            self.tev.progress(job, done=1, skipped=1, batches=1,
                              events=[v.summary(title)])
            return
        changed = await self._apply_row(conn, row, v, mode, dry_run, restore)
        self.tev.progress(job, done=1, changed=changed, batches=1,
                          events=[v.summary(title)])

    async def _apply_row(self, conn, row: dict, v: Verdict, mode: str,
                         dry_run: bool, restore: bool) -> int:
        """写回一条重审结论；返回是否发生改判（0/1）。被丢弃的条目单独处理。"""
        event_id = str(row.get("event_id") or "")
        if mode == "dropped":
            if dry_run or not restore or v.dropped:
                return 0
            # 复核认为它是信息：补建条目（不补发推送），供管理员在信息流里看到
            item = self._to_event(self._row_event(row), event_id, v, None)
            await queries.insert_item(conn, item)
            return 1
        changed = int(v.cat != row.get("cat") or v.cat2 != row.get("cat2")
                      or int(v.urg) != int(row.get("urg") or 0))
        if dry_run:
            return changed
        await queries.apply_review(
            conn, event_id, cat=v.cat, cat2=v.cat2, urg=v.urg, is_info=v.is_info,
            low_conf=v.low_conf, action=v.action,
            model_calls=list(row.get("model_calls") or []) + list(v.calls))
        return changed

    # ------------------------------------------------------------ 纠偏

    async def correct(self, conn, event_id: str, *, verdict: str,
                      cat: Optional[str] = None, cat2: Optional[str] = None,
                      urg: Optional[int] = None, note: str = "",
                      apply: bool = False) -> dict:
        """管理员纠偏：判对（锁定）或纠偏（可改判并锁定）。纠偏样本即来源于此。"""
        tree = self.tree()
        catalog = tree.catalog if tree else None
        if verdict not in ("ok", "wrong"):
            raise ValueError("verdict 只能是 ok（判对）或 wrong（纠偏）")
        row = await queries.get_item(conn, event_id)
        if row is None:
            raise ValueError(f"没有这条信息: {event_id}")
        prev_cat = None
        if verdict == "wrong":
            valid_primary = set(catalog.primary) if catalog else set(CATS)
            if cat is not None and cat not in valid_primary:
                raise ValueError(f"未知主类别: {cat}")
            if urg is not None and not 0 <= int(urg) <= 3:
                raise ValueError("紧急度需在 0–3")
            prev_cat = row["cat"]
            final_cat = cat or row["cat"]
            if catalog is not None:
                final_cat2 = catalog.normalize_secondary(final_cat, cat2)
                if final_cat2 is None:
                    raise ValueError(f"次类别 {cat2!r} 不属于主类别 {final_cat}")
            else:
                final_cat2 = (cat2 or final_cat) if cat else (row["cat2"] or final_cat)
            applied = await queries.set_item_review(
                conn, event_id, lock=True, note=note or "",
                cat=final_cat if apply else None,
                cat2=final_cat2 if apply else None,
                urg=int(urg) if (apply and urg is not None) else None)
            if not applied:                      # 条目可能在并发中被删
                raise ValueError("改写失败：条目已不存在")
            await queries.insert_review_label(
                conn, event_id, "review", cat=final_cat, cat2=final_cat2,
                urg=int(urg) if urg is not None else row["urg"], note=note,
                prev_cat=prev_cat)
        else:
            await queries.set_item_review(conn, event_id, lock=True,
                                         note=note or "")
            await queries.insert_review_label(
                conn, event_id, "review", cat=row["cat"], cat2=row["cat2"],
                urg=row["urg"], note=note or "管理员确认无误")
        counts = await queries.review_feedback_counts(conn)
        return {"ok": True, "applied": bool(apply), "prev_cat": prev_cat,
                "cat": row["cat"] if not apply else (cat or row["cat"]),
                "feedback": counts}

    # 纠偏样本与调用落库用的连接（attach_conn 注入；后台每次请求用独立连接）
    _samples_conn: Any = None
    _samples_out: list = []
    _samples_ts: float = 0.0
    _samples_limit: int = 0


def _group_name(ev: RawEvent, profile) -> str:
    if profile is not None and getattr(profile, "name", ""):
        return profile.name
    return ev.group_name or (SOURCE_LABEL.get(ev.source, ev.source))