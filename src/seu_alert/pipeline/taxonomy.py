"""两层类别目录（ADR-042）：主类别 → 次类别，供模型、规则、学院与角色先验共用。

唯一权威：``config/tree.yml`` 的 ``categories``（主类）与 ``secondary_categories``（次类）。
主类别保持原有 9 个 ID，避免历史数据、订阅与规则分类器失效；次类别挂在主类别下，
每层每次模型分类最多 16 个选项（JEV 限制）。同主类别内 ID 唯一，不同主类别的
次类别集合不得完全相同。旧配置缺少次类别时自动生成有意义的默认次类。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from ..config import CATS, ConfigError, load_yaml

MAX_OPTIONS = 16


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    criteria: str = ""


@dataclass(frozen=True)
class CategoryCatalog:
    primary: dict[str, Category]
    secondary: dict[str, tuple[Category, ...]]

    def primary_options(self, allowed: Optional[Iterable[str]] = None) -> list[Category]:
        allow = set(allowed) if allowed else None
        return [self.primary[c] for c in self.primary
                if allow is None or c in allow]

    def secondary_options(self, primary: str,
                          allowed: Optional[Iterable[str]] = None) -> list[Category]:
        rows = list(self.secondary.get(primary, ()))
        if allowed is not None:
            allow = set(allowed)
            rows = [c for c in rows if c.id in allow]
        return rows

    def default_secondary(self, primary: str) -> Optional[str]:
        rows = self.secondary.get(primary) or ()
        return rows[0].id if rows else None

    def normalize_secondary(self, primary: str, value) -> Optional[str]:
        """校验次类别归属；空值与旧数据 cat2=主类别 映射到默认次类别。"""
        options = self.secondary.get(primary) or ()
        ids = {c.id for c in options}
        if value in ids:
            return str(value)
        if value in (None, "", primary):
            return self.default_secondary(primary)
        return None

    def labels(self) -> dict[str, str]:
        out = {c.id: c.label for c in self.primary.values()}
        for rows in self.secondary.values():
            out.update({c.id: c.label for c in rows})
        return out


# 默认次类别：每类都有独立集合，不复制其它主类别的整套次类。
_DEFAULT_SECONDARY: dict[str, tuple[tuple[str, str, str], ...]] = {
    "homework": (
        ("problem_set", "习题作业", "习题册、课后习题与在线练习"),
        ("lab_report", "实验报告", "课程实验、实验数据与报告提交"),
        ("course_paper", "课程论文", "课程论文、调研报告与课程设计"),
    ),
    "exam": (
        ("midterm", "期中考试", "期中考试安排、范围与考场"),
        ("final", "期末考试", "期末考试安排、范围与考场"),
        ("makeup", "补考缓考", "补考、缓考与重修考试"),
        ("cet", "四六级考试", "大学英语四六级等等级考试"),
    ),
    "competition": (
        ("registration", "竞赛报名", "竞赛发布、报名与组队"),
        ("preliminary", "初赛复赛", "竞赛初赛、复赛与选拔"),
        ("finals", "决赛答辩", "竞赛决赛、路演与答辩"),
        ("results", "竞赛结果", "竞赛获奖、排名与结果公示"),
    ),
    "research": (
        ("project_apply", "立项申报", "SRTP、大创等项目立项与选题"),
        ("project_midterm", "中期检查", "项目中期进展与检查"),
        ("project_closing", "结题验收", "项目结题、答辩与成果验收"),
        ("funding", "经费报销", "科研经费、报销与材料提交"),
    ),
    "exchange": (
        ("exchange_program", "交换访学", "校际交换、访学与联合培养"),
        ("international_conference", "国际会议", "国际会议投稿、参会与日程"),
        ("scholarship", "涉外奖学金", "国际交流与海外学习奖学金"),
        ("overseas_study", "留学项目", "留学宣讲、申请与行前准备"),
    ),
    "lecture": (
        ("academic_lecture", "学术讲座", "学术报告、名家讲堂与研讨会"),
        ("club_event", "社团活动", "社团招新、演出与文体活动"),
        ("sports_event", "体育赛事", "运动会、赛事观摩与集合"),
        ("volunteer", "志愿活动", "志愿服务、献血与公益活动"),
    ),
    "task": (
        ("form_fill", "填表收集", "信息收集、问卷、接龙与截图上报"),
        ("meeting_checkin", "会议签到", "班会、团课与会议签到"),
        ("material_submit", "材料提交", "报名表、申请材料与评审材料提交"),
        ("course_selection", "选课退课", "选课、退课与课程调整"),
    ),
    "notice": (
        ("schedule_notice", "日程通知", "放假、调课、值班与场馆安排"),
        ("utilities_notice", "后勤通知", "停水、停电、维修与校园保障"),
        ("publicity", "公示名单", "公示、名单、获奖与评审结果"),
        ("news_report", "新闻纪实", "校园新闻、工作报道与活动回顾"),
    ),
    "chat": (
        ("casual_chat", "日常闲聊", "寒暄、聊天与表情"),
        ("off_topic", "无关内容", "广告、灌水与无关转发"),
    ),
}


def default_catalog() -> CategoryCatalog:
    primary = {c: Category(c, c) for c in CATS}
    secondary = {
        p: tuple(Category(i, label, criteria) for i, label, criteria in rows)
        for p, rows in _DEFAULT_SECONDARY.items()
    }
    return CategoryCatalog(primary, secondary)


def _category_id(value, field: str) -> str:
    import re
    text = str(value or "").strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", text):
        raise ConfigError(f"{field} 必须是 2–48 位小写字母/数字/下划线 ID")
    return text


def build_catalog(raw: dict, *, fallback: Optional[CategoryCatalog] = None) -> CategoryCatalog:
    """从 tree.yml 原始映射构建目录；结构不清或超限时抛 ConfigError。"""
    base = fallback or default_catalog()
    primary: dict[str, Category] = {}
    cats = raw.get("categories")
    if cats is None:
        primary = dict(base.primary)
    else:
        if not isinstance(cats, dict) or not cats:
            raise ConfigError("tree.yml: categories 必须是非空主类别映射")
        for cid, item in cats.items():
            cid = _category_id(cid, "categories.id")
            if not isinstance(item, dict):
                raise ConfigError(f"tree.yml: 主类别 {cid} 必须是映射")
            prior = base.primary.get(cid, Category(cid, cid))
            primary[cid] = Category(cid, str(item.get("label") or prior.label),
                                    str(item.get("criteria") or prior.criteria))
    if len(primary) > MAX_OPTIONS:
        raise ConfigError(f"主类别最多 {MAX_OPTIONS} 个（JEV 每次调用限制）")

    secondary: dict[str, tuple[Category, ...]] = {}
    custom = raw.get("secondary_categories")
    if custom is None:
        secondary = {p: tuple(rows) for p, rows in base.secondary.items()
                     if p in primary}
        for p in primary:
            if p not in secondary:
                secondary[p] = (Category(f"{p}_general", f"{primary[p].label}通用", ""),)
    else:
        if not isinstance(custom, dict):
            raise ConfigError("tree.yml: secondary_categories 必须是 主类别 → 次类别列表")
        for parent in primary:
            if parent not in custom:
                # 后台只编辑部分父类时，其余父类保留默认目录（显式空列表仍报错）
                secondary[parent] = tuple(base.secondary.get(parent) or (
                    Category(f"{parent}_general", f"{primary[parent].label}通用", ""),))
                continue
            rows = custom.get(parent) or []
            if isinstance(rows, dict):
                rows = [{"id": k, **(v if isinstance(v, dict) else {"label": str(v)})}
                        for k, v in rows.items()]
            if not isinstance(rows, list):
                raise ConfigError(f"tree.yml: {parent} 的次类别必须是列表")
            built: list[Category] = []
            seen: set[str] = set()
            for row in rows:
                if isinstance(row, str):
                    row = {"id": row, "label": row}
                if not isinstance(row, dict):
                    raise ConfigError(f"tree.yml: {parent} 次类别必须是对象或 ID")
                cid = _category_id(row.get("id"), f"{parent}.secondary.id")
                if cid in seen:
                    raise ConfigError(f"tree.yml: 主类别 {parent} 下次类别 ID 重复：{cid}")
                seen.add(cid)
                built.append(Category(cid, str(row.get("label") or cid),
                                      str(row.get("criteria") or "")))
            if not built:
                raise ConfigError(f"tree.yml: 主类别 {parent} 至少需要一个次类别")
            if len(built) > MAX_OPTIONS:
                raise ConfigError(f"tree.yml: {parent} 的次类别最多 {MAX_OPTIONS} 个（JEV 限制）")
            secondary[parent] = tuple(built)

    # 不同主类别的次类别集合不得完全相同（顺序无关，ID 集合相同即拒绝）
    seen_sets: dict[frozenset[str], str] = {}
    for parent, rows in secondary.items():
        ids = frozenset(c.id for c in rows)
        if ids in seen_sets:
            raise ConfigError(f"主类别 {parent} 与 {seen_sets[ids]} 的次类别集合完全相同，请调整")
        seen_sets[ids] = parent
    return CategoryCatalog(primary, secondary)


def load_catalog(path: Path, *, fallback: Optional[CategoryCatalog] = None) -> CategoryCatalog:
    return build_catalog(load_yaml(path), fallback=fallback)


def validate_category_refs(catalog: CategoryCatalog, refs: Iterable[str],
                          *, field: str = "类别") -> list[str]:
    """校验主类/主类:次类引用，返回统一后的引用列表（ADR-042）。"""
    out: list[str] = []
    for raw in refs:
        parent, sep, child = str(raw).partition(":")
        if parent not in catalog.primary:
            raise ConfigError(f"{field}含未知主类别：{parent}")
        if sep:
            if catalog.normalize_secondary(parent, child) != child:
                raise ConfigError(f"{field}中的次类别 {child} 不属于主类别 {parent}")
            out.append(f"{parent}:{child}")
        else:
            out.append(parent)
    return out


def category_prompt(catalog: CategoryCatalog, *, allowed: Optional[Iterable[str]] = None,
                    include_secondary: bool = True) -> str:
    """生成模型可读的层级类别清单；自定义提示词也会自动追加这一段。"""
    lines = ["类别目录（先选主类别，再仅在该主类别的次类别中选一个；每层最多 16 项）："]
    for cat in catalog.primary_options(allowed):
        lines.append(f"- 主类别 {cat.id}（{cat.label}）：{cat.criteria}")
        if include_secondary:
            for sub in catalog.secondary_options(cat.id):
                lines.append(f"  - 次类别 {sub.id}（{sub.label}）：{sub.criteria}")
    return "\n".join(lines)
