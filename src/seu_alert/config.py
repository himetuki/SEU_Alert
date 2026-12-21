"""配置加载与校验：.env + YAML → dataclass。

P0 范围：加载 + 校验（未知 cat、缺字段直接 ConfigError，不带病启动）。
P3 将扩展为单一配置管理器（单写者 / 原子写 / 热更新，ADR-018）。
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Iterable, Optional

if TYPE_CHECKING:
    from .pipeline.taxonomy import CategoryCatalog

import yaml
from dotenv import load_dotenv

# 源码树项目根（src/seu_alert/config.py → 仓库根）
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def runtime_root() -> Path:
    """运行期根目录：PyInstaller 便携版下 = exe 同级目录（数据/配置都落这里，
    不写 %APPDATA%）；源码运行 = 仓库根。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return PROJECT_ROOT

CATS = ("homework", "exam", "competition", "research", "exchange", "lecture", "task", "notice", "chat")
ACTIONS = ("submit", "signup", "attend", "know")
GROUP_KINDS = ("course", "grade", "cadre", "class", "program", "club", "web", "other")
SCOPES = ("course", "grade", "class", "school")
FILTER_MODES = ("off", "whitelist", "blacklist")
WEB_KINDS = ("jwc", "seu_monitor", "seudaily", "seu_colleges", "labor",
             "wechat_mp", "seu_lectures")

# 通用预筛词（与群画像词取并集）；groups.yml 的 prefilter_generic 可覆盖
DEFAULT_GENERIC_WORDS: tuple[str, ...] = (
    "通知", "请", "截止", "报名", "提交", "收到请回复", "DDL", "ddl",
    "作业", "考试", "讲座", "竞赛", "收集", "填写", "活动",
)


class ConfigError(Exception):
    """配置缺失或非法——启动期直接失败，不带病运行。"""


def load_env(override: bool = False) -> None:
    """把 .env 注入进程环境。

    override=True 用于**运行期热重启**：python-dotenv 默认不覆盖已存在的环境变量，
    第一次加载后进程里就是旧值，不覆盖会让"改完 .env 重启"读到旧配置。
    """
    # 便携版优先读 exe 同级的 .env，其次源码树根
    root = runtime_root()
    for candidate in (root / ".env", PROJECT_ROOT / ".env"):
        if candidate.is_file():
            load_dotenv(candidate, override=override)
            break


def _path_from_env(name: str, default: str) -> Path:
    p = Path(os.environ.get(name, default))
    if p.is_absolute():
        return p
    base = runtime_root() if getattr(sys, "frozen", False) else PROJECT_ROOT
    return base / p


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    log_dir: Path
    config_dir: Path
    outbox_dir: Path
    onebot_host: str
    onebot_port: int
    onebot_token: str
    deliver_mode: str
    classifier: str
    admin_qq: str
    jev_base_url: str
    jev_api_key: str
    chat_base_url: str
    chat_api_key: str
    chat_model: str
    # ---- 投稿提取栈（ADR-023）：统一 Chat Completion 协议 ----
    vision_base_url: str = ""       # 免费视觉模型（图片→文本）
    jev_model: str = "NeoHorse-Jev-4B"   # JEV 请求体里的 model（ADR-039：与端点/密钥同组配置）
    vision_api_key: str = ""
    vision_model: str = ""
    big_base_url: str = ""          # 大模型（可选层：口语→规范文本）
    big_api_key: str = ""
    big_model: str = ""
    small_base_url: str = ""        # 小模型（备用层）
    small_api_key: str = ""
    small_model: str = "neohorse-1-9b"
    ocr_provider: str = "none"      # none | http | xunfei（星火认知模型走 vision 层）
    ocr_base_url: str = ""          # provider=http 时的专用 OCR 接口
    ocr_api_key: str = ""
    ocr_api_secret: str = ""        # provider=xunfei 时的 APISecret
    ocr_engine_id: str = "sf8e6aca1"  # provider=xunfei 时的引擎 id
    submit_extract_chain: tuple[str, ...] = ("vision", "big", "small")
    # ---- PushPlus 分发（ADR-023）----
    pushplus_token: str = ""       # 默认 token（每用户 token 存 users 表，见 queries）
    pushplus_topic: str = ""       # 可选：群组主题
    # ---- 临期提醒（ADR-023）----
    reminder_offsets: tuple[int, ...] = (24, 3)   # 截止前小时数
    reminder_interval: int = 60                  # 调度扫描间隔秒
    # ---- 模型端点安全（ADR-035）：False = 拒绝 localhost/环回/私有/保留地址 ----
    allow_private_model_endpoints: bool = False
    # ---- 后台鉴权（进程级）：非本机监听必须设置；修改后需完整重启进程 ----
    admin_token: str = ""

    @classmethod
    def parse_deliver_modes(cls, raw: str) -> tuple[str, ...]:
        """DELIVER_MODE 支持逗号组合（如 file,pushplus）；单模式亦可。"""
        modes = tuple(m.strip() for m in raw.split(",") if m.strip())
        bad = [m for m in modes if m not in ("file", "pushplus", "qq")]
        if bad or not modes:
            raise ConfigError(
                f"DELIVER_MODE 只能由 file|pushplus|qq 组合，当前 {raw!r}")
        return modes

    @classmethod
    def from_env(cls, override: bool = False) -> "Settings":
        load_env(override=override)
        deliver_mode = os.environ.get("DELIVER_MODE", "file")
        modes = cls.parse_deliver_modes(deliver_mode)
        classifier = os.environ.get("CLASSIFIER", "stub")
        if classifier not in ("stub", "tree"):
            raise ConfigError(f"CLASSIFIER 只能是 stub|tree，当前 {classifier!r}")
        return cls(
            data_dir=_path_from_env("DATA_DIR", "./data"),
            log_dir=_path_from_env("LOG_DIR", "./data/logs"),
            config_dir=_path_from_env("CONFIG_DIR", "./config"),
            outbox_dir=_path_from_env("OUTBOX_DIR", "./data/outbox"),
            onebot_host=os.environ.get("ONEBOT_REVERSE_HOST", "127.0.0.1"),
            onebot_port=int(os.environ.get("ONEBOT_REVERSE_PORT", "3001")),
            onebot_token=os.environ.get("ONEBOT_TOKEN", ""),
            deliver_mode=deliver_mode,
            classifier=classifier,
            admin_qq=os.environ.get("ADMIN_QQ", ""),
            jev_base_url=os.environ.get("JEV_BASE_URL", "https://tokenrhythm.studio/v1/systemone"),
            jev_api_key=os.environ.get("JEV_API_KEY", ""),
            jev_model=os.environ.get("JEV_MODEL", "NeoHorse-Jev-4B"),
            chat_base_url=os.environ.get("CHAT_BASE_URL", "https://tokenrhythm.studio/v1/chat/completions"),
            chat_api_key=os.environ.get("CHAT_API_KEY", ""),
            chat_model=os.environ.get("CHAT_MODEL", "neohorse-1-9b"),
            vision_base_url=os.environ.get("VISION_BASE_URL", os.environ.get("CHAT_BASE_URL", "https://tokenrhythm.studio/v1/chat/completions")),
            vision_api_key=os.environ.get("VISION_API_KEY", os.environ.get("CHAT_API_KEY", "")),
            vision_model=os.environ.get("VISION_MODEL", ""),
            big_base_url=os.environ.get("BIG_BASE_URL", os.environ.get("CHAT_BASE_URL", "https://tokenrhythm.studio/v1/chat/completions")),
            big_api_key=os.environ.get("BIG_API_KEY", os.environ.get("CHAT_API_KEY", "")),
            big_model=os.environ.get("BIG_MODEL", ""),
            small_base_url=os.environ.get("SMALL_BASE_URL", os.environ.get("CHAT_BASE_URL", "https://tokenrhythm.studio/v1/chat/completions")),
            small_api_key=os.environ.get("SMALL_API_KEY", os.environ.get("CHAT_API_KEY", "")),
            small_model=os.environ.get("SMALL_MODEL", os.environ.get("CHAT_MODEL", "neohorse-1-9b")),
            ocr_provider=os.environ.get("OCR_PROVIDER", "none"),
            ocr_base_url=os.environ.get("OCR_BASE_URL", ""),
            ocr_api_key=os.environ.get("OCR_API_KEY", ""),
            ocr_api_secret=os.environ.get("OCR_API_SECRET", ""),
            ocr_engine_id=os.environ.get("OCR_ENGINE_ID", "sf8e6aca1"),
            submit_extract_chain=tuple(
                s.strip() for s in os.environ.get("SUBMIT_EXTRACT_CHAIN", "vision,big,small").split(",") if s.strip()),
            pushplus_token=os.environ.get("PUSHPLUS_TOKEN", ""),
            pushplus_topic=os.environ.get("PUSHPLUS_TOPIC", ""),
            reminder_offsets=tuple(
                int(s) for s in os.environ.get("REMINDER_OFFSETS", "24,3").split(",") if s.strip()),
            reminder_interval=int(os.environ.get("REMINDER_INTERVAL", "60")),
            allow_private_model_endpoints=os.environ.get(
                "ALLOW_PRIVATE_MODEL_ENDPOINTS", "").strip().lower()
            in ("1", "true", "yes", "on"),
            admin_token=os.environ.get("ADMIN_TOKEN", "").strip(),
        )

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.log_dir, self.outbox_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_subscriptions_file()

    def _ensure_subscriptions_file(self) -> None:
        """真实订阅文件含用户 QQ，不入版本库（ADR-027）。

        首次运行若不存在，从被跟踪的 `subscriptions.yml.example` 模板复制生成；
        模板也不在（极端情况）则退化为空订阅，保证启动不中断。
        """
        path = self.config_dir / "subscriptions.yml"
        if path.exists():
            return
        sample = self.config_dir / "subscriptions.yml.example"
        if sample.exists():
            path.write_text(sample.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            path.write_text("subscriptions: {}\n", encoding="utf-8")


def load_yaml(path: Path) -> dict:
    if not path.exists():
        raise ConfigError(f"配置文件不存在: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"YAML 解析失败 {path}: {e}") from e
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"配置文件顶层必须是映射: {path}")
    return data


# ---------------- groups.yml ----------------


@dataclass(frozen=True)
class SenderFilter:
    mode: str = "off"
    whitelist: tuple[str, ...] = ()
    blacklist: tuple[str, ...] = ()
    roles_allow: tuple[str, ...] = ()
    roles_deny: tuple[str, ...] = ()
    dry_run: bool = False
    log_filtered: bool = True

    @classmethod
    def from_dict(cls, d: Optional[dict], gid: str) -> "SenderFilter":
        d = d or {}
        mode = d.get("mode", "off")
        if isinstance(mode, bool):
            # YAML 1.1 会把 off/on 解析成布尔——给出明确提示而不是 cryptic 报错
            if mode:
                raise ConfigError(
                    f"群 {gid} sender_filter.mode：YAML 把 on/off 解析成了布尔值，"
                    f'请给 mode 加引号（mode: "off" / "whitelist" / "blacklist"）')
            mode = "off"
        if mode not in FILTER_MODES:
            raise ConfigError(f"群 {gid} sender_filter.mode 非法: {mode!r}")
        roles = d.get("roles") or {}
        return cls(
            mode=mode,
            whitelist=tuple(str(x) for x in (d.get("whitelist") or [])),
            blacklist=tuple(str(x) for x in (d.get("blacklist") or [])),
            roles_allow=tuple(str(x) for x in (roles.get("allow") or [])),
            roles_deny=tuple(str(x) for x in (roles.get("deny") or [])),
            dry_run=bool(d.get("dry_run", False)),
            log_filtered=bool(d.get("log_filtered", True)),
        )


@dataclass(frozen=True)
class GroupProfile:
    group_id: str
    name: str
    kind: str
    course: Optional[str]
    scope: str
    prefilter: tuple[str, ...]
    default_cats: tuple[str, ...]
    roles: dict[str, str]            # user_id → 角色
    sender_filter: SenderFilter

    def role_of(self, sender_id: str) -> str:
        return self.roles.get(sender_id, "unknown")


@dataclass(frozen=True)
class GroupsConfig:
    groups: dict[str, GroupProfile]
    role_prior: dict[str, tuple[str, ...]]
    generic_words: tuple[str, ...] = DEFAULT_GENERIC_WORDS

    def profile_of(self, group_id: str) -> Optional[GroupProfile]:
        return self.groups.get(group_id)


def parse_category_refs(value) -> tuple[str, ...]:
    """层级类别引用：主类 或 主类:次类，逗号/列表均可（ADR-042）。"""
    if isinstance(value, str):
        value = value.split(",")
    out = []
    for item in value or []:
        text = str(item).strip()
        if text and text not in out:
            out.append(text)
    return tuple(out)


def _primary_ids(allowed_categories: Optional[Iterable[str]] = None,
                 catalog: Optional["CategoryCatalog"] = None) -> set[str]:
    """解析跨配置引用的主类集合；未传目录时保持固定 9 类的历史行为。"""
    if catalog is not None:
        return set(catalog.primary)
    if allowed_categories is not None:
        return set(allowed_categories)
    return set(CATS)


def _catalog_primary(catalog: Optional["CategoryCatalog"]) -> set[str]:
    """catalog 参数兼容主类 ID 集合，也兼容完整的 CategoryCatalog 对象。"""
    if catalog is None:
        return set(CATS)
    primary = getattr(catalog, "primary", catalog)
    return set(primary)


def load_groups(path: Path, *, allowed_categories: Optional[Iterable[str]] = None,
                catalog: Optional["CategoryCatalog"] = None) -> GroupsConfig:
    raw = load_yaml(path)
    allowed = _catalog_primary(catalog) if catalog is not None else \
        _primary_ids(allowed_categories)
    groups_raw = raw.get("groups") or {}
    if not isinstance(groups_raw, dict):
        raise ConfigError("groups.yml: groups 必须是映射")
    groups: dict[str, GroupProfile] = {}
    for gid, g in groups_raw.items():
        g = g or {}
        kind = g.get("kind", "other")
        if kind not in GROUP_KINDS:
            raise ConfigError(f"群 {gid} kind 非法: {kind!r}")
        scope = g.get("scope", "course" if kind == "course" else "grade")
        if scope not in SCOPES:
            raise ConfigError(f"群 {gid} scope 非法: {scope!r}")
        if kind == "course" and not g.get("course"):
            raise ConfigError(f"群 {gid} kind=course 但未绑定 course")
        cats = parse_category_refs(g.get("default_cats"))
        bad = [c for c in cats if c.split(":", 1)[0] not in allowed]
        if bad:
            raise ConfigError(f"群 {gid} default_cats 含未知类别: {bad}")
        roles_raw = g.get("roles") or {}
        roles: dict[str, str] = {}
        for uid, spec in roles_raw.items():
            # 支持两种写法："10001": 课程老师  或  "10001": { role: 课程老师, note: 王老师 }
            role = str(spec.get("role", "unknown")) if isinstance(spec, dict) else str(spec)
            roles[str(uid)] = role
        groups[str(gid)] = GroupProfile(
            group_id=str(gid),
            name=str(g.get("name", "")),
            kind=kind,
            course=(str(g["course"]) if g.get("course") else None),
            scope=scope,
            prefilter=tuple(str(w) for w in (g.get("prefilter") or [])),
            default_cats=cats,
            roles=roles,
            sender_filter=SenderFilter.from_dict(g.get("sender_filter"), str(gid)),
        )
    role_prior: dict[str, tuple[str, ...]] = {}
    for role, cats in (raw.get("role_prior") or {}).items():
        cats_t = parse_category_refs(cats)
        if cats_t and cats_t != ("全部",):
            bad = [c for c in cats_t if c.split(":", 1)[0] not in allowed]
            if bad:
                raise ConfigError(f"role_prior[{role}] 含未知类别: {bad}")
        role_prior[str(role)] = cats_t
    generic = raw.get("prefilter_generic")
    generic_words = tuple(str(w) for w in generic) if generic else DEFAULT_GENERIC_WORDS
    return GroupsConfig(groups=groups, role_prior=role_prior, generic_words=generic_words)


# ---------------- tree.yml ----------------


@dataclass(frozen=True)
class TreeBranch:
    when_cats: tuple[str, ...]
    questions: tuple[str, ...]
    course_noul_when: Optional[str] = None


@dataclass(frozen=True)
class TreeConfig:
    root_questions: tuple[str, ...]
    drop_is_info_below: float
    drop_cats: tuple[str, ...]
    state_max_chars: int
    branches: tuple[TreeBranch, ...]
    extract_fields: dict[str, tuple[str, ...]]
    extract_trigger: str
    # ---- ADR-035：JEV 分类树落地所需 ----
    low_conf_margin: float = 0.15                              # 类别前两名概率差低于此值 → 低置信
    categories: dict[str, tuple[str, str]] = field(default_factory=dict)   # cat → (label, criteria)
    catalog: object = None              # CategoryCatalog（主类 → 次类，ADR-042）


def load_tree(path: Path, *, allowed_categories: Optional[Iterable[str]] = None,
              catalog: Optional["CategoryCatalog"] = None) -> TreeConfig:
    raw = load_yaml(path)
    from .pipeline.taxonomy import Category, CategoryCatalog, build_catalog, validate_category_refs

    # 先建立主/次类目录，再用它校验树内的分支、丢弃类别与提取字段。
    # 也允许只传主类 ID 集合作为 catalog；未传目录时仍由 tree.yml 自身决定主类。
    if isinstance(catalog, CategoryCatalog):
        resolved = catalog
    elif catalog is not None or allowed_categories is not None:
        ids = (tuple(catalog.primary) if hasattr(catalog, "primary")
               else tuple(catalog) if catalog is not None
               else tuple(allowed_categories or ()))
        from .pipeline.taxonomy import Category, default_catalog

        base = default_catalog()
        resolved = CategoryCatalog(
            {c: base.primary.get(c) or Category(c, c) for c in ids},
            {c: base.secondary.get(c, ()) for c in ids},
        )
    else:
        resolved = build_catalog(raw)
    allowed = set(resolved.primary)
    root = raw.get("root") or {}
    questions = tuple(str(q) for q in (root.get("questions") or []))
    if not questions:
        raise ConfigError("tree.yml: root.questions 不能为空")
    drop_if = root.get("drop_if") or {}
    thresholds = raw.get("thresholds") or {}
    if not isinstance(thresholds, dict):
        raise ConfigError("tree.yml: thresholds 必须是映射")
    branches: list[TreeBranch] = []
    for b in raw.get("branches") or []:
        when = b.get("when") or {}
        cats = tuple(str(c) for c in (when.get("cat") or []))
        bad = [c for c in cats if c not in allowed]
        if bad:
            raise ConfigError(f"tree.yml 分支 when.cat 含未知类别: {bad}")
        branches.append(TreeBranch(
            when_cats=cats,
            questions=tuple(str(q) for q in (b.get("questions") or [])),
            course_noul_when=(str(b["course_noul_when"]) if b.get("course_noul_when") else None),
        ))
    extract = raw.get("extract") or {}
    fields: dict[str, tuple[str, ...]] = {}
    for cat, fs in (extract.get("fields") or {}).items():
        if cat not in allowed:
            raise ConfigError(f"tree.yml extract.fields 含未知类别: {cat}")
        fields[cat] = tuple(str(f) for f in (fs or []))
    drop_cats = tuple(str(c) for c in (drop_if.get("cat_in") or []))
    validate_category_refs(resolved, drop_cats, field="tree.yml root.drop_if")
    # 类别定义：choice 的 criteria 直接取自这里（单一权威）
    categories = {cat: (c.label, c.criteria) for cat, c in resolved.primary.items()}

    return TreeConfig(
        root_questions=questions,
        # 阈值以 thresholds 为准；老配置只写了 root.drop_if 时回退到它
        drop_is_info_below=float(thresholds.get("is_info_below",
                                                drop_if.get("is_info_below", 0.6))),
        drop_cats=drop_cats,
        state_max_chars=int(root.get("state_max_chars", 1500)),
        branches=tuple(branches),
        extract_fields=fields,
        extract_trigger=str(extract.get("trigger", "")),
        low_conf_margin=float(thresholds.get("low_conf_margin", 0.15)),
        categories=categories,
        catalog=resolved,
    )


# ---------------- subscriptions.yml ----------------


@dataclass(frozen=True)
class Subscription:
    user_qq: str
    groups: tuple[str, ...]          # 或 ("*all",)
    cats: tuple[str, ...]
    inc: tuple[str, ...] = ()
    exc: tuple[str, ...] = ()
    quiet: tuple[str, ...] = ()
    instant_min_urg: int = 2
    digest: bool = True


@dataclass(frozen=True)
class SubscriptionsConfig:
    subs: dict[str, Subscription]


def load_subscriptions(path: Path, *, allowed_categories: Optional[Iterable[str]] = None,
                       catalog: Optional["CategoryCatalog"] = None) -> SubscriptionsConfig:
    raw = load_yaml(path)
    allowed = _catalog_primary(catalog) if catalog is not None else \
        _primary_ids(allowed_categories)
    subs: dict[str, Subscription] = {}
    for qq, s in (raw.get("subscriptions") or {}).items():
        s = s or {}
        cats = tuple(str(c) for c in (s.get("cats") or []))
        bad = [c for c in cats if c not in allowed]
        if bad:
            raise ConfigError(f"用户 {qq} cats 含未知类别: {bad}")
        kw = s.get("keywords") or {}
        subs[str(qq)] = Subscription(
            user_qq=str(qq),
            groups=tuple(str(g) for g in (s.get("groups") or [])),
            cats=cats,
            inc=tuple(str(w) for w in (kw.get("inc") or [])),
            exc=tuple(str(w) for w in (kw.get("exc") or [])),
            quiet=tuple(str(w) for w in (s.get("quiet") or [])),
            instant_min_urg=int(s.get("instant_min_urg", 2)),
            digest=bool(s.get("digest", True)),
        )
    return SubscriptionsConfig(subs=subs)


# ---------------- web-sources.yml ----------------


@dataclass(frozen=True)
class WebSourceCfg:
    id: str
    kind: str                # jwc | seu_monitor | seudaily | seu_colleges |
                             # labor | wechat_mp | seu_lectures
    name: str
    root: Path
    interval: int = 900
    enabled: bool = True     # false = 不参与轮询（ADR-029 停用旧通道用）


@dataclass(frozen=True)
class WebSourcesConfig:
    sources: tuple[WebSourceCfg, ...]


def load_web_sources(path: Path) -> WebSourcesConfig:
    raw = load_yaml(path)
    sources: list[WebSourceCfg] = []
    seen_ids: set[str] = set()
    for s in raw.get("sources") or []:
        s = s or {}
        sid = str(s.get("id", "")).strip()
        kind = str(s.get("kind", "")).strip()
        if not sid or sid in seen_ids:
            raise ConfigError(f"web-sources: id 缺失或重复: {sid!r}")
        if kind not in WEB_KINDS:
            raise ConfigError(f"web-sources: {sid} kind 非法: {kind!r}（可选 {WEB_KINDS}）")
        root_raw = Path(str(s.get("root", "")))
        root = root_raw if root_raw.is_absolute() else (PROJECT_ROOT / root_raw)
        interval = int(s.get("interval", 900))
        if interval < 60:
            raise ConfigError(f"web-sources: {sid} interval 不得小于 60 秒")
        seen_ids.add(sid)
        sources.append(WebSourceCfg(id=sid, kind=kind,
                                    name=str(s.get("name") or sid),
                                    root=root, interval=interval,
                                    enabled=bool(s.get("enabled", True))))
    return WebSourcesConfig(sources=tuple(sources))
