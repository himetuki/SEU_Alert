"""按 tree.yml 驱动的 JEV 分类树（CLASSIFIER=tree，ADR-035）。

分层（docs/architecture.md）：

    L2 根调用 1 次 6 题（is_info / cat / cat2 / urg / has_ddl / action）
    → is_info 低于阈值或 cat ∈ drop_if.cat_in → 丢弃（记 filtered_log，事件仍留档）
    → L3 按 cat 命中分支再问一次封闭集字段（channel / stage / scope …）
    → L4 has_ddl 且规则没拿到截止时间时问小模型归一化

本模块只是分类器契约（`(RawEvent, event_id, course) -> ClassifiedEvent | 丢弃`）的
薄适配层：真正的编排、提示词、阈值、降级与追踪都在 ReviewEngine 里，避免两份实现漂移。
"""

from __future__ import annotations

from typing import Optional

from ..contracts import ClassifiedEvent, RawEvent
from .review import ReviewEngine


class TreeClassifier:
    """把 ReviewEngine.classify 适配成 Runner 需要的分类器（可同步 await）。"""

    def __init__(self, engine: ReviewEngine) -> None:
        self.engine = engine

    async def __call__(self, ev: RawEvent, event_id: str,
                       profile_course: Optional[str] = None):
        """返回 ClassifiedEvent；判定为丢弃时返回 Dropped（Runner 负责记账）。"""
        return await self.engine.classify_pipeline(ev, event_id, profile_course)

    def __repr__(self) -> str:                       # 日志里能看出用的是哪棵树
        return f"TreeClassifier(model={getattr(self.engine.jev, 'model', '-')})"


def build_tree_classifier(engine: ReviewEngine) -> TreeClassifier:
    return TreeClassifier(engine)


def build_pipeline_classifier(engine: ReviewEngine) -> TreeClassifier:
    """Runner 统一入口：规则/JEV 与 LLM 深析组成一条长流水线。"""
    return TreeClassifier(engine)