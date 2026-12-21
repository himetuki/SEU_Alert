"""JEV 决策客户端（ADR-035）：NeoHorse-Jev-4B `POST /v1/decision`（System One 兼容）。

协议（官方 System One，与 docs/classification.md 的请求示例一致）：
    请求  {"model", "state", "questions": {"<题名>": {type, instructions, criteria}}}
    响应  {"model", "answers": {"<题名>": {...}}, "usage": {"input_tokens", "output_tokens"}}
      noul   → {"noul": 0~1}
      choice → {"choice", "probabilities": {选项: 概率}, "confidence"}
      score  → {"score": 等级期望, "probabilities": {"等级编号": 概率}, "confidence"}

纪律（architecture.md「模型接入」）：
- 每次 1~16 题；题数在 1~16 间几乎不增加成本，同一份 state 能一次问完就不拆；
- state 自行截断并加截断标记——上游有输入上限且不会静默截断（长了 422）；
- 429 / 5xx 指数退避；已发出的读超时不自动重发；traceId 留档；
- 相同 state + 题目命中本地缓存直接复用；
- **不信任残缺响应**：缺题、选项落在集合外、概率非法，一律视为本次调用无效。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Optional

import httpx

from ..config import CATS
from ..credentials import clean_api_key
from ._retry import error_text, post_with_retry, trace_of
from .netguard import check_endpoint
from .telemetry import LayerUnavailable, Telemetry

DEFAULT_MODEL = "NeoHorse-Jev-4B"
# 配置里给的就是完整接口地址（如 http://host:3425/v1/systemone），客户端不再拼接（ADR-040）。
# 注意 /v1/decisions（复数）是部分网关的自有接口、题型为 predicate/choice/score，
# 与本项目使用的 noul/choice/score（System One）不兼容。
ENDPOINT_HINT = "请确认 JEV 接口地址是完整的 System One 地址（如 …/v1/systemone）"
MAX_QUESTIONS = 16
_CACHE_MAX = 512

KIND_LABEL = {"course": "课程群", "grade": "年级群", "cadre": "班干部群",
              "class": "班级群", "program": "项目群", "club": "社团群",
              "web": "网站频道", "other": "其他"}

# ---- L2 根调用题干（docs/classification.md「L2 · JEV 根调用」）----
IS_INFO_INSTRUCTIONS = ("是否包含学生需要知晓或采取行动的实质性信息"
                       "（排除寒暄、灌水、纯表情、无实质内容的转发）")
HAS_DDL_INSTRUCTIONS = ("是否包含具体或可推算的截止时间"
                        "（如 11月15日 23:59、本周五前、两周内）")
CAT_INSTRUCTIONS = "这条消息的主要类别"
CAT2_INSTRUCTIONS = "这条消息的次要类别；没有次要类别时选与主类别相同"
URG_INSTRUCTIONS = "这条消息的紧急程度"
URG_LEVELS = ("无时限或闲聊", "本周内需关注", "3 天内需行动", "当天截止或已截止")
ACTION_INSTRUCTIONS = "学生需要采取的行动"
ACTION_CRITERIA = {
    "submit": "需要提交作业/作品/材料",
    "signup": "需要报名或注册",
    "attend": "需要出席或参加",
    "know": "仅需知晓，无需行动",
}

# ---- L3 分支题干：tree.yml 的分支只写题名，题干内置在这里（docs/classification.md「内置题干」）----
BRANCH_QUESTIONS: dict[str, Callable[[], dict]] = {
    "channel": lambda: {"type": "choice",
                        "instructions": "作业或材料通过什么渠道提交",
                        "criteria": {"chaoxing": "学习通 / 超星", "yuketang": "雨课堂",
                                     "email": "电子邮件", "offline": "线下提交或纸质",
                                     "other": "其他渠道或未说明"}},
    "exam_type": lambda: {"type": "choice",
                          "instructions": "这是什么类型的考试",
                          "criteria": {"final": "期末考试", "midterm": "期中考试",
                                       "makeup": "补考或缓考", "cet": "四六级等全国等级考试",
                                       "other": "其他考试"}},
    "reg_ddl": lambda: {"type": "noul", "instructions": "消息是否给出了报名截止时间"},
    "final_ddl": lambda: {"type": "noul",
                          "instructions": "消息是否给出了作品或成果的提交截止时间"},
    "team": lambda: {"type": "noul", "instructions": "是否要求或允许组队参加"},
    "stage": lambda: {"type": "choice",
                      "instructions": "这条消息处于项目流程的哪个阶段",
                      "criteria": {"announce": "立项发布或申报通知", "topic": "选题申报",
                                   "opening": "开题", "midterm": "中期检查",
                                   "closing": "结题答辩", "score": "分数或结果公告"}},
    "program_type": lambda: {"type": "choice",
                             "instructions": "属于哪类国际交流项目",
                             "criteria": {"exchange": "交换项目", "visiting": "访学",
                                          "conference": "国际会议",
                                          "scholarship": "奖学金", "other": "其他"}},
    "eligibility": lambda: {"type": "noul",
                            "instructions": "是否限定了申请者的年级或专业"},
    "format": lambda: {"type": "choice",
                       "instructions": "活动以什么形式举行",
                       "criteria": {"online": "线上", "offline": "线下",
                                    "hybrid": "线上线下结合", "unknown": "未说明"}},
    "signup": lambda: {"type": "noul", "instructions": "是否需要报名才能参加"},
    "form_channel": lambda: {"type": "choice",
                             "instructions": "信息或材料通过什么渠道收集",
                             "criteria": {"jielong": "群接龙", "wenjuanxing": "问卷星或问卷",
                                          "email": "电子邮件", "offline": "线下",
                                          "other": "其他渠道"}},
    "scope": lambda: {"type": "choice",
                      "instructions": "这条通知面向什么范围",
                      "criteria": {"school": "全校", "grade": "年级", "class": "班级或课程"}},
}
# 只对特定类别才有意义的题（如 exam_type 仅 exam）
BRANCH_ONLY: dict[str, set[str]] = {"exam_type": {"exam"}, "channel": {"homework", "exam"}}
# 分支答案写入 ClassifiedEvent 的哪个字段
BRANCH_FIELDS: dict[str, str] = {"channel": "channel", "stage": "stage", "scope": "scope"}


class JevError(Exception):
    def __init__(self, message: str, status: int = 0, trace_id: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.trace_id = trace_id


@dataclass(frozen=True)
class Answer:
    kind: str                                   # noul | choice | score
    probabilities: dict[str, float]
    noul: Optional[float] = None
    choice: Optional[str] = None
    score: Optional[float] = None
    confidence: Optional[float] = None

    def top2(self) -> tuple[float, float]:
        """概率最高的两项（noul 取 成立 / 不成立）。"""
        if self.kind == "noul":
            return (self.noul or 0.0), 1.0 - (self.noul or 0.0)
        vals = sorted(self.probabilities.values(), reverse=True)
        return (vals[0] if vals else 0.0), (vals[1] if len(vals) > 1 else 0.0)

    def margin(self) -> float:
        top, second = self.top2()
        return top - second


@dataclass(frozen=True)
class JevResult:
    answers: dict[str, Answer]
    model: str
    latency_ms: int = 0
    in_tokens: int = 0
    out_tokens: int = 0
    trace_id: str = ""
    raw: Optional[dict] = None
    cached: bool = False


# ---------------------------------------------------------------- 题目与 state

def noul(instructions: str) -> dict:
    return {"type": "noul", "instructions": instructions}


def choice(instructions: str, criteria: dict) -> dict:
    return {"type": "choice", "instructions": instructions, "criteria": dict(criteria)}


def score(instructions: str, criteria: tuple | list) -> dict:
    return {"type": "score", "instructions": instructions, "criteria": list(criteria)}


def allowed_cats(categories: dict[str, tuple[str, str]],
                 allowed: Optional[set | tuple | list]) -> list[str]:
    """类别选项集 = tree.yml 定义的类别 ∩ 来源/频道白名单（网站通知不出现 homework）。"""
    cats = [c for c in categories if allowed is None or c in set(allowed)]
    return cats


def root_questions(names, categories: dict[str, tuple[str, str]],
                   allowed=None, *, is_info_instructions: str = "",
                   has_ddl_instructions: str = "",
                   instructions: Optional[dict] = None,
                   secondary_options: Optional[dict[str, str]] = None) -> dict:
    """按 tree.yml 的 root.questions 组装 L2 题目；未知题名跳过，最多 16 题。

    ADR-042：根调用只选主类别；次类别由 secondary_questions 单独一问。
    secondary_options 为兼容旧测试/调用方保留，但不再用于 cat2。
    """
    cats = allowed_cats(categories, allowed)
    criteria = {c: (categories[c][1] or categories[c][0]) for c in cats}
    extra = instructions or {}
    table: dict[str, Callable[[], dict]] = {
        "is_info": lambda: noul(is_info_instructions or IS_INFO_INSTRUCTIONS),
        "cat": lambda: choice(extra.get("cat") or CAT_INSTRUCTIONS, criteria),
        "urg": lambda: score(extra.get("urg") or URG_INSTRUCTIONS, URG_LEVELS),
        "has_ddl": lambda: noul(has_ddl_instructions or HAS_DDL_INSTRUCTIONS),
        "action": lambda: choice(extra.get("action") or ACTION_INSTRUCTIONS,
                                 ACTION_CRITERIA),
    }
    out: dict[str, dict] = {}
    for name in names:
        build = table.get(str(name))
        if build is not None and len(out) < MAX_QUESTIONS:
            out[str(name)] = build()
    return out


def secondary_questions(cat: str, options: dict[str, str]) -> dict:
    """第二层：只列该主类别下的次类别（≤16）。"""
    if len(options) > MAX_QUESTIONS:
        raise JevError(f"{cat} 的次类别超过 {MAX_QUESTIONS} 个")
    if not options:
        return {}
    return {"cat2": choice(f"这条消息在「{cat}」下的具体次类别", options)}


def branch_questions(names, cat: str, *, bound_course: bool = False) -> dict:
    """按 cat 命中的分支组装 L3 题目：跳过内置表里没有的、以及对该类别不适用的题。"""
    out: dict[str, dict] = {}
    for name in names:
        name = str(name)
        if name not in BRANCH_QUESTIONS:
            continue
        only = BRANCH_ONLY.get(name)
        if only and cat not in only:
            continue
        if len(out) >= MAX_QUESTIONS:
            break
        out[name] = BRANCH_QUESTIONS[name]()
    return out


def truncate_state(text: str, max_chars: int) -> str:
    max_chars = max(200, int(max_chars))
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "…[已截断]"


def build_state(*, text: str, group_name: str = "", kind: str = "",
                course: Optional[str] = None, sender_card: str = "",
                role: str = "", preamble: str = "", max_chars: int = 1500) -> str:
    """state 模板：【审核口径】…【群：…（画像：…）】【发送者：…（角色）】正文。

    画像写进 state 当 JEV 的上下文；课程群已绑课程时 JEV 知道语境。
    """
    parts: list[str] = []
    if preamble:
        parts.append(f"【审核口径】{preamble}")
    if group_name:
        profile = KIND_LABEL.get(kind, kind) or "未配置画像"
        if course:
            profile += f"·绑定课程 {course}"
        parts.append(f"【群：{group_name}（画像：{profile}）】")
    if sender_card:
        parts.append(f"【发送者：{sender_card}（{role or 'unknown'}）】")
    return truncate_state("".join(parts) + (text or ""), max_chars)


# ---------------------------------------------------------------- 响应解析

def _num(v: Any) -> Optional[float]:
    """只接受真正的数值；布尔、字符串（"0.9"）、NaN 一律不算。"""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _probs(raw: Any, name: str) -> dict[str, float]:
    if not isinstance(raw, dict) or not raw:
        raise JevError(f"JEV 题 {name} 缺少 probabilities")
    out: dict[str, float] = {}
    for k, v in raw.items():
        n = _num(v)
        if n is None or n < 0:
            raise JevError(f"JEV 题 {name} 的概率不是合法数值")
        out[str(k)] = n
    return out


def parse_answers(data: Any, questions: dict) -> dict[str, Answer]:
    """逐题强校验；任何一题残缺都抛 JevError（调用方走降级链，不硬判）。"""
    answers = data.get("answers") if isinstance(data, dict) else None
    if not isinstance(answers, dict):
        raise JevError("JEV 响应缺少 answers")
    out: dict[str, Answer] = {}
    for name, q in questions.items():
        a = answers.get(name)
        if not isinstance(a, dict):
            raise JevError(f"JEV 响应缺少题 {name}")
        kind = q.get("type")
        if kind == "noul":
            v = _num(a.get("noul"))
            if v is None or not 0.0 <= v <= 1.0:
                raise JevError(f"JEV 题 {name} 的 noul 不是 0~1 的数值")
            out[name] = Answer("noul", {}, noul=v)
        elif kind == "choice":
            options = q.get("criteria") or {}
            picked = a.get("choice")
            if not isinstance(picked, str) or picked not in options:
                raise JevError(f"JEV 题 {name} 的 choice 不在选项内")
            conf = _num(a.get("confidence"))
            out[name] = Answer("choice", _probs(a.get("probabilities"), name),
                               choice=picked,
                               confidence=conf if 0.0 <= (conf or 0) <= 1.0 else None)
        elif kind == "score":
            top = len(q.get("criteria") or ()) - 1
            v = _num(a.get("score"))
            if v is None or not -0.5 <= v <= top + 0.5:
                raise JevError(f"JEV 题 {name} 的 score 超出等级范围")
            conf = _num(a.get("confidence"))
            out[name] = Answer("score", _probs(a.get("probabilities"), name),
                               score=v,
                               confidence=conf if 0.0 <= (conf or 0) <= 1.0 else None)
        else:
            raise JevError(f"JEV 题 {name} 的题型未知: {kind}")
    return out


@asynccontextmanager
async def _no_track():
    yield None


class JevClient:
    def __init__(self, base_url: str, api_key: str, model: str = DEFAULT_MODEL, *,
                 timeout: float = 20.0, client: Optional[httpx.AsyncClient] = None,
                 telemetry: Optional[Telemetry] = None,
                 allow_private: Optional[bool] = None) -> None:
        self.base_url = (base_url or "").strip()   # 完整接口地址，不再拼接（ADR-040）
        self.api_key = clean_api_key(api_key)
        self.model = model
        self.timeout = timeout
        self._client = client
        self._owns_client = client is None
        self.telemetry = telemetry
        self._allow_private = allow_private
        self.retries = 2
        self.sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
        self._cache: "OrderedDict[str, JevResult]" = OrderedDict()

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.base_url)

    def set_timeout(self, timeout: float) -> None:
        self.timeout = float(timeout)
        if self._client is not None:
            self._client.timeout = timeout

    async def _ac(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    def endpoint(self) -> str:
        return self.base_url

    @staticmethod
    def _cache_key(state: str, questions: dict) -> str:
        blob = json.dumps([state, questions], ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    async def decide(self, state: str, questions: dict, *, stage: str = "root",
                     ref: str = "", title: str = "",
                     verdict: Any = None) -> JevResult:
        """一次决策调用（1~16 题）；返回逐题答案。残缺响应抛 JevError。"""
        if not self.enabled:
            raise JevError("JEV 客户端未配置：请在「配置概览 → 模型」填写真实 API Key（不能使用模板占位值）与完整接口地址")
        if not questions or len(questions) > MAX_QUESTIONS:
            raise JevError(f"题数须在 1~{MAX_QUESTIONS} 之间，当前 {len(questions)}")
        key = self._cache_key(state, questions)
        hit = self._cache.get(key)
        if hit is not None:
            self._cache.move_to_end(key)
            if self.telemetry is not None:
                self.telemetry.note_cache("jev", stage, self.model, ref=ref, title=title,
                                          verdict=_summary(hit.answers))
            return JevResult(answers=dict(hit.answers), model=hit.model, cached=True)

        url = self.endpoint()
        await check_endpoint(url, allow_private=self._allow_private)
        track = (self.telemetry.track("jev", stage, self.model, ref=ref, title=title,
                                      endpoint="jev", questions=len(questions),
                                      state_hash=key[:16])
                 if self.telemetry is not None else _no_track())
        t0 = time.monotonic()
        try:
            async with track as rec:
                client = await self._ac()
                headers = {"Authorization": f"Bearer {self.api_key}"}
                body = {"model": self.model, "state": state, "questions": questions}
                try:
                    resp, ttfb = await post_with_retry(
                        client, url, body, headers, retries=self.retries, sleep=self.sleep)
                except httpx.ConnectError as e:
                    raise JevError(f"无法连接 JEV 端点: {e!r}") from e
                except (httpx.HTTPError, UnicodeError, ValueError) as e:
                    # 含读超时：不自动重发；错误中不得回显密钥
                    message = str(e).replace(self.api_key, "***") if self.api_key else str(e)
                    raise JevError(f"JEV 请求失败: {message}") from e
                if rec is not None:
                    rec.ttfb_ms = ttfb
                if resp.status_code != 200:
                    msg = error_text(resp.status_code, resp)
                    if resp.status_code == 404:
                        msg += f"（{ENDPOINT_HINT}）"
                    raise JevError(msg, resp.status_code, trace_of(resp))
                data = resp.json()
                answers = parse_answers(data, questions)      # 残缺即抛
                usage = data.get("usage") or {}
                in_tok = _num(usage.get("input_tokens"))
                if in_tok is None:                            # 网关的回退计费口径
                    details = usage.get("input_details") or {}
                    in_tok = _num(details.get("expanded_tokens"))
                out_tok = _num(usage.get("output_tokens")) or 0
                trace = trace_of(resp)
                result = JevResult(answers=answers,
                                   model=str(data.get("model") or self.model),
                                   in_tokens=int(in_tok or 0), out_tokens=int(out_tok),
                                   trace_id=trace, raw=data)
                if rec is not None:
                    rec.in_tokens, rec.out_tokens = result.in_tokens, result.out_tokens
                    rec.trace_id, rec.resp = trace, data
                    summary = verdict(result) if callable(verdict) else None
                    rec.verdict = summary if isinstance(summary, dict) else _summary(answers)
                self._cache[key] = result
                self._cache.move_to_end(key)
                while len(self._cache) > _CACHE_MAX:
                    self._cache.popitem(last=False)
                return JevResult(answers=dict(answers), model=result.model,
                                 latency_ms=int((time.monotonic() - t0) * 1000),
                                 in_tokens=result.in_tokens, out_tokens=result.out_tokens,
                                 trace_id=trace, raw=data)
        except LayerUnavailable:
            raise JevError(f"JEV 当前不可用（已暂停 / 熔断 / 未配置）") from None


def _summary(answers: dict[str, Answer]) -> dict:
    """调用记录里的通用判定摘要（不含阈值语义，仅原样呈现模型答案）。"""
    out: dict[str, Any] = {}
    a = answers.get("is_info")
    if a is not None and a.noul is not None:
        out["is_info"] = round(a.noul, 4)
    for name in ("cat", "cat2", "action", "channel", "stage", "scope", "exam_type",
                 "format", "program_type", "form_channel"):
        a = answers.get(name)
        if a is not None and a.choice:
            out[name] = a.choice
    a = answers.get("urg")
    if a is not None and a.score is not None:
        out["urg"] = round(a.score, 2)
    return out


def urg_level(answer: Answer) -> int:
    """score 的等级期望 → 0~3 的整数紧急度（四舍五入后夹紧）。"""
    if answer.score is None:
        return 0
    return int(min(3, max(0, round(answer.score))))


__all__ = [
    "ACTION_CRITERIA", "BRANCH_FIELDS", "BRANCH_ONLY", "BRANCH_QUESTIONS",
    "DEFAULT_MODEL", "HAS_DDL_INSTRUCTIONS", "IS_INFO_INSTRUCTIONS", "URG_LEVELS",
    "Answer", "JevClient", "JevError", "JevResult", "allowed_cats", "branch_questions",
    "build_state", "choice", "noul", "parse_answers", "root_questions", "score",
    "truncate_state", "urg_level",
]
