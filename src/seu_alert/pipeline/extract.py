"""截止时间提取（L4，ADR-035）：规则兜底在前，小模型归一化在后。

DDL 规则兜底先跑：正则找「11月15日 23:59」「2026-11-15」这类**绝对**日期时间，
直接拼成带 +08:00 的 ISO8601，命中即 `deadline_src=regex`，不花模型调用。
**提取不到就只推原文 + 紧急度，不硬猜**——猜错的截止时间比没有更糟；
「本周五前」这类相对表述语义含糊（周五 00:00 还是 23:59？），规则层不碰，
留给 L4 小模型，且模型给的值必须能解析、落在合理区间才会被采用。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

CST = timezone(timedelta(hours=8))
_MAX_AHEAD_DAYS = 400          # 截止时间不会在一年多以后
_REASONABLE_PAST_DAYS = 1      # 容忍时区与跨日造成的"刚刚过去"

# 11月15日 / 2026年11月15日 / 2026-11-15 / 2026.11.15 / 2026/11/15
_DATE = re.compile(
    r"(?:(?P<y>20\d{2})[年./-])?(?P<m>\d{1,2})月(?P<d>\d{1,2})日?"
    r"|(?P<y2>20\d{2})[-/.](?P<m2>\d{1,2})[-/.](?P<d2>\d{1,2})(?!\d)")
# 日期之后：可选的「(周五)」再跟时间 14:00 / 14:00:00 / 14：00
_AFTER_DATE = re.compile(
    r"^\s*(?:[（(][^（）()]{0,12}[）)])?\s*(?P<h>\d{1,2})[:：](?P<mi>\d{2})(?:[:：]\d{2})?(?!\d)")

EXTRACT_SYSTEM = (
    "你是校园通知的字段提取助手。根据给出的通知原文提取时间与地点字段。"
    "只依据原文，不要编造；原文没有的字段填 null 或空串。"
    '只输出一行 JSON，形如 {"deadline": "2026-11-15T23:59:00+08:00 或 null", '
    '"deadline2": "另一个截止时间（如竞赛的作品提交截止），没有则 null", '
    '"time": "活动时间的原文表述，没有则空串", "place": "活动地点的原文表述，没有则空串", '
    '"raw_expr": "截止时间在原文中的表述", "confidence": 0.0到1.0}。'
    "不要输出任何其他文字。"
)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def to_cst(dt: datetime) -> Optional[datetime]:
    """把任意 datetime 归一到 +08:00；越界或无效返回 None。"""
    try:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=CST)
        return dt.astimezone(CST)
    except (ValueError, OverflowError):
        return None


def reasonable(dt: datetime, now: datetime) -> bool:
    """截止时间应落在 [昨天, 一年多以后]；太远的过去或未来多半是解析错了。"""
    delta = dt - now
    return -timedelta(days=_REASONABLE_PAST_DAYS) <= delta <= timedelta(days=_MAX_AHEAD_DAYS)


def _make(y: int, m: int, d: int, h: int, mi: int) -> Optional[datetime]:
    try:
        return datetime(y, m, d, h, mi, tzinfo=CST)
    except ValueError:
        return None


def rule_deadline(text: str, now: Optional[datetime] = None
                  ) -> tuple[Optional[str], Optional[str]]:
    """规则提取绝对截止时间；返回 (ISO8601 或 None, 原文表述 或 None)。

    缺年份按「不早于昨天」取今年或明年——截止时间总在未来，所以 12 月看到
    「1月5日」指的是明年。多个日期取第一个落在合理区间内的。
    """
    now = to_cst(now) if now is not None else datetime.now(CST)
    for m in _DATE.finditer(text or ""):
        if m.group("m"):
            y, mo, d = m.group("y"), int(m.group("m")), int(m.group("d"))
            explicit_year = y is not None
            year = int(y) if explicit_year else now.year
            raw = m.group(0)
        else:
            y, mo, d = m.group("y2"), int(m.group("m2")), int(m.group("d2"))
            explicit_year, year, raw = True, int(y), m.group(0)
        hour, minute = 23, 59
        tail = text[m.end():m.end() + 24]
        tm = _AFTER_DATE.match(tail)
        if tm and int(tm.group("h")) <= 23 and int(tm.group("mi")) <= 59:
            hour, minute = int(tm.group("h")), int(tm.group("mi"))
            raw = raw + tail[:tm.end()].strip()
        dt = _make(year, mo, d, hour, minute)
        if dt is None:
            continue
        if not explicit_year and dt < now - timedelta(days=_REASONABLE_PAST_DAYS):
            dt = _make(year + 1, mo, d, hour, minute)
        if dt is not None and reasonable(dt, now):
            return _iso(dt), raw.strip()
    return None, None


def parse_iso(value, now: Optional[datetime] = None) -> Optional[str]:
    """把模型给出的时间表述解析并校验成 ISO8601；不可信则返回 None。

    接受带/不带时区、带/不带时间的 ISO 写法；仍解析不了时，把它当原文表述
    再走一次规则提取。
    """
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    now = to_cst(now) if now is not None else datetime.now(CST)
    # 统一成 ISO 写法再解析：2026年11月15日 23:59 → 2026-11-15 23:59
    cand = (raw.replace("年", "-").replace("月", "-").replace("日", "")
               .replace("/", "-").replace("：", ":"))
    cand = re.sub(r"\s+", " ", cand).strip()
    dt: Optional[datetime]
    try:
        dt = to_cst(datetime.fromisoformat(cand))
    except ValueError:
        dt = None
    if dt is None:
        return rule_deadline(raw, now)[0]       # 解析不了：把它当原文表述再走规则
    if dt.hour == 0 and dt.minute == 0 and not re.search(r"[T ]0?0:0?0", cand):
        dt = dt.replace(hour=23, minute=59)     # 只给了日期：按当天 23:59 截止
    return _iso(dt) if reasonable(dt, now) else None


def extract_user(text: str, cat: str, fields: tuple[str, ...] | list[str]) -> str:
    """L4 的 user 消息：原文（截断）+ 类别 + 需要的字段名。"""
    want = "、".join(fields) if fields else "deadline"
    body = (text or "")[:1500]
    return f"通知原文：\n{body}\n\n类别：{cat}\n需要提取的字段：{want}"


def parse_extract(text: str, now: Optional[datetime] = None) -> dict:
    """解析并校验 L4 输出。任何不可信的部分都丢弃，绝不写入编造的时间。

    返回 {"deadline": iso|None, "raw_expr": str, "confidence": 0~1,
          "time": str, "place": str, "deadline2": iso|None, "ok": bool}
    """
    out = {"deadline": None, "deadline2": None, "raw_expr": "", "time": "",
           "place": "", "confidence": 0.0, "ok": False}
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return out
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return out
    if not isinstance(data, dict):
        return out
    out["ok"] = True
    now_ = to_cst(now) if now is not None else datetime.now(CST)
    out["deadline"] = parse_iso(data.get("deadline"), now_)
    out["deadline2"] = parse_iso(data.get("deadline2"), now_)
    for key in ("raw_expr", "time", "place"):
        v = data.get(key)
        out[key] = str(v).strip()[:60] if isinstance(v, str) else ""
    conf = data.get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        conf = 0.5
    out["confidence"] = float(min(1.0, max(0.0, conf)))
    return out
