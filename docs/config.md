# 配置 schema

> 版本 v0.1 · 2026-10-25 · 配置 schema 的唯一权威。**分类树和画像都是配置不是代码**——加一层树 = 加一段 YAML + 在金标准集上校准，不动管道代码。

## groups.yml（群画像 + 发送者过滤）

```yaml
groups:
  "123456789":                        # group_id：绑定用 id，改名/换届不失效；name 只是标签
    name: 马原群
    kind: course                      # course | grade | cadre | class | program | club | web | other
    course: 马原                       # kind=course 时必填（缺了整份文件会被拒绝加载）
    scope: course                     # course | grade | class | school
    prefilter: [作业, DDL, 截止, 考试, 范围, 提交, 大作业]   # 画像词，与通用词取并集
    default_cats: [homework, exam]    # 该群常见类别（先验，不替代 JEV 判断）
    roles:                            # 发送者 → 角色，user_id 为准，note 仅备注
      "10001": { role: 课程老师, note: 王老师 }
      "10003": { role: 课代表,   note: 小陈 }
    sender_filter:                    # 可选有损过滤器：默认 off，四原则见 classification.md
      mode: "off"                     # off | whitelist | blacklist；YAML 会把 off/on 解析成布尔，必须加引号
      whitelist: []                   # user_id 列表
      blacklist: []
      roles: { allow: [], deny: [] }  # 角色表达（复用上面的角色表），比 id 耐换届
      dry_run: false                  # true = 只记录不滤除；上线前先跑 24h 看代价
      log_filtered: true              # 被滤消息全文入审计日志，供 /filter audit 复盘

  "987654321":
    name: 2024级年级群
    kind: grade
    scope: grade
    prefilter: [竞赛, 报名, 收集, 填写, 活动, 大会, 通知]
    default_cats: [competition, task, lecture, notice]
    roles:
      "20001": { role: 辅导员, note: 李导员 }
    sender_filter: { mode: blacklist, blacklist: ["30099"], dry_run: false, log_filtered: true }

# 角色 → 类别先验：用于 state 上下文、L3 分支先验、默认 urg；不替代 JEV 内容判断
role_prior:
  课程老师:   [homework, exam]
  辅导员:     [notice, task]
  教务处老师: [exam, notice]
  班干部:     [task, lecture]
  课代表:     [homework, task]
  unknown:    [全部]
```

**新群引导（进群 onboarding）**：bot 首次在某群发言或被拉入 → DM 管理员：检测到群名、群主、管理员清单 → 按群名自动猜画像（群名含课程名 → course；"级/年级" → grade；"班干部" → cadre；"SRTP/大创" → program）→ **猜测永远待确认，不静默生效** → 管理员用命令或直接编辑 YAML 完成配置。`unknown` 角色回退全量 9 类。

## 两层类别目录（tree.yml，ADR-042）

主类别与次类别分开配置，唯一权威在 `tree.yml`；模型提示词、学院采集、角色先验与规则分类都从这里同步。
主类别保持原 9 个 ID（兼容历史数据与订阅），并可在后台新增自定义主类别（总数 1–16）；每个主类别下 1–16 个次类别，**每层每次分类最多 16 个选项**。

```yaml
categories:                              # 第一层：主类别
  homework: { label: 作业, criteria: "课程作业、实验、报告与习题提交" }
  exam:     { label: 考试, criteria: "考试安排、补考、考场与成绩" }
  # …其余 7 个主类别…

secondary_categories:                   # 第二层：主类别 → 次类别
  homework:
    - { id: problem_set, label: 习题作业, criteria: "习题册、课后习题与在线练习" }
    - { id: lab_report,  label: 实验报告, criteria: "课程实验、实验数据与报告提交" }
    - { id: course_paper, label: 课程论文, criteria: "课程论文、调研报告与课程设计" }
  exam:
    - { id: midterm, label: 期中考试, criteria: "期中考试安排、范围与考场" }
    - { id: final,   label: 期末考试, criteria: "期末考试安排、范围与考场" }
    - { id: makeup,  label: 补考缓考, criteria: "补考、缓考与重修考试" }
    - { id: cet,     label: 四六级考试, criteria: "大学英语四六级等等级考试" }
  # …其余主类别各有自己的次类别集合…

cat2_policy: "先选主类别，再仅在该主类别的次类别中选一个；无次类时取该主类别的默认次类"
```

**约束（保存与加载都校验）**：

| 约束 | 规则 |
|---|---|
| 主类别数量 | 1–16（默认 9 类，可在后台添加自定义主类） |
| 每个主类别的次类别数量 | 1–16 |
| 次类别 ID | 小写字母/数字/下划线，2–48 位，同一主类别内唯一 |
| 不同主类别的次类别集合 | **不得完全相同**（按 ID 集合比较，与顺序无关） |
| 模型选择 | JEV 先主类、后次类；大/小模型复核同样两阶段，次类只在该主类集合内选择 |

**同步范围**：
- JEV / 大模型 / 小模型提示词自动追加完整层级目录，自定义 `system_prompt` 也不会丢失类别清单；
- `classification.yml` 的规则仍按主类别工作，无规则命中时补该主类别的默认次类；
- `groups.yml` 的 `default_cats` 可写 `homework` 或 `homework:problem_set`（逗号分隔），角色先验同样支持；
- `colleges.yml` 每行可选 `categories`（主类白名单）与 `secondary_categories`（主类 → 次类白名单）；
- 历史 `items.cat2` 若等于旧主类别 ID 或为空，展示/重审时归一为该主类别的默认次类别；
- 订阅匹配仍按主类别 `cat`，不改变既有分发覆盖面。

后台「配置概览 → JEV 分类树」可可视化添加主类别、增删改次类别，并对上述约束给出中文错误提示。新增主类别的 ID 须为 2–48 位小写字母、数字或下划线且以字母开头；原有主类 ID 在编辑器中只读，避免历史数据引用失效。群画像、角色先验、学院范围、规则与订阅均支持目录中的自定义主类。

配置页所有区块首次访问默认折叠；每个区块的展开/收起状态保存在浏览器 `localStorage`，刷新、关闭或重启服务后恢复，「全部展开 / 全部收起」同样生效。

## tree.yml（分类树）

```yaml
root:                                  # L2 · JEV 根调用
  call: jev
  questions: [is_info, cat, urg, has_ddl, action]   # 次类别通过后单独调用（ADR-042）
  drop_if: { is_info_below: 0.6, cat_in: [chat] }
  state_max_chars: 1500                # 自行截断，防上游 422

branches:                              # L3 · 按 cat 条件触发
  - when: { cat: [homework, exam] }
    questions: [channel, exam_type]    # exam_type 仅 exam；画像已绑课程则无 course_noul
    course_noul_when: "画像未绑定课程"   # 别名词典预筛 1~3 门 → noul 确认
  - when: { cat: [competition] }
    questions: [reg_ddl, final_ddl, team]
  - when: { cat: [research] }
    questions: [stage]                 # 立项/选题/开题/中期/结题/分数
  - when: { cat: [exchange] }
    questions: [program_type, eligibility]
  - when: { cat: [lecture] }
    questions: [format, signup]
  - when: { cat: [task] }
    questions: [form_channel, scope]
  - when: { cat: [notice] }
    questions: [scope]

extract:                               # L4 · Chat 小模型，按需触发
  trigger: "该字段规则未拿到 ∧ has_ddl(或类别需要) ∧ len<=1500"
  call: chat                           # neohorse-1-9b，禁思考参数
  fields:
    homework: [deadline]
    exam: [exam_time]
    competition: [deadlines(reg, final)]
    research: [deadline]
    exchange: [deadline]
    lecture: [time, place]
    task: [deadline]
    notice: []
  fallback: "重试1次 → 规则结果 → 见原文 + low_conf 进复核队列"
```

## classification.yml（本地规则分类树，与 JEV 独立）

`CLASSIFIER=stub` 时使用；不花模型调用。与 `tree.yml`（JEV 分类）是两份独立配置。

```yaml
rules:
  - cat: competition                   # 9 类之一
    priority: 90                       # 同分时的优先级
    urg: 2
    action: signup
    keywords: [竞赛, 大赛, 数学建模]    # 命中数 ×100 + priority
    exclude: [公示, 名单, 获奖]         # 命中即整条规则作废（只看标题）
overrides:
  notice_title: [公示, 名单, 获奖]      # 标题命中 → 强制 notice
  news_title: [顺利举办, 荣获, 开幕]     # 新闻/报道标题 → 强制 notice
prefix_categories:                     # 标题开头【讲座】【国际交流】等直判
  讲座: lecture
  国际交流: exchange
source_categories:                     # 来源白名单：网站不可能有“作业”
  web_crawl: [notice, exam, competition, research, exchange, lecture, task]
  qq_group: [homework, exam, competition, research, exchange, lecture, task, notice, chat]
group_categories:                      # 频道级进一步收紧（优先于来源）
  web-lecture: [lecture, task, notice]
  web-labor: [task, lecture, notice]
fallback: { cat: notice, urg: 1, action: know }
```

判分：**标题命中 ×200 > 正文命中 ×100**；标题命中存在时不再看正文。
`web_crawl` 通知只按标题分类（正文常是新闻噪音），QQ 消息才回退正文。
命中类别若不在来源/频道白名单内，直接跳过该规则，最终落到白名单内的 `notice`。
配置按 mtime 缓存，改完重启后台生效。

历史信息流重分类：

```bash
python scripts/reclassify_items.py            # 预览（默认只看标题）
python scripts/reclassify_items.py --apply    # 写回 items.cat/cat2
```

## 订阅 schema（用户侧）

```yaml
# 用户可自选订阅哪些群的哪些类别；没有发送者维度。
# 模板（被 git 跟踪）：config/subscriptions.yml.example
# 真实文件（含用户 QQ，不入库）：config/subscriptions.yml（首次运行自动从模板生成）
subscriptions:
  "100001":                         # 用户 QQ（主号加小号为好友）
    groups: ["123456789"]           # bot 可见的群；["*all"] = 全局追某类
    cats: ["homework", "exam"]      # 只按主类别匹配（cat2 是从属次类，不再参与订阅 OR）
    keywords: { inc: ["大创"], exc: ["推销", "广告"] }   # 可选细筛
    quiet: ["23:00-07:00"]          # 免打扰时段
    instant_min_urg: 2              # urg ≥ 此值且非免打扰 → 即时分发；其余进 Digest
    digest: true
```

> **真实文件不入库**（ADR-027）：`config/subscriptions.yml` 已加入 `.gitignore`，与 `.env` 同一约定（`.env` 不入库、`.env.example` 入库）。首次运行若不存在会自动从 `config/subscriptions.yml.example` 复制一份，无需手动创建。

**新用户默认值**（宁漏勿误，觉得窄了随时开）：全部群 × {homework, exam, task, notice}，静默 23:00–07:00，即时 urg ≥ 2。

**匹配规则**：`群 ∈ groups`（ClassifiedEvent.groups 任一命中）∧ `cat ∈ cats`（ADR-042：次类不参与主类订阅）∧（keywords 无 inc 或有命中）∧ 无 exc 命中。

**中文类别别名**（用户记中文，系统存英文 cat）：活动 → {lecture, task}；考试 → {exam}；科研 → {research, competition}；作业 → {homework}；通知 → {notice, task}；讲座 → {lecture}；交流/访学 → {exchange}。

**分发粒度前提**：bot 只能分发它所在的群。要覆盖某课程群，bot 得先被拉进那个群——这是人的事务，不是技术能解决的。

## Web 采集源（web-sources.yml）

```yaml
sources:
  - id: jwc
    kind: jwc                    # 教务处六栏目**直采**（ADR-029；root=jwc.yml，自包含）
    name: 教务处通知（直采）
    root: config/jwc.yml
    interval: 900                # 秒，≥60
  - id: lecture-site
    kind: jwc                    # 人文讲座·学校网站渠道（复用 jwc 解析器；群=web-lecture）
    name: 人文讲座（文化素质教育栏目）
    root: config/lecture-site.yml
    interval: 900
  - id: seu-monitor
    kind: seu_monitor            # SEU-Monitor 归档库 web/教务处/<栏目>/<标题--ID>/
    name: 教务处通知（SEU-Monitor）
    root: seu-projects-test/SEU-Monitor/store     # 相对项目根；绝对路径亦可
    interval: 900                # 秒，≥60
    enabled: true                # 已启用；归档由 seu_alert.tools.seu_archive 生成（Windows 原生）
  - id: seudaily
    kind: seudaily               # SEUdaily 网页库：metadata/*.json + files/<host>/<section>/<notice>/*.md
    name: SEUdaily 网页库
    root: seu-projects-test/SEUdaily/.seudaily/web-files
    interval: 900
```

**kind 取值**：`jwc`（教务处直采）/ `seu_monitor` / `seudaily` / `seu_colleges` / `labor` / `wechat_mp` / `seu_lectures`。
**enabled**：省略或 `true` 参与轮询；`false` 则不启动该源的 poller，后台页面标注「已停用」。

语义（ADR-022/029）：首次扫描全量 backfill，之后增量；`web_seen` 表持久化已见 key；扫描失败只记日志不拖垮管道。web 群是**站点级**合成群（`web-jwc` / `web-cse`，kind=web、scope=school），订阅与普通群一致（`/sub 群 教务处 类别 通知 考试`）。SEUdaily 的 metadata 无发布日期，ts 用抓取时间（文件 mtime）。教务处直采不需要任何外部程序；SEU-Monitor 归档用 Windows 原生生成器：`.venv\Scripts\python -m seu_alert.tools.seu_archive --once`（无需 Go/WSL）。

## 教务处直采（jwc.yml，ADR-029）

```yaml
base_url: https://jwc.seu.edu.cn
columns:
  - id: jwxx                   # 去重键用；群固定 web-jwc
    name: 教务信息             # 推送文案的【栏目】前缀
    url: https://jwc.seu.edu.cn/jwxx/list.htm
```

缺省内置六栏目（zxdt 最新动态 / jwxx 教务信息 / xjgl 学籍管理 / sjjx 实践教学 / gjjl 国际交流 / cbxx 文化素质教育），文件缺失时自动回落到内置清单。

### 人文讲座·网站渠道（lecture-site.yml）

复用同一套 jwc 解析器，只换栏目与群：

```yaml
group_id: web-lecture
group_name: 人文讲座（文化素质教育栏目）
columns:
  - {id: cbxx, name: 文化素质教育, url: https://jwc.seu.edu.cn/cbxx/list.htm}
  - {id: lcsdjt, name: 六朝松大师讲堂, url: https://jwc.seu.edu.cn/lcsdjt/list.htm}
```

## 学院采集（colleges.yml，ADR-024）

```yaml
colleges:
  - key: arch                  # 群 = web-arch；groups.yml 有同名画像
    name: 建筑学院
    list: https://arch.seu.edu.cn/9126/list.htm    # WebPlus 列表页
    prefilter: [通知, 公告, 报名, ...]             # 画像预筛词
```

33 个学院由 `scripts/discover_colleges.py` 从官网院系设置页自动发现生成；每学院每轮最多抓 12 篇文章（增量轮只新增）。未覆盖的学院往该文件加一条即可，无需改代码。

## 劳动教育（labor.yml + .env，ADR-024）

```yaml
filters:
  location_whitelist: []     # 地点子串白名单（如 ["九龙湖"]），空=不限
  category_blacklist: []     # 类别精确黑名单
```

会话（.env，二选一）：`LABOR_USERNAME` + `LABOR_PASSWORD`（CAS 自动登录：探测验证码→RSA 加密→casLogin→票据兑换；需短信/验证码时跳过本轮并告警）或 `LABOR_COOKIES`（JSON / `k=v; k=v`）/ `LABOR_COOKIE_FILE`。课程表解析与 diff 移植自 SEU-Labor-Course-Pusher（Rust）源码；**新课程 → web-labor 群 → 分类树 → 订阅分发**（含临期提醒）。非校内网期间该源连续失败只记日志。

## 公众号监控（wechat-mp.yml，ADR-025）

```yaml
accounts:
  - key: wzjy                    # name 用于搜狗搜索与账号过滤
    name: 东南大学文化素质教育中心
    group_id: web-lecture        # 可选：讲座并入人文讲座频道（缺省 web-mp-<key>）
extract_layer: big               # big=大模型代读 | small=小模型备用；未配置则降级原文入库
```

免登录链路：搜狗文章搜索（type=2）→ `/link?url=` 跳转解析 → mp.weixin.qq.com 公开正文 → 模型代读（题目/时间/**校区+教室**/报名途径/摘要）。**校区着重显示**（`【九龙湖校区】`前缀）；报名途径只提取文字路径，不提取二维码。模型判 `is_lecture=false` 不入库。加账号 = 加一条 accounts。

## 人文讲座监控（seu-lectures.yml，ADR-025）

```yaml
keyword: ""        # 可选：只监控标题含关键词的讲座
```

移植 seu-lecture-cli **仅监控**（queryActivityList.do 分页 + CAS，**不预约不抢票**）。会话：`SEU_LECTURE_USERNAME/PASSWORD` 或 `SEU_LECTURE_COOKIES`（与劳动教育共用 cas.py）。讲座 → `web-lecture` 群，文案含预约开放时间与余量。

## 控制台配置页（全量，ADR-033）

后台「配置」页通过 `/api/settings` 覆盖全部可配置项，不需要手工改文件：

| 范围 | 控件 |
|---|---|
| `.env` 全量（`settings_schema.ENV_SCHEMA`） | 运行 / OneBot / 目录 / 模型 / 投稿提取 / OCR / PushPlus / 提醒 / 讲座会话 / 劳动教育；单选、多选、开关、填空、密码、滑块 |
| `web-sources.yml` | 每个源的启停开关 + 扫描间隔 |
| `wechat-mp.yml` | 账号增删（key/name/group_id）+ 提取层 + 间隔 |
| `jwc.yml` | Base URL + 栏目增删（id/name/url） |
| `lecture-site.yml` | 频道 + 栏目增删 |
| `labor.yml` | 地点白名单 / 类别黑名单 |
| `seu-lectures.yml` | 讲座关键词 |
| `groups.yml` | 群画像卡片：群号/群名/类型/课程/范围/预筛词/默认类别/角色表/发送者过滤；角色先验表 |
| `colleges.yml` | 33 个学院行：key/学院名/列表页/预筛词，可增删 |
| `tree.yml` | JEV 类别定义、阈值、根调用、分支、提取字段 |
| `classification.yml` | 规则表（类别/优先级/urg/动作/关键词/排除词）、来源与频道白名单、标题覆盖词、栏目前缀、默认类别 |

密钥类字段只返回「是否已配置」，输入留空 = 保持原值。保存先全量校验，再按文件原子写；
**写盘成功后自动热重启后台**（ADR-037）：重建采集轮询、分发出口、提醒调度与审核引擎，
界面提示「已保存并重启后台，新配置已生效」。新配置校验不过关时不会切换，旧运行时继续服务并报错说明。
没有未保存改动时「保存」不会写盘（避免误触整份重写）。顶栏「♻ 重启后端」可随时手动重建。
「重置默认 / 取消 / 保存 / 确定」四键齐全。

**模型地址一律填完整接口地址**（ADR-040）：`JEV_BASE_URL` 形如 `http://host:3425/v1/systemone`，
`CHAT_BASE_URL` / `VISION_/BIG_/SMALL_BASE_URL` 形如 `http://host:3425/v1/chat/completions`。
客户端**不会**再自动拼接 `/v1/...`；写成主机根地址会得到 404，并按提示补全即可。

## AI 语义审核引擎（ai-review.yml，ADR-035）

后台「AI 语义审核」页的可视化编辑对象。**与其它配置不同：保存后热生效，无需重启**
（文件按 mtime 重载，后台进程与 QQ 通道进程都会在下一次模型调用前吃到新口径）。
模型端点与密钥仍只在 `.env`（「配置」页修改，重启生效），本文件只管"怎么审"。

```yaml
version: 1

jev:                                 # JEV 结构化决策：L2 根调用 + L3 分支
  enabled: true                      # false = 暂停调用；期间按 bias.fallback_on_error 走兜底
  timeout_sec: 20                    # 单次请求超时，5–120
  concurrency: 4                     # 并发上限（有界并发闸），1–16
  preamble: ""                       # 审核口径：注入 state 开头的判定倾向说明；留空 = 内置默认（随 bias.stance）
  is_info_instructions: ""           # 覆写 is_info 题干；留空 = 内置默认
  has_ddl_instructions: ""           # 覆写 has_ddl 题干；留空 = 内置默认
  system_prompt: ""                  # 整体覆盖内置判定倾向（preamble 优先于此）
  extra_prompt: ""                   # 补充审核规则：追加在口径之后，优先级更高

big:                                 # 大模型：语义复核 / 投稿整理 / 公众号代读
  enabled: true                      # false = 暂停调用，降级到小模型或规则
  timeout_sec: 60                    # 5–180
  concurrency: 2                     # 1–8
  temperature: null                  # 留空（null）= 请求不带该参数，沿用服务端默认；取值 0–2
  system_prompt: ""                  # 完全覆盖复核主提示词；留空 = 内置默认
  extra_prompt: ""                   # 补充审核规则：追加在默认口径之后，优先级高于默认口径

small:                               # 小模型：备用复核 / L4 开放集提取
  enabled: true
  timeout_sec: 60
  concurrency: 2
  temperature: null
  system_prompt: ""
  extra_prompt: ""

## 引擎编排与个人简报（ADR-049）

「按引擎编排」执行完整长流水线，不是只跑规则/JEV：

1. 规则分类器或 JEV 两层分类给出初判；
2. 低置信、JEV 失败或主/次类判定不足时，`auto` 依次调用**大模型深度分析 → 小模型复核**，直到结论稳定或可用层耗尽；
3. 需要时由小模型提取截止时间等开放字段；
4. 分发前按订阅者类别与关键词偏好生成 60–160 字个人简报，小模型优先、大模型兜底；全部失败仍发送原文模板，不阻断通知。

历史重审选择「按引擎编排」时同样走上述流程；「仅 JEV / 大模型 / 小模型」才是单层重审。

bias:                                # 审核偏向（三条工作流共用）
  stance: strict                     # strict=宁漏勿误（默认）| balanced=均衡 | recall=宁误勿漏
  escalate_on_low_conf: auto         # 低置信升级：auto=大模型→小模型递进 | none | small | big
  fallback_on_error: auto            # JEV 失败：auto=大模型→小模型→规则 | rules | small | big
  conflict: review                   # JEV 与 LLM 复核不一致时：jev | llm | review（保持 JEV 并标低置信）
  confidence_floor: 0.6              # LLM 复核置信度低于此值 → low_conf，0–1
  learn_from_review: true            # 把管理员纠偏样本作为 few-shot 注入 LLM 复核口径
  sample_limit: 6                    # 正 / 负样本各取最近几条，0–15
  shadow_rate: 0.0                   # 影子抽样比例 0–1：规则树判定后按比例送模型，只记录不生效
  shadow_layer: jev                  # 影子抽样用哪一层：jev | big | small
  breaker_failures: 3                # 一层连续失败多少次自动熔断，0 = 关闭熔断，1–50
  breaker_cooldown_sec: 60           # 熔断冷却秒数，5–3600；冷却结束自动恢复，也可在审核页手动复位
  scope_mode: all                    # 送审范围：all | exclude | only
  scope_sources: []                  # 配合 scope_mode 的来源列表：qq_group / web_crawl / user_report
```

**字段语义**：

| 字段 | 作用 |
|---|---|
| `jev.preamble` | 注入 JEV `state` 最前面的「审核口径」。题干（`cat` 各类别 criteria）唯一权威仍是 `tree.yml` 的 `categories`，这里不重复 |
| `jev.system_prompt` | 整体替换内置判定倾向（`preamble` 优先于此）；都没有时随 `bias.stance` |
| `jev.extra_prompt` | JEV 的补充审核规则，追加在口径之后（与 `preamble`/`system_prompt` 拼成同一段注入 `state`，上限 1500 字） |
| `*.system_prompt` | 为空 = 用内置默认口径；非空 = 整体替换默认口径。无论是否覆盖，类别清单、审核偏向、补充规则、纠偏样本都会自动追加 |
| `*.extra_prompt` | 推荐的可调入口：写个人或院系口径，如「实验室组会通知一律判 lecture」「只需知晓的转发不要标紧急」 |
| `bias.stance` | 同时影响三层：改写 JEV 的内置口径、写入 LLM 复核提示词的偏向段。`recall` 会放宽丢弃并抬高紧急度，仅在校准验证后使用 |
| `bias.shadow_rate` | 规则树（`CLASSIFIER=stub`）下评估模型质量的零风险方式：影子结论写 `labels(source=shadow)`，不进信息流、不触发分发 |
| `bias.scope_*` | 不送审的来源直接用规则分类器判定，不产生模型调用 |

**JEV 阈值**不在本文件，权威仍是 `tree.yml` 的 `thresholds.is_info_below`（低于则丢弃）与
`thresholds.low_conf_margin`（类别前两名概率差小于此值 → 低置信）；审核页的阈值滑块保存即写回 `tree.yml`，
与「配置」页编辑的是同一份数据。

**调用记录**：每次模型调用写入 `model_calls` 表——`endpoint`（jev | chat）、`model`、`layer`（jev | big | small | vision）、
`stage`（root | branch | review | normalize | ocr | wechat | extract | test）、`ref`（关联的 event / submission / 任务 id）、
`questions`（JEV 题数）、`resp_json`（原始响应，截断 4 KB）、`verdict_json`（判定摘要）、`latency_ms`、`trace_id`、
`in_tokens` / `out_tokens`、`ok`、`err`。失败调用同样落库，`ok=0`。

**人工纠偏**：`items.review_lock=1` 表示管理员已确认或已改写该条判定，历史重审默认跳过；
`labels(source=review)` 记录每一次「判对 / 纠偏」，同时是 `bias.learn_from_review` 的样本来源。

**重审模式**（审核页「历史重审」）：

| mode | 范围 | 写回 |
|---|---|---|
| `low_conf` | `items.low_conf=1` 且未锁定 | 类别 / 紧急度 / 低置信标记 |
| `recent` | 最近 N 条且未锁定 | 同上，并统计改判条数（校准提示词与阈值用） |
| `dropped` | 被 JEV 丢弃、记在 `filtered_log(stage=jev_drop)` 的事件 | 只出复核结论；勾选「恢复入库」才把判定为信息的写回信息流（不补发推送） |

**端点安全**：模型请求发出前校验端点，仅允许 http/https，并拒绝 localhost、环回、私有与保留地址
（防后台被利用把 Bearer 密钥发往内网或任意主机）。确需本地或局域网模型时显式设置
`ALLOW_PRIVATE_MODEL_ENDPOINTS=1`；默认关闭。

## bot 命令表

| 命令 | 作用 |
|---|---|
| `/sub 群 <群名/id> 类别 <中文类别...>` | 订阅（如 `/sub 群 年级大群 类别 活动 通知`） |
| `/unsub ...` / `/sub list` | 退订 / 查看当前订阅 |
| `/mute <HH:mm-HH:mm>` / `/digest on|off` | 免打扰 / Digest 开关 |
| 回复"不感兴趣" | 负反馈，进标注集（调关键词与阈值的依据） |
| `/group bind <群> kind=... course=...` | （管理员）绑定群画像 |
| `/role @<人> <角色>` | （管理员）配置发送者角色 |
| `/filter status` | （管理员）当前过滤模式 + 近 24h 计数（滤除 N / 其中关键词命中 M） |
| `/filter dry-run on|off` | （管理员）只记录不滤除 |
| `/filter audit [24h]` | （管理员）被滤消息中含关键词命中的清单（"我可能错过了什么"） |
| `/filter mode off` | （管理员）一键全量恢复 |

命令与 YAML 是同一份数据的双通道，全部读写经由单一配置管理器（单写者 / 原子写 / 热更新，ADR-018）。

## 环境约定（.env，见 .env.example）

```bash
# 分发与分类器开关
DELIVER_MODE=file          # file=测试期写 txt 到 outbox/<用户QQ>/（ADR-021）；qq=真实推送（后置）
CLASSIFIER=stub            # stub=假分类器（P1）；tree=JEV 分类树（P2）

# 目录（相对项目根；全部在项目内，不写系统目录）
DATA_DIR=./data            # SQLite（WAL）+ 日志 + outbox
LOG_DIR=./data/logs
CONFIG_DIR=./config
OUTBOX_DIR=./data/outbox   # 测试期分发目标：一个文件夹代表一个用户

# OneBot（NapCat 反向 WS：NapCat 来连我们；Win11 与香橙派之间只改这里）
ONEBOT_REVERSE_HOST=127.0.0.1
ONEBOT_REVERSE_PORT=3001
ONEBOT_TOKEN=change-me

# 模型
JEV_BASE_URL=https://tokenrhythm.studio/v1/systemone      # 完整接口地址（ADR-040：客户端不拼路径）
JEV_API_KEY=sk_...
JEV_MODEL=NeoHorse-Jev-4B   # JEV 请求体里的 model（「配置概览」页可改，保存后自动重启，ADR-039）
CHAT_BASE_URL=https://tokenrhythm.studio/v1/chat/completions   # 完整地址，可指向任意 OpenAI 兼容端点
CHAT_API_KEY=sk_...
CHAT_MODEL=neohorse-1-9b
ALLOW_PRIVATE_MODEL_ENDPOINTS=0     # 默认拒绝 localhost/环回/私有/保留地址的模型端点；只有用本地模型时才设 1（ADR-035）

# API Key 不能使用模板占位值（如 sk_在这里填平台密钥、sk_...、change-me），也不能包含中文或空白。
# 占位值会被视为未配置，不会发送请求；在「配置概览」保存时会直接提示修正。

ADMIN_QQ=100000            # 管理员（告警、复核队列接收人）
ADMIN_TOKEN=              # 后台鉴权令牌（进程级）；非本机监听必须设置，修改后完整重启进程
```

`ADMIN_TOKEN` 不通过「配置概览」页面修改。配置后浏览器会使用原生 Basic Auth 提示登录
（用户名 `admin`，密码为令牌）；脚本可使用 `Authorization: Bearer <ADMIN_TOKEN>`。
`ADMIN_HOST` 为 `0.0.0.0`、`::` 或局域网地址时，未设置 `ADMIN_TOKEN` 将拒绝启动。

**运行方式**（venv 与 pip 缓存均在项目内）：

```bash
py -V:3.13 -m venv .venv                      # 建虚拟环境（仅一次）
set PIP_CACHE_DIR=<项目根>\.pipcache          # pip 缓存也进项目，不写系统目录
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install -e .      # 可编辑安装
set PYTHONIOENCODING=utf-8                    # Windows 控制台中文输出
.venv\Scripts\python -m seu_alert.store.db     # 初始化 SQLite schema
.venv\Scripts\python -m seu_alert.smoke        # P0 冒烟（--seconds/--forever）
.venv\Scripts\python -m pytest                # 测试
```

## 代码骨架（src/ 布局，P0 已落地部分标 ✅）

```
src/seu_alert/
├── __init__.py
├── config.py          # ✅ 配置加载 + dataclass 校验（P3 扩为单一配置管理器）
├── contracts.py       # ✅ RawEvent / ClassifiedEvent 数据契约
├── smoke.py           # ✅ P0 冒烟：反向 WS 服务 + 事件打印 + 原始日志
├── adapters/
│   ├── __init__.py
│   ├── base.py        # ✅ Adapter 协议（后续爬虫/上报都实现它）
│   └── onebot.py      # ✅ OneBot 11 反向 WS 服务端 + 事件解析 + action 调用
├── pipeline/
│   ├── prefilter.py       # ✅ 发送者过滤 → 去重 → 关键词预筛（顺序不可反）
│   ├── classifier_stub.py # ✅ 配置驱动的规则分类器（CLASSIFIER=stub）
│   ├── llm.py             # ✅ Chat Completion 客户端（大/小/视觉模型；禁思考参数、退避重试、调用追踪）
│   ├── jev.py             # ✅ JEV /v1/decision 客户端：有界并发、退避重试、state 截断、响应校验（ADR-035）
│   ├── tree.py            # ✅ 按 tree.yml 驱动的分类树：L2 根调用 → L3 分支 → L4 提取（CLASSIFIER=tree）
│   ├── review.py          # ✅ 审核引擎：热配置口径与偏向、LLM 语义复核、历史重审、纠偏样本（ADR-035）
│   ├── telemetry.py       # ✅ 统一审核追踪：调用环形缓冲、活动任务、各层聚合、并发闸、熔断
│   ├── netguard.py        # ✅ 模型端点安全校验（仅 http/https，拒绝环回/私有/保留地址）
│   ├── extract.py         # ✅ 截止时间正则兜底 + L4 小模型归一化
│   └── matcher.py         # ✅ 订阅匹配
├── deliver/
│   ├── base.py        # ✅ Deliverer 协议与推送文案
│   ├── file.py        # ✅ 测试期：outbox/<用户QQ>/*.txt
│   ├── multi.py       # ✅ 多出口组合
│   ├── pushplus.py    # ✅ PushPlus 微信强推送
│   └── qq.py          # ✅ QQ 私聊推送
├── store/
│   ├── schema.sql     # ✅ 表结构
│   ├── db.py          # ✅ SQLite 连接 / schema 初始化 / 幂等列迁移
│   └── queries.py     # ✅ 管道读写函数
├── botcmd.py          # ✅ /sub /unsub /mute /digest /confirm /report
├── settings_io.py     # ✅ 配置行级读写（原子写）
├── settings_schema.py # ✅ 控制台全量配置的 schema 与校验
├── admin.py           # ✅ 后台管理（Flask + 自包含单页）
├── admin_review.py    # ✅ 后台「AI 语义审核」视图的页面片段与接口（ADR-035）
└── main.py            # ✅ 装配 + 启动

tests/                 # pytest
config/                # groups.yml / tree.yml / classification.yml / ai-review.yml 等
napcat/                # NapCat 解包目录（下载物，gitignore）
```
