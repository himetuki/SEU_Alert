"""面向订阅个人的事件简报：小模型优先，大模型兜底。"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from ..contracts import ClassifiedEvent

MIN_LENGTH = 60
MAX_LENGTH = 160
CAT_LABEL = {
    "homework": "作业", "exam": "考试", "competition": "竞赛",
    "research": "科研", "exchange": "国际交流", "lecture": "讲座活动",
    "task": "事务任务", "notice": "通知", "chat": "闲聊",
}

SYSTEM_PROMPT = (
    "你是校园通知的个人简报助手。只根据给定原文、分类和用户偏好写一段简体中文简报，"
    "长度严格为60到160个汉字，不得编造原文没有的事实、日期、地点、课程或要求。"
    "必须说明发生了什么、与用户偏好为何相关、用户需要做什么及截止时间；"
    "原文未明确截止时不得自行推测。不得添加标题、列表、Markdown或解释。"
)


class BriefingEngine:
    """生成个性化简报；缓存键包含事件、用户与偏好，不缓存失败结果。"""

    def __init__(self, chat_clients: dict[str, Any] | None, cfg: Any = None) -> None:
        self.chat_clients = dict(chat_clients or {})
        self.cfg = cfg

    @staticmethod
    def _get(value: Any, name: str, default: Any = None) -> Any:
        if value is None:
            return default
        if isinstance(value, dict):
            return value.get(name, default)
        return getattr(value, name, default)

    def _preferences(self, subscription: Any) -> dict[str, Any]:
        cats = self._get(subscription, "cats", ()) or ()
        inc = self._get(subscription, "inc", ()) or ()
        exc = self._get(subscription, "exc", ()) or ()
        # 兼容尚未扩展的订阅对象，以及动态添加的 keywords/interests 字段。
        keywords = self._get(subscription, "keywords", None)
        interests = self._get(subscription, "interests", None)
        if isinstance(keywords, dict):
            inc = (*inc, *(keywords.get("inc") or ()), *(keywords.get("include") or ()))
            exc = (*exc, *(keywords.get("exc") or ()), *(keywords.get("exclude") or ()))
        elif keywords:
            inc = (*inc, *keywords)
        if interests:
            if isinstance(interests, str):
                interests = (interests,)
            inc = (*inc, *interests)
        return {
            "cats": tuple(str(x) for x in cats),
            "inc": tuple(str(x) for x in inc),
            "exc": tuple(str(x) for x in exc),
            "course": str(self._get(subscription, "course", "") or ""),
        }

    def _user_qq(self, subscription: Any) -> str:
        return str(self._get(subscription, "user_qq", "") or "")

    def _cache_key(self, item: ClassifiedEvent, user_qq: str,
                   preferences: dict[str, Any], event_id: str) -> str:
        encoded = json.dumps(preferences, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), default=str).encode("utf-8")
        digest = hashlib.sha256(encoded).hexdigest()[:16]
        return f"{event_id}\0{user_qq}\0{digest}"

    def _prompt(self, item: ClassifiedEvent, preferences: dict[str, Any]) -> str:
        return (
            "【原始消息】\n" + (item.raw_text or "") + "\n"
            "【分类信息】\n" + json.dumps({
                "类别": CAT_LABEL.get(item.cat, item.cat),
                "次类别": item.cat2 or "",
                "紧急度": f"{item.urg}/3",
                "需要做什么": item.action or "",
                "课程": item.course or "",
                "截止": item.deadline or "原文未明确",
            }, ensure_ascii=False) + "\n"
            "【用户偏好】\n" + json.dumps(preferences, ensure_ascii=False) + "\n"
            "请只输出简报正文。"
        )

    @staticmethod
    def _valid(text: Any) -> str:
        if not isinstance(text, str):
            return ""
        text = text.strip()
        if not MIN_LENGTH <= len(text) <= MAX_LENGTH:
            return ""
        return text

    async def generate(self, item: ClassifiedEvent, subscription: Any = None, *,
                       event_id: str = "") -> str:
        event_id = event_id or item.event_id or ""
        preferences = self._preferences(subscription)
        user_qq = self._user_qq(subscription)
        key = self._cache_key(item, user_qq, preferences, event_id)
        if not hasattr(self, "_cache"):
            self._cache: dict[str, str] = {}
        if key in self._cache:
            return self._cache[key]
        prompt = self._prompt(item, preferences)
        for layer in ("small", "big"):
            client = self.chat_clients.get(layer)
            section = (self.cfg or {}).get(layer) if isinstance(self.cfg, dict) else None
            if client is None or (section and section.get("enabled") is False):
                continue
            try:
                result = await client.complete(SYSTEM_PROMPT, prompt,
                                               stage="brief", ref=event_id)
            except Exception:
                continue
            text = self._valid(getattr(result, "text", result)
                               if not isinstance(result, str) else result)
            if text:
                self._cache[key] = text
                return text
        return ""
