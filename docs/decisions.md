# 决策记录（ADR）

> 版本 v0.1 · 2026-10-25 · 改决策时**新增** ADR，不静默修改旧条目。每条含：背景 / 决定 / 理由 / 被否方案 / 后果。

---

## ADR-001 框架选型：NapCat + OneBot 11

- **背景**：需要实时获取 QQ 群消息并私聊推送。用户原倾向 qq-chat-exporter。
- **决定**：NapCat 为首选，业务代码只对接 **OneBot 11 协议**，不对接具体框架。
- **理由**：qq-chat-exporter 定位是导出/归档（后端 Lagrange.Core，批量拉历史），没有事件流，做不了实时分类。OneBot 11 反向 WebSocket 提供实时消息事件。NapCat 跨平台、生态最大，且**支持 Linux/ARM64**（后续要迁香橙派）。
- **被否方案**：LLBot/LLOneBot（LiteLoaderQQNT 插件，寄生官方客户端，绑 Windows，迁不到 Debian）；go-cqhttp（2023 起归档停更）；Mirai（半停滞、风控针对）；Lagrange.OneBot（可用，作为备选）。
- **后果**：后端可随时更换，选错沉没成本为零。账号侧用小号（见 ADR-011）。

## ADR-002 分类与匹配分离

- **背景**：需求描述为"按多个用户的需求逐个分类"。
- **决定**：每条消息**只分类一次**（树输出 ClassifiedEvent），再匹配 N 个用户（本地查询）。
- **理由**：按用户分类会使模型调用量 = 消息数 × 用户数，免费额度不可持续；分离后模型成本只与消息量有关。
- **被否方案**：按用户逐个分类。
- **后果**：系统可从小范围试点扩展到全院；匹配层是纯本地逻辑。

## ADR-003 分类器主模型：JEV 结构化决策，而非 Chat 小模型

- **背景**：用户曾提出用 Chat Completion 小模型（neohorse-1-9b）做全流程语义分析；后自行纠正。
- **决定**：**分类/判断全部由 JEV（NeoHorse-Jev-4B，/v1/decision）完成**；Chat 小模型只做 L4 开放集信息提取（如 DDL 归一化）。
- **理由**：JEV 一次调用可并行 1~16 题且按打包输入 token 计费（题数几乎不增成本）；结构化输出（noul/choice/score）无 JSON 可靠性问题；小模型生成式调用贵且 1.9B 吐非法 JSON 需整套降级链，只留给真正需要生成的环节。
- **被否方案**：全流程 Chat 小模型分类（JSON 不可靠、贵、需 few-shot 兜底）。
- **后果**：三层工具分工原则成立（见 ADR-004）；分类器契约与模型实现解耦，可替换。

## ADR-004 三工具分工原则

- **决定**：封闭集的判断 → JEV；开放集的抽取 → Chat 小模型；字面匹配 → 规则；元数据（群/发送者） → 画像。模型调用量沿"免费 → 便宜 → 贵"单向递增。
- **理由**：每类工具做自己擅长且便宜的那段；任何"越界使用"（用小模型做判断、用 JEV 做抽取）都是成本和可靠性的双重浪费。
- **后果**：分类树的分层边界即按此划定；L4 只做归一化，不判类别。

## ADR-005 渠道画像：树的前几层用群+发送者免费先验

- **背景**：用户指出马原群出的就是马原信息、年级大群出竞赛/活动/任务、班干部群出通知任务/团课、辅导员出任务通知、教务处出学习绩点考试、课程老师出作业——群和发送者本身就携带强先验。
- **决定**：新增 L0 渠道画像（groups.yml，人工配置）：课程绑定、范围、角色表、角色→类别先验、画像预筛词。画像写入 state、免课程识别、定制预筛、支撑按群订阅。
- **理由**：把树的前几层从"推理"变成"查表"，课程绑定/范围判定/常见类别全部免费化；预筛词按群定制更紧。
- **被否方案**：全部类别判断交给模型（浪费且更不准）。
- **后果**：用户订阅以"群 × 类别"为轴（课程群即渠道）；需要新群 onboarding 流程（自动猜 + 人确认）；画像错误只影响路由不污染分类树，但需审计日志。

## ADR-006 发送者降级为先验，不是过滤门

- **背景**：初版预筛设计含"发送者白名单优先"层。用户指出：不能只读取给定发送者的消息——重要信息可能来自任何人（转发的同学、潜水的课代表、匿名提问后老师回答）。
- **决定**：发送者从 L1 过滤门撤出，只保留三处非门用途：① state 上下文；② 角色先验（影响 L3 分支与默认 urg）；③ 运营级过滤（bot 自身回声、入退群系统消息）。
- **理由**：发送者门 = 系统性漏报，漏的不是噪音是漏报。
- **后果**：去留只由内容判断（预筛关键词 → JEV is_info/cat）决定。后经 ADR-007 补充为"可选有损过滤器"形态。

## ADR-007 发送者白/黑名单：可选有损过滤器

- **背景**：用户要求可以有发送者白/黑名单功能，用于初步过滤避免达到模型并发限制，但**不能强制使用**。
- **决定**：按四原则实现——**默认关闭 · 可 dry-run · 可审计 · 一键恢复**。黑名单优先于白名单；角色表达优先于 user_id。
- **理由**：它是限流保命的静态闸，不是提准手段；白名单漏报代价高，须 dry-run 报告（24h 该滤 N 条、其中关键词命中 M 条）让人先看代价再决定。
- **后果**：过滤只发生在分类之前，不改变分类与分发语义；M 值成为该群"已知漏报基线"（验收项）。

## ADR-008 预筛链顺序：发送者过滤 → 去重 → 关键词

- **背景**：若先去重后过滤，A 群（黑名单发送者）的拷贝先登记内容 hash 后被滤掉，同一条通知在 B 群的拷贝会被去重判为"已见过"直接跳过。
- **决定**：发送者过滤必须排在去重**之前**；去重只注册通过过滤的消息。
- **理由**：反序是一个静默漏报 bug——过滤造成的丢弃污染去重状态。
- **后果**：顺序写入 architecture.md 关键不变量，测试需覆盖。

## ADR-009 去重 fan-in：一条 ClassifiedEvent 记录所有来源群

- **决定**：同内容通知在多个群出现只分类一次，ClassifiedEvent.groups 记录全部来源群；匹配时任一来源群命中用户订阅即推送。
- **理由**：省分类成本，不省分发覆盖面——各群订阅者都应收到。
- **后果**：dedup 与分发解耦；DDL 等提取字段全局唯一。

## ADR-010 部署路径：Win11 开发 → 香橙派 4 Pro 常驻

- **背景**：用户确认先在 Windows 11 打通工作流，之后迁到局域网内香橙派 4 Pro（RK358S/ARM64/6GB/Debian）。
- **决定**：业务代码（Python + SQLite + OneBot 客户端）全平台通用；迁移 = 改 .env 的 WS 地址与 token，零代码改动；所有路径/端口/token 配置化，零硬编码。
- **理由**：框架选型因此钉死 NapCat（LLBot 绑 Windows，迁不过去）。
- **后果**：SQLite WAL 单文件；NapCat arm64 部署方式（Docker 多架构镜像或 Python 直跑）待验证；无头环境扫码登录入口提前试通；掉线看门狗为刚需。

## ADR-011 试点策略：小号 + 现有群 + 金标准集 + 主号当测试用户

- **背景**：小号内好友与群聊并非课程群与同学；类别分布严重失衡（灌水负类极多、正类极少）。
- **决定**：用注册过一段时间的**小号**（不用主号、不用刚注册的号）；先用小号全部群做功能测试；造 30~50 条真实课程通知作**金标准集**（贴测试群或存文件）；**主号加小号为好友当第一个测试用户**。
- **理由**：试点群证明不了正类召回，金标准集同时是验收基准和回归测试；自己就能端到端验证推送，不用拉同学。
- **后果**：SRTP 等类别若试点群没有，从复制真实通知补、验收标注"样本外"；验收标准含按群分组统计。

## ADR-012 9 类分类体系 + cat2 次类别

- **背景**：初版 7 类；讨论中用户补充了事务任务（收集填写/团课/大会/集合）和 SRTP 科研项目流程两类真实存在的内容。
- **决定**：9 类：homework / exam / competition / research / exchange / lecture / task / notice / chat。SRTP、大创、国省创合并为 `research`（同一项目制家族），阶段用 L3 `stage` 封闭集表达。增设 `cat2` 次类别（同 cat = 无）解决跨界消息。
- **理由**：类别是订阅和分支的路由轴，必须 MECE 且边界可观察；拆成"SRTP 六个阶段类"会爆炸，收敛为一类 + stage 字段。
- **被否方案**：7 类（漏 task/research）；按阶段拆类。
- **后果**：choice 从 7 扩到 9 项；accuracy 不达标时的后备是"按画像收窄选项集 + other 逃逸 + 逃逸后全量重判"（扩展点已留，未启用）。

## ADR-013 推送分层：紧急即时 + 防抖，其余 Digest

- **背景**：用户担心"只能汇总后定时统一发布"。
- **决定**：urg ≥ instant_min_urg（默认 2）且非免打扰 → 即时推（5~10 秒防抖合并同波爆发）；其余进早晚 Digest。
- **理由**：定时汇总不是缺陷是防扰民功能；关键是分层不是二选一。
- **后果**：免打扰时段默认 23:00–07:00；Digest 时间点待定（见 open-questions.md）。

## ADR-014 分发通道：QQ 私聊为主，微信降级

- **决定**：QQ 私聊做主通道（免费、实时、同一 bot）；微信侧用 WxPusher/Server酱 类推送服务转发，或先只做网页版 Digest。
- **理由**：个人微信没有可靠的非官方框架。
- **被否方案**：个人微信非官方方案（不存在可靠实现）。

## ADR-015 学习通/雨课堂：两步走

- **决定**：第一步"用户转发/截图上报"——用户把学习通、雨课堂消息转发给 bot，零 cookie 零封号风险，走同一条管线；第二步再评估 cookie 版直连。
- **理由**：cookie 版易失效、有 ToS 风险；转发上报先解决有无问题。
- **后果**：无 OCR（用户明确不要）；截图仅存档，截止时间靠转发文本。

## ADR-016 限流五层防线

- **决定**：去重（免费）→ 关键词预筛（免费）→ 发送者过滤（可选有损）→ 有界并发队列 + 指数退避 → 压力降级（队列积压/429 频繁时临时切"仅关键词强命中"或 digest-only，按群公平降级）。
- **理由**：429 是容量限流；静态闸（人配置）与动态闸（系统自保）互补；**宁可晚到，不可静默丢**。
- **后果**：超时请求按内容 hash 幂等，不无条件重试（API 文档要求）；traceId 留档。

## ADR-017 neohorse-1-9b 禁思考参数

- **背景**：用户此前已定位：该模型只接受"不思考"，任何推理档位字段都导致 400（模型/网关自身限制，与客户端/插件无关）。
- **决定**：L4 客户端封装前先用最小请求（空 system + 一条 user message、无 reasoning 字段）验证 200；请求禁止携带任何思考参数。
- **后果**：写进 architecture.md 模型接入硬约束；这是封装第一个连通性测试。

## ADR-018 配置双通道：bot 命令 + YAML，单一配置管理器

- **背景**：用户确认（2026-10-25）画像/过滤器配置要双通道。
- **决定**：所有 YAML 读写经由**单一配置管理器**：单写者原则（命令通道不直接写文件）、原子写（tmp + rename）、写前重读、mtime 监听热更新。人和命令改的是同一份数据、同一把锁。
- **理由**：双通道最大风险是双写冲突（命令写一半、人编辑一半）；热更新失败时旧配置继续生效并告警，不做"失败就重启"。
- **后果**：botcmd 只产"意图"，配置管理器执行写；`/config rollback` 保留上一版本。

## ADR-019 搭建顺序：先完整规划后动手，垂直切片推进

- **背景**：用户确认（2026-10-25）先写完整搭建规划与各步方案，再开始搭骨架。
- **决定**：按 docs/build-plan.md 的 P0→P5 推进：管道先于模型（假分类器贯通）、模型先于校准（harness 就绪）、校准先于试点、试点先于迁移。每阶段出口 = 验收条目变绿 + 可回滚开关。
- **理由**：管道正确性不依赖模型质量，两者可分别调试；每个阶段独立可验，问题不跨阶段传染。
- **后果**：build-plan.md 是施工唯一依据；阶段出口未达不进入下一阶段。

## ADR-020 技术栈：Python 3.11+ / 自写薄 OneBot 客户端 / SQLite

- **背景**：需要定语言与依赖边界。
- **决定**：Python 3.11+ / asyncio；httpx + websockets；PyYAML + dataclass 校验；SQLite（aiosqlite，WAL）；APScheduler；pytest。**不用 nonebot2 等 bot 框架**，OneBot 客户端自写薄层（反向 WS + action 封装）。
- **理由**：中文日期解析生态（dateparser/chrono）；管道是我们自己的状态机，框架的控制反转不值得；依赖最少 = 迁移到香橙派最省。
- **被否方案**：nonebot2（插件体系与我们的管道重叠、升级包袱）；Node/TS（日期解析与 NapCat 生态弱一点）。
- **后果**：venv 与 pip 缓存全部指向项目目录（用户硬性约束）。

## ADR-021 测试期分发：文件模式（outbox/<用户QQ>/*.txt），不做真实推送

- **背景**：用户要求（2026-10-25）测试与完善筛选机制阶段**不做真实 QQ 推送**，推送改为写 txt 并分发到项目目录下按用户分的文件夹（一个文件夹代表一个用户）。
- **决定**：deliver 层可插拔（`DELIVER_MODE=file|qq`）：测试期默认 `file`——`data/outbox/<用户QQ>/` 下每条推送一个 txt（命名 `<时间戳>_<cat>_<事件短id>.txt`，Digest 写 `digest-<date>.txt`），文案与 QQ 推送同模板；真实 QQ 推送（deliver/qq.py）后置，试点审批后再开。
- **理由**：零风控零打扰；产物可直接检查；模板先行保证日后切 QQ 只是换出口。
- **后果**：acceptance A3-A5 口径改为文件断言；"不感兴趣"负反馈在文件模式不可用（改由管理员直接标注 labels）；outbox 与 data/ 全部 gitignore。

## ADR-022 SEU 项目接入：消费输出库，不重写爬虫

- **背景**：用户已有两个验证通过的东南大学网站项目（seu-projects-test/ 下）：**SEU-Monitor**（Go，教务处六栏目监控，CAS 认证 + zju-connect VPN + 飞书推送，归档到 `web/教务处/<栏目>/<标题--ID>/{meta.json,text.md,attachments/}`）和 **SEUdaily**（TS/Python 校园助手，网页库 `web-files/metadata/<sha>.json` + `files/<host>/<section>/<notice>/<sha>.md`，监控 jwc/cse/news 三站）。本项目需要学校网站通知源（原 P6 规划）。
- **决定**：**消费两个项目的输出库**，在本项目内实现 web 采集适配器（`adapters/web/`）：`seu_monitor` 扫归档目录、`seudaily` 扫网页库，统一转 RawEvent（source=web_crawl，合成群 = 站点级 `web-jwc` / `web-cse`），进同一条分类树与订阅匹配。**不重写、不 fork 爬虫逻辑**；两个项目的更新互不影响。
- **理由**：爬虫（CAS 登录、反爬、VPN、HTML 解析）是他们已验证的核心资产，重写=双倍维护；输出库是稳定接口；群=站点级足够订阅（栏目级细分留作后续）；SEUdaily 与 SEU-Monitor 在教务处重叠的部分由内容去重自动合并（fan-in）。
- **被否方案**：fork/内嵌爬虫代码（维护分叉）；webhook 接收（SEU-Monitor 只推飞书，格式不适合当数据源）。
- **后果**：web-sources.yml 配置 root 与间隔；首次扫描全量 backfill，之后增量（web_seen 表）；SEUdaily metadata 无发布日期 → ts 用文件 mtime（抓取时间）；未配画像的站点通知会被通用词预筛挡掉（漏检可控，配画像即恢复）；SEU-Monitor 在 Linux/WSL 跑监控，Windows 侧读其归档（root 可指向 WSL 挂载路径或 \\wsl.localhost）。

## ADR-023 引擎定位与投稿提取栈

- **背景**：本引擎定位为「校园信息聚合与强提醒」类产品的内容与决策引擎，前端触点由独立仓库负责：个人公众号投稿 + OCR+LLM 提取 + 双按钮核验 + PushPlus 微信强推送（截止前 24h/3h）+ 临期提醒。
- **决定**（2026-10-25 拍板）：
  1. **定位**：seu_alert 作为**内容与决策引擎**（多源采集 → JEV 分类树 → 提取 → 订阅匹配 → 提醒调度），公众号/H5/PushPlus 为前端触点；bot 保留为**内部增强通道**（我方主动接入部分群，不专门维护适配，NapCat 登录暂缓）；
  2. **OCR 纳入**：投稿提取层 = **OCR/视觉模型（Chat Completion 协议）→ 大模型（可选层）→ 小模型（备用层）** 的降级链；JEV 分类树**保留用于分类**（不替代）；
  3. **模型接入统一走 Chat Completion 协议**（大模型/小模型/免费视觉模型/讯飞类 OCR）；专用 OCR 协议接口（如讯飞通用 OCR）作为 provider 之一可插拔；
  4. QQ 私聊仅内部测试通道；先本地实现全部引擎侧能力。
- **理由**：前端触点（公众号 + PushPlus）已实测可用，产品与增长层是独立方向；引擎层复用已落地的采集/分类/订阅资产，并补齐其中最重的「临期强提醒」与「投稿提取」缺口；网站采集可直接自动化原本需要人工维护的全校讲座/教务事件。
- **被否方案**：另起独立产品线（重复投入）；bot 作为产品主通道（封号与隐私风险，明确回避）。
- **后果**：引擎侧新增三能力（PushPlus 分发、deadline 提醒调度、用户投稿通道）+ 两数据层复用（labels/votes 核验、课程别名词典）；H5 看板由前端侧负责，引擎提供数据导出。工作项列入 build-plan P7。

## ADR-024 全院系覆盖 + 劳动教育推送器源码接入

- **背景**：① SEUdaily 只监控计软智学院（cse）一个学院站点，产品需求是覆盖**东南大学全部学院**并按学院订阅；② 用户已有项目 SEU-Labor-Course-Pusher（Rust+WebView2，监控劳动教育平台新课 + PushPlus 推送，仓库 zz6zz666/SEU-Labor-Course-Pusher，已克隆至 seu-projects-test/），要求**只用其源码、不接打包 exe**；当前非校内网，不测试连通性，保证可用即可。
- **决定**：
  1. **全院系**：从东南大学官网院系设置页自动发现 **33 个学院**通知列表页（WebPlus CMS `/<id>/list.htm`，scripts/discover_colleges.py），落 `config/colleges.yml`；新增 `seu_colleges` 异步扫描器（列表解析 + 文章页 arti_title/arti_update/wp_articlecontent 提取 + 页脚截断）；每学院一个 `web-<key>` 画像群，订阅粒度 = 学院 × 类别。chem/math/futuretech/bme 四院首页未发现列表页，留配置位后续补。
  2. **劳动教育**：移植 Rust 源码三块到 `adapters/web/labor.py`——`site.rs` 课程表解析（table#c_app_page_index_XuanKe_table、列偏移探测、td-data、已满/已截止）、`watcher.rs` 的 diff 语义（unique_id=课程名|时间，由 web_seen 承担）、`login.rs` 的 CAS 无浏览器登录（探测验证码 → RSA 公钥加密密码 → casLogin → 票据兑换）；会话优先 cookie（env/文件），CAS 自动登录兜底，需短信/验证码时 NeedManual 跳过本轮并告警。**推送复用本项目 deliver 层**（PushPlus/file/qq），不用其 exe。
  3. WebPoller 的 scanner 支持异步（文件扫描器同步、学院/劳动教育异步）。
- **理由**：学院站与教务处同构（WebPlus），直采可控且与另两源互补；劳动教育的登录/解析是验证过的资产，移植优于重写；新课程通知天然接入分类与订阅（web-labor 群）。
- **被否方案**：改 SEUdaily 的 notice_categories.json 让它爬全院系（其抓取由助手使用时触发、非定时，不满足"监控"）；接 exe（违反用户要求且无法融入管道）。
- **后果**：web 采集源增至 4 个；groups.yml +34 画像（33 学院 + web-labor）；新增依赖 cryptography（RSA）；测试 95 项（含真实页面夹具与 CAS 全流程 mock）；劳动教育会话走 .env（LABOR_USERNAME/PASSWORD 或 LABOR_COOKIES）。

## ADR-025 公众号免登录监控（模型代读）+ 人文讲座监控接入

- **背景**：① 用户要求接入**免登录监控微信公众号**能力：多账号、由大/小模型代读汇总，默认监控「东南大学文化素质教育中心」，提取**活动题目/活动时间/活动地点（校区着重+教室）/报名途径**（文字路径如"数智东南-工作台-学业生活-素质讲座"即可，不提取二维码）；② 附加接入 seu-lecture-cli（wynter-yaxley，讲座预约工具），**只用其监控能力，不用预约/抢票**。
- **决定**：
  1. **公众号（`adapters/web/wechat_mp.py`）**：免登录三段——搜狗微信**文章搜索**（type=2，按公众号名；账号搜索 type=1 实测返回空，弃用）→ `/link?url=` 跳转解析（`url += '…'` 片段与 `var url='a'+'b'` 两种拼法）→ mp.weixin.qq.com 公开文章页（rich_media_title/js_content）；**大/小模型代读**（Chat Completion，JSON 契约 is_lecture/title/time/campus/room/signup_path/summary）；**校区着重显示**（`【九龙湖校区】`前缀+地点行）；模型判非讲座不入库；未配模型降级原文入库。多账号 `config/wechat-mp.yml`，群 = `web-mp-<key>`。
  2. **人文讲座（`adapters/web/seu_lectures.py`）**：移植 seu-lecture-cli 的 `parse_lectures` + `queryActivityList.do` 分页 + CAS 登录（收敛到共用 `cas.py`）；**不移植** reserve/captcha/clock；讲座 → 群 `web-lecture`，文案含预约开放时间与余量，注明"仅监控不代预约"。
  3. **共用 CAS**（`adapters/web/cas.py`）：劳动教育与讲座监控共用同一套 auth.seu.edu.cn 无浏览器登录（探测验证码→RSA 加密→casLogin→票据兑换）。
- **理由**：搜狗文章搜索是当前少数可用的免登录发现通道（mp 文章页本身公开）；模型代读把非结构化文章变成结构化字段；讲座监控复用已验证项目的解析，规避自研风险。
- **被否方案**：搜狗账号搜索 type=1（实测空结果）；第三方 RSS 中转（不自托管、不稳定）；使用 seu-lecture-cli 的预约/抢票（用户明确排除）。
- **后果**：web 采集源增至 6 个；测试 109 项（真实搜狗页面夹具+跳转解析+模型代读 mock+讲座解析移植）；**已知限制**：搜狗风控（验证码→跳过本轮，间隔 ≥1800s）、搜狗索引可能滞后、提取质量取决于配置的模型层。

## ADR-026 便携版打包 + 后台管理界面

- **背景**：需要把引擎做成**便携版软件**分发给校内非技术用户（无需安装 Python 即可运行），以便验证**人文讲座与劳动教育的监控与订阅**；要求**先做后台管理人员界面**、PushPlus 分发、**先打基础后续再配置**。
- **决定**：
  1. **后台管理**（`src/seu_alert/admin.py`，Flask + 自包含单页，无构建无外部静态文件）：监控源状态（上次扫描/新增/错误/立即扫描）、最近信息流、订阅管理（群×类别 增删查，原子写 YAML）、PushPlus 测试推送（token 页内可填）、配置概览（密钥脱敏）。items 查询走**独立 SQLite 连接**，不与监控 loop 争抢（学院源一轮扫描数分钟，走 loop 会堵死页面）。
  2. **便携打包**：PyInstaller **one-dir**（符合用户 one-dir 偏好）；`runtime_root()` 冻结模式下把数据/配置解析到 **exe 同级目录**（不写 %APPDATA%、不写系统目录）；构建脚本 `scripts/build_portable.ps1` 产出 `dist/seu_alert-portable/`（exe + config/ + .env.example + 使用说明.md），整 folder 发给使用者，无需 Python。
  3. **使用者文档** `docs/portable-readme.md`：双击 exe → 浏览器开后台 → 填 PushPlus token 与讲座/劳动教育 CAS 账号 → 观察监控与推送；日志在 logs/。
  4. **基础版边界**：可改配置仍在 config/*.yml 与 .env（页内只读展示）；订阅保存后重启生效（P3 配置管理器落地前）；QQ 通道（main.py）与便携版（admin.py）双入口并存。
- **理由**：校内使用者是实际使用者，后台界面让他们能自证链路（扫描→信息流→推送）并回传日志；PyInstaller one-dir 是 Windows 零依赖分发的标准解；焦点源（讲座/劳动教育）需校内网，恰好由他们验证。
- **被否方案**：安装包（inno setup，打包脚本已预留但本轮不做）；Web 部署（使用者无服务器）；Electron/Tauri 桌面壳（过重）。
- **后果**：测试 124 项（含 admin API 桩测试 8 项）；新增依赖 flask/pyinstaller（构建期）；`spawn_web_pollers` 重构为 Runtime 持有 pollers（main.py 与 admin.py 共用）。

## ADR-027 订阅文件移出版本库（与 .env 同一约定）

- **背景**：安全排查发现 `config/subscriptions.yml` 被 git 跟踪；该文件记录用户 QQ 与订阅偏好（个人信息），正式使用后一旦 `git add` 即入库，构成隐私泄漏面。
- **决定**：沿用 `.env` 的既定约定——**真实文件不入库，模板入库**：
  1. 新增被 git 跟踪的模板 `config/subscriptions.yml.example`（占位 QQ/群号，含注释说明）；
  2. `config/subscriptions.yml` 加入 `.gitignore`，并 `git rm --cached` 解除跟踪（本地文件保留）；
  3. `Settings.ensure_dirs()` 增加引导：真实文件不存在时自动从 `.example` 复制生成；模板也不在（极端情况）则退化为空订阅，保证启动不中断；
  4. `scripts/build_portable.ps1` 同步把模板拷进便携版 `config/`（首次启动自动生成真实文件）。
- **理由**：与 `.env` / `.env.example` 完全一致的心智模型，最小改动、零迁移成本；引导逻辑保证全新克隆与便携版开箱即用。
- **被否方案**：给 `subscriptions.yml` 加占位提交并只靠 `.gitignore`（文件已跟踪时 ignore 无效，必须 `git rm --cached`）；把用户 QQ 改成哈希/脱敏存储（订阅匹配依赖可读 QQ 查 users 表与 outbox 目录，改动面过大）。
- **后果**：真实订阅从版本库消失（消除一处 PII 泄漏面）；测试 127 项（新增 `TestEnsureSubscriptionsBootstrap` 3 项：从模板生成 / 不覆盖已存在 / 无模板退化空订阅）；文档（config.md / runbook.md / portable-readme.md）同步说明。

## ADR-028 GitHub Actions 自动构建分发 + Linux 服务器版

- **背景**：① 用户要求增加 GitHub 工作流，自动构建并分发便携版；② Windows 平台专用构建源码需归置到项目内 `win/` 目录；③ 再补一份 Linux 服务器版，同样由工作流构建分发。
- **决定**：
  1. **源码归置**：Windows 便携版构建源码移入 `win/`——`win/build_portable.ps1`（原 `scripts/build_portable.ps1`）、`win/portable_entry.py`（原根目录）、新增 `win/README.md`；**产物仍输出到项目根 `dist/`**（`dist/` 已 gitignore），符合用户"产物不散落"的偏好。
  2. **Linux 服务器版**（`linux/`）：新增无头入口 `server_entry.py`（`admin.main(host=0.0.0.0, open_browser=False)`，`ADMIN_HOST`/`ADMIN_PORT` 可覆盖）、构建脚本 `build_server.sh`（PyInstaller one-dir，不加 `--windowed`）、systemd unit `seu_alert-server.service`、`linux/README.md`；产物 `dist/seu_alert-server/` + `dist/seu_alert-server.tar.gz`。
  3. **工作流** `.github/workflows/build.yml`：`test`（ubuntu，pytest）→ `win`（windows-latest）+ `linux`（ubuntu-latest）并行构建 → 上传 artifact；`release` job（`needs: [win, linux]`）在 **tag `v*`** 或手动勾选时用 `softprops/action-gh-release` 上传两份产物。`permissions: contents: write`。
  4. **脚本 CI 兼容**：构建脚本支持参数/环境变量（`-Python`/`$PYTHON`/`$OUT`），本地优先用项目内 `.venv`，CI 回退到 runner 的 `python`/`python3`；统一设 `PYTHONPATH=src` + `--paths src`，避免依赖 `pip install -e .`。
  5. **产物校验**：win 校验 `seu_alert.exe` 与 zip 存在，linux 校验可执行文件与 tar.gz 存在，缺失即 fail。
- **理由**：GitHub Actions 是零自建服务器的标准分发通道；`win/`/`linux/` 按平台分目录使仓库结构清晰；无头服务器版复用同一 admin 后端（Flask），只改绑定地址与浏览器行为，改动最小；先跑 pytest 再构建，避免把测试失败的产物发出去。
- **被否方案**：用 GitHub Pages / 自建 NAS 分发（无 Release 语义）；Linux 版用 Docker 镜像（用户明确要二进制 + systemd，且镜像构建在 runner 上更重）；把构建产物也提交进仓库（体积膨胀且不可追溯）。
- **后果**：新增 `win/`（3 文件）、`linux/`（4 文件）、`.github/workflows/build.yml`；`scripts/build_portable.ps1` 与根 `portable_entry.py` 迁移；runbook 新增第 12/13 节；测试仍 127 项全绿（本 ADR 未改业务代码）；**注意**：仓库尚无 git remote，工作流在首次推送到 GitHub 后生效。

## ADR-029 教务处直采（自包含采集）+ 许可边界核查

- **背景**：用户希望把参考项目的源码整合成统一架构，不再只是「读取其输出库」。核查发现 SEU-Monitor（Go，教务处监控）**无 LICENSE 文件**（本地与上游 GitHub 均无，21 个 Go 文件也无版权头），按著作权法默认保留所有权利，不可复制其源码。曾误判「其依赖是 AGPL，故其本身是 AGPL」——核查后不成立：`internal/monitor/licenses/AGPL-3.0.txt` 是 SEU-Monitor 下载 **zju-connect**（可选外部 VPN 核心）时随附写入的许可证副本（`vpn.go` 的 `coreNotices()`）；其 `go.mod` 依赖只有 BSD-3-Clause 的 `golang.org/x/*`；AGPL 的传染方向是「污染下游」，不是「向上赋予授权」。
- **决定**：
  1. **教务处六栏目改为自研直采**（`adapters/web/jwc.py`）：按 WebPlus CMS **公开 HTML 结构**独立实现列表解析（新版 `news-list-item` / 旧版 `td.main` 两种模板）、正文容器提取（`wp_articlecontent` / `Article_Content` + 页脚截断）、附件链接识别（pdf/doc/xls/ppt/zip…）。**未复制 SEU-Monitor 的 Go 源码**。
  2. **配置** `config/jwc.yml`：六栏目可增删（zxdt/jwxx/xjgl/sjjx/gjjl/cbxx）；缺省内置同款六栏目，文件缺失也能跑。
  3. **新 kind `jwc`** 加入 `WEB_KINDS` 与 `SCANNERS`；`web-sources.yml` 新增 `jwc` 源替换旧的 `seu-monitor` 源。
  4. **旧通道保留但默认停用**：新增 `WebSourceCfg.enabled`（`enabled: false` 不参与轮询），`seu_monitor` 源标为 false。若仍想在 WSL 跑 SEU-Monitor，改回 true 即可继续消费其归档。
  5. **NOTICE 如实记录**：SEU-Monitor 条目写明「许可未声明 / 未获作者授权 / 本次未复制其源码」，并澄清那个 AGPL 文件属于 zju-connect。
- **理由**：自研直采让 seu_alert **自包含**——不再需要先在 WSL 里跑一个 Go 程序生成 `store/` 才能工作，消除最脆弱的外部依赖；同时绕开无许可项目的复制风险。学院站（ADR-024）已是同构直采，教务处沿用同一套解析思路，架构统一。
- **被否方案**：① 直接移植 SEU-Monitor 的 Go 源码（无许可，侵权）；② 继续只读其输出库（用户明确要求整合架构而非只读数据）；③ 等作者授权后再做（用户知晓风险后选择先推进可合法实现的部分）。
- **后果**：新增 `adapters/web/jwc.py`（约 290 行）、`config/jwc.yml`、`tests/test_jwc.py`（15 项）、`tests/fixtures/jwc_list.html` + `jwc_article.html`；`WEB_KINDS` 加 `jwc`；`WebSourceCfg` 加 `enabled`；`web-sources.yml` 停用 `seu-monitor`、新增 `jwc`；测试 127 → **145 项全绿**。**遗留**：若要直接移植 SEU-Monitor 的 Go 代码，仍需先取得 miunerofrade 书面许可；SEUdaily 等三源仍是 MIT 合法移植，暂无变化。

## ADR-030 采集错误自然语言化 + SEU-Monitor 源按需启用

- **背景**：后台监控源表格直接展示 `repr(e)`——如 `ConnectError('[Errno 11001] getaddrinfo failed')`、`LectureError('讲座列表响应非 JSON: <!DOCTYPE html>…')`，运营人员无法判断原因；用户要求"为可能的报错都加上映射，映射到自然语言"。同时用户要求把 SEU-Monitor 归档源重新加入轮询。
- **决定**：
  1. **统一错误映射**（`adapters/web/errors.py`）：`friendly_error(exc)` 沿 `__cause__/__context__` 链收集类名与消息，映射 DNS 失败 / 连接拒绝·重置 / 超时 / TLS / HTTP 401·403·404·429·5xx / 返回 HTML 而非 JSON（登录页·反爬·接口改版）/ 账号未配置 / CAS 登录失败 / 验证码·短信 / 会话失效 / JSON 解析 / 本地文件缺失 / YAML 格式；兜底剥离 HTML 标签后截断。**UI 只说人话，原始 repr 仍打印到控制台**。
  2. **接线**：`WebPoller.run_forever` 写 `stats["last_error"] = friendly_error(e)`；`admin.py` 的 API `guard` 同样映射（手动扫描失败不再抛原始 traceback）；手动扫描失败回写 poller 的 `errors`/`last_error`，表格立即刷新。
  3. **待重启状态**：`status()` 增加 `pending_restart`（配置 enabled 但启动时未注册 poller）。前端显示「待重启」，手动扫描提示"改完配置需重启后台进程"，避免误判为"正常但无数据"。
  4. **SEU-Monitor 重新启用**：`web-sources.yml` 的 `seu-monitor` 改 `enabled: true`（ADR-029 的 jwc 直采继续保留，重叠通知由内容去重合并）。归档为空时每轮新增 0、不报错；有 `web/教务处/<栏目>/<标题--ID>/meta.json` 即自动入库。
- **理由**：错误信息是运营动作的入口，可读性直接决定排障效率；集中一处映射避免各 adapter 文案漂移；原始堆栈留控制台兼顾开发排障。SEU-Monitor 与 jwc 直采是不同通道（前者保留附件归档），并存成本低。
- **被否方案**：在 UI 展示原始 traceback（吓人且泄露内部路径）；每个 adapter 各写错误文案（重复、易漂移）；删除 seu-monitor 源（用户明确要求保留）；为 SEU-Monitor 重写爬虫（ADR-022 只消费输出库，且 ADR-029 许可边界不允许复制源码）。
- **后果**：新增 `errors.py`、`tests/test_web_errors.py`（9 项）；`base.py` / `admin.py` 接入；测试 145 → **160 项全绿**；README / docs/config.md / docs/runbook.md 同步 SEU-Monitor 已启用。**注意**：SEU-Monitor 需重启后台进程后注册 poller；归档数据仍由 Go 程序在 WSL 生成（本机暂无 Go/二进制，教务处内容已由 jwc 直采覆盖）。

## ADR-031 Windows 原生 SEU 归档生成器 + 人文讲座三渠道

- **背景**：① ADR-030 后 SEU-Monitor 源虽已启用，但归档需运行 Go 程序；用户环境是 Windows（无 Go/WSL），要求"优化成 Windows 支持"。② 用户要求人文讲座除预约系统外，还要有**公众号渠道**与**学校人文素质讲座网站渠道**。
- **决定**：
  1. **Windows 原生归档生成器**（`src/seu_alert/tools/seu_archive.py`）：复用 `jwc.py` 直采（ADR-029，公开页面、未复制 Go 源码），把结果写成 SEU-Monitor 兼容归档 `web/教务处/<栏目>/<标题--ID>/{meta.json,text.md}`。命令：`.venv\Scripts\python -m seu_alert.tools.seu_archive --once`。无需 Go/WSL。
  2. **去重一致性**：`text.md` 只写正文（不含 `# 标题/来源`），使 `seu_monitor` 回读出的 `text` 与 `jwc` 直采逐字一致 → 内容哈希相同，两条通道自动去重合并（一条 item、多来源群），不产生重复信息流。
  3. **站点 ID 安全**：部分栏目会转载站外公众号文章（`notice_id` 是 URL），归档目录名对 URL 取 `sha256[:10]` 短哈希，避免 Windows 非法路径字符。
  4. **人文讲座网站渠道**：`jwc` 加载器支持同文件 `group_id/group_name` 覆盖；新增 `config/lecture-site.yml`（文化素质教育 + 六朝松大师讲堂）与 `lecture-site` 源，群 = `web-lecture`。
  5. **公众号渠道**：`wechat-mp.yml` 账号支持可选 `group_id`；默认「东南大学文化素质教育中心」设为 `web-lecture`，讲座并入同一频道。
- **理由**：本机与生产都可能没有 Go 环境，而教务处公开页面直采已在项目中成熟（ADR-029）；用同一解析器生成归档，既满足"消费 SEU-Monitor 归档"的架构，又消除外部二进制依赖。讲座三渠道共用 `web-lecture`，用户只需订阅一次。
- **被否方案**：下载并运行 SEU-Monitor 第三方二进制（供应链风险、Windows 无官方产物）；继续要求 WSL/Go（用户环境不支持）；直接抓公众号链接作为网站渠道（不稳定且重复）；新写一个讲座站点专用解析器（与 jwc 同构，重复代码）。
- **后果**：新增 `tools/seu_archive.py`、`config/lecture-site.yml`、`tests/test_seu_archive.py`（7 项）；`WebNotice` 增加 `column/notice_id`；`jwc.load_group`、`wechat_mp` 的 `group_id` 覆盖；`groups.yml` 的 `web-lecture` 更名并扩充预筛词；测试 160 → **166 项全绿**；真实站点实测：归档写入/回读 6 条、讲座网站渠道 2 条（群 `web-lecture`）。**注意**：`lecture-site`/`seu-monitor` 新源需重启后台进程后注册；公众号链路仍受搜狗风控影响。

## ADR-032 分类配置拆分 + 来源白名单 + 历史信息流重分类

- **背景**：用户指出项目缺少分类配置，信息流里“作业/竞赛/通知”大量误判，并明确“不同信息源要有不同的分类方法，来自网站的不可能有作业分类”。原实现把关键词规则硬编码在 `classifier_stub.py`，且用全文匹配，网站正文里的“作业/大赛/交流”等词污染标题判断。
- **决定**：
  1. **两份独立配置**：`config/classification.yml`（本地规则分类树：rules / overrides / prefix_categories / source_categories / group_categories / fallback）与 `config/tree.yml`（JEV 分类配置：categories / root / branches / thresholds）。规则分类器读前者，JEV 读后者，互不耦合。
  2. **标题优先**：标题命中 ×200、正文命中 ×100；只要标题有命中就不再考虑正文。`web_crawl` 只看标题（正文常是新闻稿噪音），QQ 群消息才回退正文；剥离标题开头的【学院/栏目】前缀，避免“统计学院/国际学院”被当成关键词。
  3. **标题级覆盖**：公示/名单/获奖 → 强制 notice；新闻/报道（顺利举办、荣获、开幕、获评…）→ 强制 notice；`prefix_categories` 让【讲座】【国际交流】等前缀直判类别。
  4. **来源/频道白名单**：`source_categories.web_crawl` 不含 `homework`；`qq_group` 才允许 homework；`group_categories` 对 `web-lecture`（lecture/task/notice）、`web-labor`（task/lecture/notice）进一步收紧。命中类别不在白名单时整条规则跳过，最终落到白名单内的 notice。
  5. **历史重分类**：新增 `scripts/reclassify_items.py`，逐条读 `items.raw_text`（网站条目按 group 前缀推断来源），按新规则重算 `cat/cat2`；默认 dry-run，`--apply` 写回。
- **理由**：来源决定类别空间——课程作业只可能来自 QQ 课程群或投稿；把这条约束放进配置而不是代码，后续加源/加频道不用改分类器。标题优先解决了网站正文噪音，重分类脚本让历史数据与新规则一致。
- **被否方案**：继续硬编码关键词（不可运维）；只按正文匹配（误判率高）；给每个站点写独立分类器（重复且难维护）；只修数据库不改线上分类器（新数据继续错）。
- **后果**：新增 `config/classification.yml`、`tests/test_classifier_rules.py`（8 项）、`scripts/reclassify_items.py`；`tree.yml` 增补 categories/thresholds；`classifier_stub.py` 改为配置驱动（Rule/RuleSet）。历史 247 条重分类：变更 115 条，作业 51 → 0，最终分布 notice 178 / task 33 / lecture 13 / exchange 9 / exam 7 / competition 4 / research 3。**注意**：`items` 表在 `.gitignore` 的 `data/` 下，数据库修正不随 git 提交；规则改动重启后台生效。

## ADR-033 控制台全量配置（env 表单 + YAML 结构化 + 高级原文编辑）

- **背景**：用户要求“所有可配置项都放到控制台里”。此前配置页只覆盖分发/提醒/模型/源开关等子集，目录、OneBot、OCR、视觉/大/小模型、讲座与劳动教育会话、公众号账号、教务处栏目、劳动过滤、群画像/学院清单/分类树等仍需手工改文件。
- **决定**：
  1. **`.env` 全量 schema**（`settings_schema.ENV_SCHEMA`）：40 个键按 10 个分组渲染；控件类型 multi/radio/text/password/number/slider/offsets；密钥只回“是否已配置”，留空保持原值；`.env` 中额外存在的键自动进入「其他」分组。
  2. **YAML 结构化**：`web-sources.yml` 源开关/间隔；`wechat-mp.yml` 账号增删/提取层/间隔；`jwc.yml` Base URL/栏目增删；`lecture-site.yml` 频道/栏目；`labor.yml` 白名单/黑名单；`seu-lectures.yml` 关键词。写回保留文件头部注释。
  3. **高级 YAML**：`groups.yml` / `colleges.yml` / `tree.yml` / `classification.yml` 提供原文编辑器，保存前 `yaml.safe_load` 校验，失败不落盘。
  4. **统一保存语义**：先全量校验（含 URL 协议、数字范围、多选非空、未知源拒绝、YAML 可解析），再按文件原子写；四键「重置默认 / 取消 / 保存 / 确定」；保存后提示重启生效。
- **理由**：配置的唯一入口应是控制台，减少手工编辑 YAML 的格式事故；结构化字段给常用项以控件，复杂树结构保留原文编辑以覆盖“所有项”；校验前置保证不会写半套配置。
- **被否方案**：全部用原文 textarea（不满足“传统配置页控件”要求）；全部结构化（groups/colleges/tree/classification 结构过深，短期无法可靠建模）；只读展示（用户明确要求可改）。
- **后果**：新增 `settings_schema.py`、`tests/test_settings_schema.py`（3 项）；`settings_io` 增加 `write_text`；配置页重写为 10 个 env 分组 + 6 个 YAML 分区 + 4 个高级编辑器；测试 182 → **185 项全绿**。**注意**：结构化 YAML 写回会丢文件内部注释（仅保留头部注释块）；复杂文件请用高级编辑器。

## ADR-034 复杂 YAML 全部改为可视化编辑器（替代原文编辑）

- **背景**：ADR-033 给 `groups.yml` / `colleges.yml` / `tree.yml` / `classification.yml` 留了原文 textarea，用户指出“结构复杂”并要求完成可视化配置页面。原文编辑仍要求使用者懂 YAML 结构，不满足控制台自服务目标。
- **决定**：四个文件全部改为结构化表单，不再暴露 YAML 原文：
  1. **群画像**：每个群一张可折叠卡片（群号/群名/类型/绑定课程/范围/预筛词/默认类别/角色表/发送者过滤模式/白名单/黑名单/角色白黑名单/dry-run/日志开关），支持增删群与角色；另有角色先验表（角色 → 类别多选）。
  2. **学院采集**：33 行表格化编辑（key / 学院名 / 列表页 URL / 预筛词），支持增删。
  3. **JEV 分类树**：类别定义（label + criteria）、两个阈值、cat2 策略、根调用问题与丢弃类别、分支表（触发类别/问题/course_noul_when）、9 类提取字段、触发条件与回落文案。
  4. **规则分类树**：规则表（类别/优先级/urg/动作/关键词/排除词）、来源白名单表、频道白名单表、公示与新闻标题覆盖词、栏目前缀映射表、默认类别。
- **理由**：这四份文件是运营最常调整的对象，卡片/表格/多选比 YAML 缩进更安全；后端仍做完整校验（类别枚举、URL、阈值、必填、唯一 key），前端只负责编辑体验。
- **被否方案**：保留原文并加语法高亮（仍要求懂结构）；只做只读预览（不满足“可配置”）；把复杂文件拆成多个小文件（迁移成本大、破坏 schema 权威）。
- **后果**：`settings_schema` 增加 `_build_groups/_build_colleges/_build_tree/_build_classification` 与四个 normalize 读函数；配置页新增四个分区（40 个群卡片、33 个学院行、9 类/7 分支/9 提取字段、8 条规则/3+3 白名单/7 前缀）；高级 textarea 移除；测试仍为 **185 项全绿**（全量保存测试已覆盖四个文件）。**注意**：YAML 写回保留头部注释、内部注释会被规范化；群画像/学院/分类改动需重启后台生效。

## ADR-035 AI 语义审核引擎：统一追踪 + JEV 分类树落地 + 热配置口径与实时审核台

- **背景**：用户要求参考 `ZiChuanLan/freebie-radar`（MIT）的 AI 语义审核引擎，适配到本项目的 JEV / 大模型 / 小模型三条审核工作流，并提供与该项目「AI 引擎」页相似的视觉与实时显示，供后台管理员查看审核进度、状态、结果，实时调控、纠偏，修改审核提示词与审核偏向。调研现状（2026-11-24）：
  1. **JEV 没有客户端**：`config/tree.yml`、`docs/classification.md` 与可视化编辑器齐全，但运行期无实现，`CLASSIFIER=tree` 在 `build_runtime` 被直接拒绝，主管线只跑规则分类器。
  2. **模型调用不可观测**：大/小/视觉模型都走 `ChatClient.complete()`，但无重试、无限流、无追踪；`model_calls` 表自 P0 建好后从未被写入，`ChatResult` 的耗时与 token 直接丢弃（`docs/acceptance.md` 的"模型调用数与 token 用量落库"一直是缺口）。
  3. **提示词硬编码**：整理口径（`extract_stack`）与公众号代读口径（`wechat_mp`）是模块常量，没有任何可调的审核偏向。
  4. **后台无实时通道**：页面只有 15 秒全量轮询，没有审核事件、进度或模型层状态。
- **决定**：
  1. **统一审核追踪**（`pipeline/telemetry.py`）：所有模型调用经同一入口记录「层 / 阶段 / 模型 / 耗时 / token / 成败 / traceId / 关联事件 / 判定摘要」。进程内环形缓冲（最近调用、活动任务、执行流水、各层聚合）供实时面板读取；同时经 Runtime 连接落 `model_calls` 表（该表补 `layer/stage/ref/verdict_json` 列）。每层配**并发闸、熔断、暂停**：连续失败达阈值自动熔断一段冷却期，期间直接走降级链而不是持续打挂掉的端点。
  2. **JEV 分类树落地**（`pipeline/jev.py`、`pipeline/tree.py`）：按 System One 协议实现 `/v1/decision` 客户端（有界并发、429/5xx 指数退避、state 自行截断防 422、响应强校验、traceId 留档），`TreeClassifier` 执行 L2 根调用 6 题 → 阈值丢弃 → L3 按 cat 分支 → L4 小模型按需提取。`CLASSIFIER=tree` 自此真正可用；默认仍为 `stub`，**不改既有线上行为**。
  3. **分类器可异步、可丢弃**：`Runner` 接受返回 awaitable 的分类器；分类器可返回「丢弃」判定（JEV `is_info` 低于阈值或 `cat=chat`），记入 `filtered_log(stage=jev_drop)`。被模型丢弃的事件**仍写 `events` 表**：便于"复核误杀"拿到原文，且重启后同内容拷贝按去重直接丢弃、不重复花钱。
  4. **大模型 / 小模型做「语义复核」而非主分类**（`pipeline/review.py`）：沿用 ADR-003/004 分工——封闭集判断仍由 JEV 主判。LLM 只在四种情况介入：JEV 低置信时**升级复核**、JEV 调用失败时**兜底**、影子抽样（只记录不生效，用于对照规则树与模型分歧）、后台发起的**历史重审**。复核采用 freebie-radar 的严格契约：批量 × 并发、每批重试一次、逐字段校验（拒绝 `"false"` 字符串、非法类别、重复/越界/漏判索引），无效即保持原判定并标低置信，**绝不把无效输出当成通过**。
  5. **提示词分层 + 热配置**（`config/ai-review.yml`）：口径 = 内置默认 + 类别清单（取自 `tree.yml`，单一权威）+ 审核偏向 + 补充审核规则 + 纠偏样本；每层可整体覆盖主提示词（留空回默认）。文件按 mtime 热重载，**后台保存即生效、无需重启**；JEV 阈值仍以 `tree.yml` 为权威，审核页改阈值即写回该文件。
  6. **审核偏向**可调：判定倾向（宁漏勿误 / 均衡 / 宁误勿漏，默认宁漏勿误，呼应不变量 4）、JEV 丢弃阈值与低置信差值、低置信升级到哪一层、失败兜底到哪一层、JEV 与 LLM 冲突时以谁为准、LLM 置信度下限、是否学习纠偏样本、送审来源范围。
  7. **人工纠偏优先**：管理员在审核页对单条判定「判对 / 纠偏」，写入 `labels(source=review)`，并给 `items` 加 `review_lock`（已确认或已改写的条目重审默认不覆盖）。纠偏样本作为 few-shot 注入 LLM 复核口径（对应 freebie-radar 的收藏/关闭偏好学习）。
  8. **实时审核台**（后台新视图「AI 语义审核」，页面片段独立在 `admin_review.py`）：自适应轮询轻量接口 `/api/review/live`——有活动任务 800ms、空闲 4s、页面不可见时暂停；展示活动任务进度、刚完成的调用流、执行流水、判定分布、三模型层状态；可试算（含自定义文本）、历史重审（可取消）、暂停/恢复/复位熔断、改口径与偏向、单条纠偏。
  9. **出站端点安全校验**（`pipeline/netguard.py`）：新增与改造的模型请求在发出前校验端点——仅允许 http/https，拒绝 localhost、环回、私有与保留地址（防后台被利用把 Bearer 密钥发往内网或任意主机）。确需本地或局域网模型时，管理员显式设置 `ALLOW_PRIVATE_MODEL_ENDPOINTS=1`，默认关闭。
- **理由**：freebie-radar 引擎的价值不在它的业务口径，而在四件工程机制——不信任模型输出的强校验、提示词分层与偏向可调、内存环形遥测、人工纠偏不被自动流程覆盖；这四件正好补上本项目"模型接入已有设计、缺运行期闭环"的缺口。让 LLM 做复核而不是主分类，既贴合用户"适配到小模型、大模型及 JEV 审核工作流"的要求，又不推翻 ADR-003 的成本与可靠性结论。审核设置用 YAML 而非 SQLite，是为了守住"配置在 `config/*.yml`、`docs/config.md` 为唯一权威"的项目约定，便携版用户可直接备份与手改。
- **被否方案**：
  - 用 SSE / WebSocket 推送实时事件：后台跑在 Flask 开发服务器上，长连接会占住线程且经反代易被缓冲；参考实现本身也是自适应轮询，简单可靠，先用它。
  - 让大模型接管主分类（照搬 freebie-radar 的 keep/category 定级）：违背 ADR-003/004，成本与可靠性都更差；本项目已有便宜且结构化的 JEV。
  - 审核设置存 SQLite（照搬参考实现）：与"配置即 YAML、文档即权威"的约定冲突，且后台与 QQ 通道是两个进程，mtime 热重载的文件两边都能即时吃到。
  - 继续把新页面写进 `admin.py`：该文件已 1700 余行，再堆会把驾驶舱与审核台搅在一起；页面片段拆到独立模块，仍是纯 Python 字符串，保持"无构建、无外部静态文件"的打包约束。
  - JEV 丢弃的事件不落 `events` 表：会导致"复核误杀"拿不到原文，且重启后同内容的拷贝再次付费判定。
- **后果**：新增 `pipeline/{telemetry,jev,tree,review,netguard,extract}.py`、`admin_review.py`、`config/ai-review.yml`；`llm.py`（追踪 + 退避重试）、`extract_stack.py`（口径走热配置）、`runner.py`（异步分类器 + 丢弃）、`store`（`model_calls` 扩列、`items.review_lock`、新查询）、`config.py`（`TreeConfig` 读 thresholds）、`main.py`（装配审核引擎）随之调整；后台导航由六视图变七视图。`CLASSIFIER=stub` 时线上判定路径不变，审核页靠试算、影子抽样与历史重审驱动三条模型工作流。**注意**：真实 JEV / 大小模型端点的连通与准确率本轮未实测（实现按官方协议与项目文档、以 MockTransport 覆盖），首次启用 `CLASSIFIER=tree` 前应先在审核页试算并跑一轮历史重审；后台新增写接口沿用现有"仅本机访问、无登录"的边界，并加同源校验，对外开放前仍需先补鉴权（见 open-questions）。

## ADR-036 配置页群类型补 web + 课程群必须绑课程

- **背景**：ADR-035 的浏览器实测中意外触发一次「配置概览」保存，直接把真实 `config/groups.yml` 写坏：所有网站频道（`web-jwc` 等）的 `kind: web` 被改成 `course`，随后因「kind=course 但未绑定 course」导致下一次启动被 `load_groups` 拒绝。根因是配置页的群类型下拉 `KINDS` 与后端 `settings_schema.KINDS` 都只有 `course/grade/cadre/class/program/club/other`——**缺 `web`**：`<select>` 找不到匹配项时浏览器回落到第一个选项（course），保存即静默降级。`docs/config.md` 的 kind 取值列表同样漏了 `web`。
- **决定**：
  1. 前端 `KINDS` / `KIND_L` 与后端 `settings_schema.KINDS` 都补上 `web`（显示为「网站频道」），与 `config.py` 的 `GROUP_KINDS` 对齐——这是三处枚举唯一权威不一致的修复。
  2. `_build_groups` 增加**保存期校验**：`kind=course` 却缺少课程名时直接报错「群 X 是课程群（kind=course），必须绑定课程名」，而不是写出一份下次启动才炸的文件。
  3. `docs/config.md` 的 kind 取值补 `web`。
  4. **无改动不写盘**：配置页的「保存 / 确定」在 `settingsDirty=false` 时直接提示"没有需要保存的修改"，不再整份重写 YAML——整份重写会规范化格式并丢掉文件内部注释（ADR-033 已知），误触一次代价过高。「确定」在没有改动时仍会回到仪表盘。
  5. 还原被写坏的 8 个配置文件（`git checkout -- config/`，保留原始注释与排版），并核对 `.env` 关键非密钥值未变、三把密钥仍在。
- **理由**：枚举三处各写一份，漏一处就是"保存成功、启动失败"的静默数据损坏；把约束放在写盘前的校验里，错误当场可见且不落盘。无改动不保存则把"误触一次重写全部配置"的风险降到零。这也解释了为什么「保存后重启生效」的文案下仍会出现启动失败——校验没覆盖到跨字段约束。
- **被否方案**：只在配置页加 `web`（后端仍会拒绝）；只在前端禁用保存（后端 API 仍可被直接调用）；允许 `kind=course` 不绑课程并在 `load_groups` 里降级为 `other`（会静默改变画像语义，违背"不带病启动"）。
- **后果**：`settings_schema` 两处枚举 + 一条校验；配置页下拉多一项；新增 2 个回归测试（`web` 往返不丢、课程群缺课程报错），全量 262 项通过。**注意**：配置页保存仍是"整份 YAML 重写"，会丢文件内部注释（ADR-033 已知）；运营改复杂文件仍建议在「AI 语义审核」页等结构化入口操作。

## ADR-037 配置保存后自动热重启（不再要求手动重启进程）

- **背景**：用户改完配置点保存后，界面只提示「已保存，重启后台进程后生效」，需要自己关掉再开——对常驻的便携版/服务器版尤其别扭，也容易被忘成"改了没生效"。用户明确要求：保存之后应当自动重启后端。
- **决定**：
  1. **保存即热重启**（`POST /api/settings` 写盘成功后自动执行）：按新配置重建运行时——重新加载 `.env` 与全部 YAML、重建数据库连接、重建采集轮询、分发出口、提醒调度与审核引擎，然后收掉旧运行时。返回 `restarted: true` 与生效摘要（分类器 / 分发方式 / 启用源），界面提示「已保存并重启后台，新配置已生效」。
  2. **手动重启入口**：顶栏新增「♻ 重启后端」，随时按当前配置文件重建，不必退出进程。
  3. **先验证再切换**：`validate_bootstrap` 先只读校验新配置（群画像、订阅、采集源、tree.yml、分发模式），不过关就直接报错、旧运行时继续服务；新运行时构建失败也不切换。
  4. **不空窗**：先把新运行时建好并启动，再停旧的；旧连接、旧轮询任务、旧模型客户端统一 `shutdown_runtime` 收尾（任务句柄记在 `Runtime.tasks`）。
  5. **`.env` 覆盖加载**：`Settings.from_env(override=True)`。python-dotenv 默认不覆盖已存在的环境变量，第一次加载后进程里是旧值——不 override 会出现"重启了但配置没变"的假重启。
  6. **审核流水不丢**：重建时把旧 `Telemetry` 实例交给新运行时复用，审核页的活动任务、执行流水与分层统计延续；调用记录改落新连接。
  7. **重启串行化**：`_restart_lock` 保证同一时间只有一次重启；并发请求返回「正在重启后台，请稍候」。
- **理由**：配置写的是一份文件，读它的是运行时；让"写"和"读"在同一次操作里闭环，才不会出现"保存成功但没生效"。先验证后切换 + 先建新再停旧，把重启从"可能的停机事故"降成"一次原子替换"。
- **被否方案**：整进程重启（`os.execv` / 退出让 systemd 拉起）：Windows 便携版没有守护进程，退出就真退出了；进程内热更新单个模块（配置分散在 .env 与 8 个 YAML，且 Settings 是 frozen dataclass，热补丁比重建更易错）；要求用户手动重启（本次要解决的问题本身）。
- **后果**：`main.py` 新增 `start_background` / `shutdown_runtime` / `validate_bootstrap`，`spawn_web_pollers` 登记任务句柄，`build_runtime` 可复用 Telemetry；`config.load_env` / `Settings.from_env` 增加 `override`；`admin.py` 新增 `AdminContext.restart` / `_restart_async`、`POST /api/restart` 与顶栏按钮。测试新增 11 项（隔离真实仓库后覆盖：覆盖加载 .env、坏配置拒绝、任务取消与连接关闭、成功重启换运行时、失败保留旧运行时、保存返回 restarted / restart_error、重启接口与跨站拒绝），全量 **274 项通过**；真实服务实测：手动重启 uptime 归零、8 个源重新注册，保存 `DELIVER_MODE/CLASSIFIER` 后 `.env` 行数与行尾注释不变、自动重启成功。**注意**：后台重启只覆盖**后台侧**运行时；若同时在跑 `python -m seu_alert.main`（QQ 通道），那个进程仍需自行重启（见 docs/runbook.md）。

## ADR-038 视图独立地址（hash 路由）+ JEV 模型 ID 可配

- **背景**：① 后台七个视图共用同一个 URL，刷新或从收藏夹进入都会跳回仪表盘，管理审核页时刷新一次就要重新点一遍；也无法用浏览器前进/后退在视图间切换。② 用户要求给 JEV 加一个「模型 ID」输入框——此前 `jev.model` 只能改 `config/ai-review.yml`，而该文件在审核页保存时会被可视化编辑器整份重写，手改的值容易被覆盖。
- **决定**：
  1. **hash 路由**：每个视图一个地址 `#dashboard` / `#reminders` / `#stream` / `#sources` / `#subscriptions` / `#review` / `#config`。侧栏点击写 `location.hash`，`hashchange` 统一渲染（浏览器前进/后退一致）；启动时按 hash 恢复视图；未知或空 hash 用 `history.replaceState` 归一为 `#dashboard`（不新增历史记录）。
  2. **JEV 模型 ID 输入框**：审核页「审核口径 → JEV」新增 `模型 ID`（`#rv-jev-model`，等宽字体，占位提示默认值），保存走既有 `PATCH /api/review/settings`，热生效并即时反映到三模型层卡片的模型芯片；留空不覆盖配置文件里的默认模型。
  3. **顺带补齐 JEV 的两档口径字段**：`jev.system_prompt`（整体覆盖内置判定倾向）与 `jev.extra_prompt`（补充规则）纳入 schema，并与 `jev.preamble` 一起拼成注入 `state` 开头的口径段（上限 1500 字）。此前审核页有这两个输入框但后端不认，保存会报「未知配置项」。
- **理由**：地址是浏览器最基本的可分享/可刷新语义，hash 路由零依赖、零后端改动，也不会在后端产生路由冲突；模型 ID 属于"审核怎么调"的一部分，和口径、并发一样应当能在审核页改并热生效，而不是让运营去编辑一份会被重写的 YAML。
- **被否方案**：用 History API 做 `/review` 之类真实路径——需要后端为每个视图加路由或 fallback，且与 Flask 现有 `/api/*` 混在一起收益不大；把模型 ID 只做成只读展示——用户明确要"填入框"；让 `jev.extra_prompt` 静默忽略——会让界面控件说谎，不如真正接上。
- **后果**：`admin.py` 的视图切换重写为 `resolveView/activateView/goView`（订阅保存后的"确定"也走 `goView`）；`review_page.py` 增加模型 ID 输入与两处 collect/fill；`review.py` 的 `jev_preamble` 改为「preamble → system_prompt → 内置（随偏向）→ 追加 extra」并限长，`_SPEC.jev` 增两字段。测试新增 2 项（口径覆盖顺序与限长、三字段可通过校验），全量 **276 项通过**；浏览器实测：七个视图地址各自正确、刷新与后退均停在原视图、未知 hash 归一到 `#dashboard`、模型 ID 改 `NeoHorse-Jev-4B-verify` 保存后接口立即返回新值并已还原。

## ADR-039 JEV 模型 ID 归入模型连接配置（.env 的 JEV_MODEL）

- **背景**：ADR-038 把 JEV「模型 ID」放在审核页。实际使用时用户指出它属于**模型连接**（和 `JEV_BASE_URL`、`JEV_API_KEY` 同一类信息），应该在「配置概览」页和端点、密钥一起改；放在审核页既找不到，又会与".env 是连接配置、ai-review.yml 是审核口径"的既有分工打架——本轮实测中审核页写入的 `group/decision` 就只落在 `ai-review.yml`，而请求体模型名与连接配置分居两处。
- **决定**：
  1. **单一来源**：新增 `.env` 的 `JEV_MODEL`（默认 `NeoHorse-Jev-4B`），`Settings.jev_model` 读取，`build_runtime` 用它构造 `JevClient`。
  2. **配置页可改**：`ENV_SCHEMA` 的「模型」分组新增「JEV 模型 ID」文本框（与 JEV Base URL / API Key 相邻），保存后走 ADR-037 的自动热重启生效。
  3. **从审核侧移除**：`ai-review.yml` 不再有 `jev.model`（`_SPEC` 删除该键，审核页撤掉输入框）；审核页只展示层卡片的模型名（来自客户端实际使用的模型），不再拥有修改权。
  4. **值迁移**：把审核页已写入的 `group/decision` 通过 `settings_io.update_env` 迁到 `.env` 的 `JEV_MODEL`，再删掉 YAML 里的键，用户不用重填。
- **理由**：模型 ID 决定"发往哪个模型"，和端点、密钥同生共死；审核口径（提示词、偏向、阈值）决定"怎么判"。把前者放在 `.env`、「配置概览」页，后者放在 `ai-review.yml`、「AI 语义审核」页，两个页面的语义都变干净，也不会出现"改了审核页、请求却仍打到旧模型"的错位。
- **被否方案**：两处都保留、YAML 优先（出现两个真相，排障时先怀疑配置）；只放 `.env` 但不在配置页暴露（用户明确要在 `#config` 页填）；把 `jev.model` 留在审核页但在审核页同时显示 `.env` 来源（界面继续误导）。
- **后果**：`config.py`（`Settings.jev_model` + `JEV_MODEL`）、`settings_schema.py`（ENV_SCHEMA 一项）、`main.py`（传入客户端）、`pipeline/review.py`（`_SPEC/DEFAULT_SETTINGS` 去掉 model，`_models` 与层状态改用客户端模型）、`review_page.py`（撤输入框）、`config/ai-review.yml`（去键）随之调整；`.env` 已迁移 `JEV_MODEL=group/decision`。测试：原"模型字段可通过校验"改为"模型字段已迁走、prompt 字段可通过"，并新增 `.env` 读取与 ENV_SCHEMA 覆盖两项，全量 **278 项通过**。**注意**：`.env` 里 `JEV_MODEL` 为空时回退默认 `NeoHorse-Jev-4B`；改模型 ID 后需要重启（配置页保存会自动重启，手改文件请点顶栏「重启后端」）。

## ADR-040 模型接口地址改为「完整地址」+ JEV 端点修正 + 配置类错误不熔断

- **背景**：审核页显示「AI 语义审核引擎存在异常」。查证过程与结论：
  1. `model_calls` 里 JEV 连续 12 次失败、全部 `HTTP 404`；`JEV_BASE_URL` 当时是 `http://192.168.3.50:3425`（本机网关），而客户端还会拼 `/v1/decision`。更进一步，用户曾把 base 写成 `…:3425/v1`，于是实际请求变成 `/v1/v1/…`——**路径拼接是这类故障的固定来源**。
  2. 该网关的 404 响应明确列出了它提供的路径：`/v1/systemone`、`/v1/decisions` 等，**没有** `/v1/decision`（单数）。文档里写的 `/v1/decision` 与实际部署不一致；而 `/v1/decisions`（复数）是网关自有接口，题型是 predicate/choice/score，与本项目使用的 noul/choice/score（System One）不兼容，不能替代。
  3. 即使路径正确，该网关 Key（"筛选"）**没有被授予任何决策模型**：`tokenrhythm/NeoHorse-Jev-4B` 返回 403「may not use …」，可用的只有聊天模型（`group/tr-free-2`、`tokenrhythm/egg-alpha-003`、`tokenrhythm/neohorse-1-9b`）。这是配置侧限制，不是代码能绕过的。
  4. 排障困难的原因：错误文案被统一映射成「接口不存在（站点地址可能已变更）」，把服务端原话（哪条路径可用、哪个模型没权限）丢掉了；且 4xx 配置错误被计入连续失败，3 次就熔断并把总体状态显示成「存在异常」，掩盖了"这是配置问题"。
- **决定**：
  1. **完整地址原则**：`JEV_BASE_URL` / `CHAT_BASE_URL` / `VISION_/BIG_/SMALL_BASE_URL` 都填**完整接口地址**（如 `http://host:3425/v1/systemone`、`…/v1/chat/completions`），`ChatClient` / `JevClient` **不再自动拼接任何路径**，原样请求；404 文案直接提示"请确认是完整地址，客户端不会自动补路径"。
  2. **端点修正**：JEV 默认地址改为 `https://tokenrhythm.studio/v1/systemone`（System One 标准端点）；代码中不再引用 `/v1/decision`，也不使用 `/v1/decisions`（题型不兼容）。
  3. **配置类错误不熔断**：`401/403/404/405/413/415/422` 归为配置/权限错误——照常记录失败与服务端原话，但**不计入连续失败、不触发熔断**；层的快照多一个 `config_error`，审核页总体状态显示「配置待修正」（悬停看原因）而不是笼统的「存在异常」，并在层卡片给出"改好端点/模型/权限后点「重启后端」"的提示。瞬时故障（429/5xx/超时/网络）仍按原规则退避与熔断。
  4. **错误文案带服务端原话**：`telemetry._err_text` 在中文可读说明后追加「（服务端：…）」，把网关的模型权限提示、可用路径等直接呈现到审核页与 `model_calls`。
  5. **配置迁移**：`.env` 的五个模型地址一次性补成完整路径（JEV→`/v1/systemone`，其余→`/v1/chat/completions`），`ENV_SCHEMA` 的标签改为「…接口地址（完整）」并附示例；`docs/config.md` 同步。
- **理由**：拼接逻辑假设了"所有网关都在 `/v1` 下、路径叫 `/v1/decision`"，而真实部署（本机 magpie 网关、TypeSafe 官方）各不相同——把地址交给配置，代码只负责发请求，最不容易出错。配置/权限错误与运行故障的处置完全不同：前者要人改配置，熔断只会把有用的报错藏起来。
- **被否方案**：继续在客户端里猜路径并逐个回退（会掩盖配置错误、每次调用多打无效请求）；兼容网关的 `/v1/decisions`（题型不同，等于为一家网关写第二套协议）；把 4xx 也计入熔断（本次故障的显示误导就来自这里）；只在文档里要求"别写成 /v1"（同一类错误还会再犯）。
- **后果**：`pipeline/_retry.py`（`CONFIG_STATUS` / `is_config_error` / `server_hint`，删除写死的拼接辅助）、`llm.py`、`jev.py`（原样使用配置地址、404 提示完整地址）、`telemetry.py`（`config_error` 字段与判定、错误文案带服务端原话）、`review_page.py`（「配置待修正」胶囊与层卡片提示）、`config.py`（默认完整地址）、`settings_schema.py`（标签/帮助）、`.env`（五处地址迁移）。测试新增 4 项（客户端原样使用地址、不拼路径、配置错误不熔断且保留原话），全量 **282 项通过**。**实测结果**：Chat 端点 `…/v1/chat/completions` 返回 200（`pong`）；网关侧放行决策模型后，JEV 试算真实跑通——`model_calls` 记录 root 273ms / branch 255ms、`group/decision` 返回 `lecture`、`competition`、`chat` 等判定，L3 分支也正确问出 `channel=chaoxing`。**排障提示**：若再次出现 JEV 失败，先看层卡片（「配置待修正」会附服务端原话）——402/403 类多为 Key 未放行模型，404 多为地址不完整。

## ADR-041 语义校验纳入调用成败 + 复核动作归一 + 执行流水如实显示

- **背景**：用户发现大/小模型重审时，任务显示「38 条 / 失败 38」，但「刚完成的调用」与「执行流水」全是打勾。取证确认：
  1. `ChatClient.complete()` 在 HTTP 200 后就让追踪上下文成功收尾，**业务契约校验发生在其后**（`ReviewEngine.llm_review` 里才调 `parse_review`）；于是 `model_calls.ok=1`、调用流显示 ✅，但任务把该批结果记为失败。
  2. 模型常返回契约外的同义动作：`none/read/view`（仅需知晓）、`apply/fill_form`（提交申请/填表）、`submit_materials`（提交材料）。原校验只认 `submit/signup/attend/know`，整批 6 条因一条动作不合法而全部丢弃。
  3. 少量响应把 `cat2` 写成空串（语义是"无次要类别"），也被当成非法类别。
  4. 执行流水没有成败图标，只有 `done 条（passed/changed）`，且 `duration_ms` 用 Unix 时间戳传 `time.monotonic`，算出 0；批次失败没有写入任务 `error`，进一步造成"看起来成功"。
- **决定**：
  1. **校验前移到追踪上下文内**：`ChatClient.complete(validate=...)` 在 HTTP 成功后、track 以成功退出前执行业务校验；失败抛 `ChatValidationError`，该次调用记为 `ok=false`，错误与 token/原始响应全部落 `model_calls`。校验通过才返回 `ChatResult`、调用流才打勾。
  2. **契约失败重试一次**：批次校验器生成 `ChatValidationError`，`llm_review` 捕获后重发一次；仍失败才把该批条目记失败。**契约错误计失败但不触发服务熔断**（`validation_error`），429/5xx/网络故障仍按原规则熔断。
  3. **动作归一**：`none/read/view/acknowledge/no_action → know`；`apply/fill_form/fill_in/complete_form/submit_materials/submit_documents/submit_material → submit`；`register → signup`；`participate/join → attend`。仅接受语义明确的同义词，`dance` 等未知动作仍拒绝。
  4. **空次类别归一**：`cat2=""` 视为"无次要类别"，落为 `cat2=cat`；其它非法值仍拒绝。
  5. **错误定位到字段**：`review_error_detail` 给出"第 N 条动作非法：'apply'"/"应为 6 条，实际 5 条"等可行动原因，直接显示在调用流与流水中。
  6. **执行流水分状态**：新增 `succeeded` 与 `status`（success / partial / failed / cancelled / empty）；全部成功才显示绿色 ✓，部分失败显示琥珀警告，全部失败显示红 ✕，0 条显示"无待审条目"。计数改为「成功 N / 失败 N / 改判 N」，比例条按成功率计算。
  7. **耗时修正**：`Job` 分别保存 `started_at`（Unix 秒，给界面）与 `started_ms`（monotonic，算耗时），不再跨时钟域相减。
- **理由**：HTTP 成功只说明"请求被接收"，不代表"审核结果可用"。追踪的 `ok` 必须与下游是否真正拿到有效判定一致，否则管理员看到的勾选是假的安全感。动作归一则避免为无关紧要的同义词整批判废，同时保留严格校验对真实错误的拦截。
- **被否方案**：只在页面上把失败画成红叉（底层记录仍是假成功，统计与排障仍错）；把所有未知动作一律当 `know`（会掩盖需要提交/报名的信息）；放宽 JSON 数组长度与索引校验（会串批、把漏判当成功）；契约错误也熔断（输出质量问题重试即可，熔断会阻断后续批次）。
- **后果**：`llm.py`（`validate` 参数 + `ChatValidationError`）、`review.py`（校验前移、动作/次类别归一、错误详情）、`telemetry.py`（`validation_error` 不熔断、`Job.started_ms`、流水 `status/succeeded`）、`review_page.py`（流水状态图标与计数）。新增 `tests/test_adr041.py`，全量 **316 项通过**。真实重审实测：修复前小模型 38 条全失败但全部打勾；修复中 36 条为 30 成功/6 失败（暴露 `apply` 与 `submit_materials`），继续修正后最新一轮 **9/9 成功、0 失败、流水 `success`**；历史 5 条失败响应用新校验器复检全部可通过。

## ADR-042 两层类别目录：主类别 → 次类别，JEV/LLM 两阶段分类

- **背景**：现有主类别与次类别共用同一套 9 类（`cat2=cat` 表示无次类），无法表达“作业下的习题/实验/课程论文”等真实层级；管理员改类别时，审核提示词、JEV 题干、学院采集与角色先验各自维护一套，容易漂移。用户要求：主/次类别随时同步到 JEV/大/小模型及相关配置，不同主类别的次类别不得完全相同，后台可编辑，且兼容 JEV 每次最多 16 个选项的限制。
- **决定**：
  1. **单一类别目录**：`config/tree.yml` 的 `categories`（主类别）与新增 `secondary_categories`（主类别 → 次类别列表）为唯一权威，由 `pipeline/taxonomy.py` 统一加载、校验与生成提示词。主类别 ID 保持原 9 类以兼容历史数据与订阅；每个主类别挂 1–16 个次类别，次类别 ID 在父类内唯一，**不同主类别的次类别 ID 集合不得完全相同**（顺序无关）。
  2. **两层分类**：JEV 根调用只问 `is_info/urg/has_ddl/action` + 主类别 `cat`；通过后新增第二次 JEV 调用 `stage=secondary`，题干选项严格限定为已选主类别下的次类别（≤16），选出 `cat2`。LLM 复核同样两阶段：第一批只选主类别，第二批仅用该批主类别下的次类集合选次类别，并校验每条归属。
  3. **每层最多 16 选项**：加载与后台保存都强制校验；主类别超 16、任一类次类别超 16 直接拒绝，不给模型发无效请求。JEV 的 `choice` 仍遵守 `1–16` 限制。
  4. **旧数据兼容**：历史 `cat2=主类别` 或空值自动映射为该主类别的第一个默认次类别；旧 `tree.yml` 未配置 `secondary_categories` 时使用内置默认次类目录（每类集合不同），不破坏现有 `items`、订阅与规则分类。
  5. **相关配置同步**：模型提示词自动追加完整层级目录；`classification.yml` 的规则继续按主类别工作，落地时补默认次类；`groups.yml` 的 `default_cats` 支持 `主类:次类` 并生成该群 `secondary_categories` 白名单，`role_prior` 支持同样的层级值；`colleges.yml` 新增可选 `categories` / `secondary_categories`，未填时继承来源白名单与默认次类。
  6. **后台可视化编辑**：配置页「JEV 分类树」新增主类别/次类别编辑器，次类别按主类别分组、可增删改 label/criteria；同父重复 ID、父类间集合完全相同、超过 16 项均在保存前拒绝并给出中文提示。群画像与角色先验的类别多选升级为“主类别 → 从属次类别”，学院行增加类别范围编辑。
  7. **历史与订阅**：`items.cat2` 可能是旧主类别 ID，读取展示时归一为默认次类；匹配仍以主类别 `cat` 为主（保持既有订阅行为），次类别用于审核与细分展示，不改变既有分发覆盖面。
- **理由**：两层目录让模型每次只做一个小决策（先定主类，再定细类），既降低选项歧义，又符合 JEV 的 16 题/选项限制；单一权威 + 自动生成提示词可消除多处类别配置漂移。保留主类别 ID 与主类别匹配语义，使这次升级不需要迁移用户订阅或重写历史数据。
- **被否方案**：让 `cat2` 继续复用 9 类（不满足细分）；把全部主+次类别放一次 choice（会超过 16 且父子混淆）；每次按主类别临时生成题库但不落配置（管理员无法维护）；修改主类别 ID（会导致历史数据、规则、订阅大面积失效）。
- **后果**：新增 `pipeline/taxonomy.py` 与 `tests/test_adr042.py`；`TreeConfig` 增加次类别目录，`review.py`/`jev.py` 改为两次分类，`classifier_stub.py` 与 `contracts` 读取时做兼容归一；`settings_schema.py` 与 `admin.py` 增加层级编辑器，`groups.yml`/`colleges.yml` 扩展可选层级字段；文档同步。**验证结果**：全量 **335 项通过**；真实 JEV 调用记录依次出现 `root → secondary → branch`，正确返回 `homework/problem_set`、`lecture/academic_lecture`、`competition/registration`；小模型真实调用产生 `review → secondary` 两阶段并返回 `homework/problem_set`；配置页实测 9 个主类、33 个次类、46 个层级选择器与 33 个学院行正常渲染，次类名称保存后自动重启并同步到接口（验证值已还原）；审核页纠偏主类切换后次类选项正确收窄。**兼容边界**：旧 `cat2=主类` 在展示与重审时归一为默认次类；订阅只按主类，历史跨主类 `cat2` 不再触发误投。

## ADR-043 监控诊断前置、警告解释与样本就地纠偏

- **背景**：执行监控虽已区分成功与失败，但状态不够即时、黄色警告只说「部分失败」，管理员仍需自行猜测原因；部分批次失败没有保留具体错误；点击样本「纠偏」后面板虽在行内，但 `.content` 滚动容器没有跟随，目标行仍在视口外。
- **决定**：
  1. **更快刷新**：活动任务期间每 400ms 拉取实时快照，空闲 4s，轮询失败 2s 重试；页面显示最后更新时间，采集触发、试算与任务启动后保留短暂活动期。
  2. **诊断可见**：健康区集中展示熔断、配置错误、未配置、停用、暂停与最近失败的原因及修复建议，并提供「定位到该层」「打开模型配置」。调用流水与活动任务直接展示错误原因和修复建议。
  3. **黄色警告必须解释**：部分失败说明失败/成功条数与是否预览；无待审条目说明不会调用模型或改写数据；取消说明未完成条目保持原判定。批量任务保留首条具体失败原因，避免统一写成「模型输出未通过契约」。
  4. **就地纠偏**：每个样本行内生成独立面板，主类切换只重建该行次类；提交与取消均在行内作用域完成；打开时显式滚动最近的 `.content` 容器，使目标行进入视口，并阻止控件聚焦造成页面跳动。
- **理由**：监控的首要价值是让管理员知道「发生了什么、为何发生、下一步做什么」，而不是只给一个颜色。把错误原因与修复动作放在同一行，能显著缩短排障路径；就地操作避免在长列表中丢失上下文。
- **被否方案**：仅把轮询间隔从 800ms 改为 400ms（不解决警告含义不清）；继续把错误只放在悬停提示里（触屏和快速浏览不可见）；纠偏面板仍依赖 `scrollIntoView`（本实测中 `.content` 未滚动）。
- **后果**：新增 `tests/test_adr043.py`，覆盖具体失败原因留存、诊断文案、400ms 轮询与行内作用域。监控不新增持久化结构，仅扩展内存任务快照的 `last_error`。

## ADR-044 Windows 便携版自签名与证书信任引导

- **背景**：用户要求给 Windows 包和启动脚本加签名，避免系统拦截，并选择自签名证书。签名需要覆盖 PyInstaller EXE 与随包启动器，同时不能把私钥、密码写入仓库；还要明确自签名与 SmartScreen 信誉之间的边界。
- **决定**：
  1. **证书留在系统存储**：`win/sign_portable.ps1` 在当前用户证书存储创建/查找 RSA 3072、SHA256、有效期 5 年的代码签名证书，不导出私钥，构建脚本支持 `CertificateSubject`、`CertificateThumbprint`、`TimestampUrl`。
  2. **构建后签名再校验**：`build_portable.ps1` 默认签署并校验 EXE、`启动.ps1`、`安装证书.ps1`；验证失败即构建失败。无证书时须显式 `-SkipSigning`，避免静默产出未签名包。CI 未配置证书，因此显式跳过并注明原因。
  3. **启动器使用 PowerShell**：`.bat` 不支持 Authenticode，随包启动器改为 `启动.ps1`；根目录源码启动器 `start.bat` 保持原用途，但不冒充已签名文件。
  4. **信任引导**：包内只包含公开根证书 `.cer` 与已签名的 `安装证书.ps1`，脚本核对证书指纹后写入当前用户受信任根证书；私钥不随包分发。使用说明明确自签名不保证 SmartScreen 放行。
  5. **私钥防泄露**：`.gitignore` 增加 `*.pfx/*.p12/*.pem/*.key` 与签名临时目录规则。
- **理由**：自签名成本低、能显示发布者并验证文件完整性，适合受控分发；但它没有商业证书的信誉，必须由接收者建立信任。把签名嵌入构建流程并用独立脚本校验，比“打完包再手动点签名”更可靠。
- **被否方案**：只签 EXE 不签启动器（启动脚本仍会触发执行策略提示）；尝试给 `.bat` 签名（Windows 不支持）；把 PFX 和密码放进仓库（严重泄露风险）；宣称自签名可彻底避免 SmartScreen（与 Windows 实际机制不符）。
- **后果**：新增 `win/sign_portable.ps1`、`win/portable_start.ps1`，构建流程增加签名阶段与产物说明。独立目录实测构建成功，EXE、启动器、证书安装脚本均为 `Valid`。运行验证受现有便携版占用 8000 端口影响，未替换正在运行的包。

## ADR-045 本机启动器的服务识别与端口回退

- **背景**：8000 端口被占用时，启动器无法区分“已有 SEU_Alert 实例”和“无关服务”，只能报错退出；用户要求已有本项目服务时提供访问与关闭选项，其他服务占用时换端口继续启动。
- **决定**：
  1. **明确身份接口**：后台新增只读 `GET /api/identity`，返回 `service=SEU_Alert`、版本与实际端口；启动器只认可该标识，不根据页面标题或进程名猜测。
  2. **仅本机探测**：`pipeline` 外的 `launcher.py` 使用字面量 `127.0.0.1` 与固定路径 `/api/identity`，禁用代理和重定向，限制响应大小，避免 SSRF。
  3. **已有实例交互**：提示实际端口与访问地址，提供“直接打开 / 关闭后重启 / 退出”；关闭请求必须先通过身份识别，并校验同源 Origin。
  4. **陌生端口自动回退**：首选端口空闲则使用；被非本项目服务占用时依次查找后续端口（`ADMIN_PORT` 可覆盖首选端口），找不到再让系统分配。
  5. **源码与便携版统一**：`start.bat` 与便携 EXE 都调用同一启动器；源码模式同时管理后台和主管道，退出时只清理自己启动的子进程。后台 CLI 增加 `--host/--port`。
- **理由**：端口占用是本地部署的常见状态，不能一律当故障；身份接口比进程名可靠，统一启动器可避免源码版与便携版行为分叉。关闭能力必须限定已确认身份的本机实例，避免误杀无关服务。
- **被否方案**：只按 PID/进程名判断（便携版与源码版名称不同，易误判）；占用时直接换端口（用户无法复用已有实例）；直接向任意占用者发送关闭请求（可能影响无关服务）。
- **后果**：新增 `src/seu_alert/launcher.py`、`tests/test_launcher.py`，后台新增身份与关闭接口，`start.bat` 简化为调用启动器，便携版入口改用便携模式。全量 **350 项通过**；真实 HTTP 夹具验证已有实例直接访问与陌生服务回退端口。

## ADR-046 模板凭据视为未配置并阻止无效模型请求

- **背景**：读取便携版最近的大模型审核记录，三条 `big/review` 均失败，错误为
  `UnicodeEncodeError('ascii', 'Bearer sk_在这里填平台密钥', ...)`。原因是构建时从 `.env.example`
  复制出的中文占位密钥被当成真实凭据构造 HTTP 头，导致整批请求在发出前失败；源码库另有多条
  小模型单对象返回被误判为“未返回 JSON 数组”的历史错误。
- **决定**：
  1. **统一凭据归一**：新增 `credentials.clean_api_key()`，空值、`change-me`、`sk_...` 与中文模板占位符均转为空串；Chat、JEV、HTTP OCR 客户端构造时统一处理。
  2. **格式前置校验**：真实密钥必须为 ASCII 且不含空白；非法值在发请求前给出中文修复指引，不再抛底层编码异常。
  3. **配置保存拦截**：后台保存 API Key 时拒绝占位值和非 ASCII 内容；留空仍表示保持原值。
  4. **状态如实显示**：占位密钥对应层显示“未配置”，非法格式显示“密钥格式无效”，不伪装成已配置。
  5. **错误脱敏**：客户端异常文本中的密钥替换为 `***`，避免写日志或落库时泄露凭据。
- **理由**：模板值不是凭据，把它发出去既浪费调用又产生难以理解的底层异常；在加载、保存、调用三层设卡，既修复当前故障，也防止用户再次保存同类值。错误脱敏避免排障信息成为新的泄露源。
- **被否方案**：把中文占位符改成英文后直接发送（仍会得到 401，且模板错误继续隐蔽）；只捕获 UnicodeEncodeError（无法防止占位值被当成已配置）；在错误中完整保留请求头（会泄露真实密钥）。
- **后果**：新增 `credentials.py`、`tests/test_credentials.py`，修改 Chat/JEV/OCR 客户端、审核模型状态与配置保存校验；全量 **362 项通过**。当前便携版需在后台填写真实 API Key 并保存（自动热重启），旧失败记录保留作为历史证据。

## ADR-047 待复核计数与重审范围统一排除已锁定条目

- **背景**：用户选择“仅低置信条目”复核，界面显示低置信 2 条，执行流水却提示“所选范围内没有待审条目”。查库确认两条均为 `review_lock=1`：`review_stats.low_conf` 统计全部低置信条目，而 `items_for_rerun` 明确排除管理员锁定条目，两个口径不一致。
- **决定**：
  1. `review_stats` 新增 `low_conf_unlocked` 与 `low_conf_locked`，分别表示可重审与已锁定的低置信条目；保留 `low_conf` 作为样本筛选总数。
  2. `pending_review` 与引擎工具条“待复核”改用 `low_conf_unlocked`，确保与重审查询一致。
  3. 判定分布突出可重审数量，并单独说明已锁定数量；低置信筛选按钮显示“共 N 条（可重审 M 条）”。
  4. 空任务提示按模式解释：低置信模式说明多少条因锁定被跳过；丢弃模式说明没有待恢复条目；不再笼统报“没有待审条目”。
- **理由**：锁定表示管理员已确认判定，自动重审不应覆盖；但统计必须让管理员在点击前就知道可重审数量，避免把正常过滤误认为数据丢失。
- **被否方案**：重审时强行包含锁定条目（会覆盖管理员决定）；只改提示文案但保留错误计数（问题依然存在）；解除全部锁定（破坏既有审核决定）。
- **后果**：新增 `tests/test_adr047.py` 并扩展重审测试；全量 **366 项通过**。数据库副本实测：低置信 2、可重审 0、已锁定 2、重审返回 0，与修复后的界面口径一致。运行中的后台需完整重启进程才能加载新模块，热重启不会重新导入 Python 代码。

## ADR-048 配置区块折叠状态持久化与自定义主类别

- **背景**：配置页区块较多，全部展开时难以快速定位；用户要求每块均可折叠、默认全部收起，并让展开状态跨刷新与后台重启保留。同时需要后台添加主类别，而不是只修改固定 9 类。
- **决定**：
  1. **折叠持久化**：顶层配置区块使用原生 `details/summary`，首次访问无本地记录时全部收起。每个区块使用稳定 `data-config-section` 键，监听 `toggle` 写入 `localStorage` 的 `seu_alert-config-sections-v1`；初始化时恢复，避免重复绑定监听器。「全部展开/收起」批量更新并保存。
  2. **动态主类别**：类别目录允许 1–16 个主类；新增主类自动生成合法 ID 与默认次类，并同步到群画像、角色先验、学院白名单、规则分类、订阅候选项和提取字段。保存校验 ID 格式、唯一性、数量、次类归属与跨文件引用。
  3. **历史兼容**：原 9 类及历史数据保持兼容；已有主类 ID 在编辑器中只读，避免改动后使订阅、规则与历史条目引用失效。
- **理由**：折叠状态属于用户交互偏好，不是服务端配置，存浏览器本地最合适，不污染 YAML。自定义主类必须贯穿配置校验与运行时装配，否则只能“添加成功”却在下一次保存或启动时报未知类别。
- **被否方案**：折叠状态存数据库或 YAML（会把个人界面偏好当共享配置）；仅放宽前端下拉框（后端仍拒绝新类别）；允许直接修改已有主类 ID（破坏历史引用）。
- **后果**：`admin.py` 增加折叠状态恢复与主类编辑器；配置加载、保存与规则分类支持动态目录。全量 **371 项通过**；浏览器验证 21 个区块默认收起、单项折叠、全部展开/收起、刷新及后台进程重启后状态均正确恢复；新增主类后关联控件同步更新。

## ADR-049 长流水线：规则/JEV → 大模型 → 小模型 → 提取 → 个人简报

- **背景**：「按引擎编排」实际上只让规则分类器或 JEV 参与，历史重审甚至绕过 JEV；JEV 低置信只按固定配置升级一次，没有大/小模型连续递进，也没有面向订阅个人的简报。
- **决定**：
  1. **统一入口**：Runner 始终走 `classify_pipeline`。规则模式先规则初判再语义深析；JEV 模式先两层 JEV 分类，再按低置信状态升级。
  2. **递进深析**：`bias.escalate_on_low_conf` 与 `fallback_on_error` 新增 `auto`——大模型深度分析优先，失败、未配置或仍低置信时转小模型；大模型结论稳定则提前结束。显式 `none/small/big/rules` 保持单层或关闭升级。
  3. **两阶段语义**：深析同样先选主类、再仅在该主类下选次类；次类成功才清除 `primary_only`，否则继续递进。
  4. **历史重审**：auto 逐条走完整流水线，而非只跑 JEV；批量统计按实际处理条数更新。
  5. **个人简报**：分发前为每位订阅者生成 60–160 字简报，结合原文、分类与用户类别/关键词偏好；小模型优先、大模型兜底，全部失败用原文模板。按事件+用户+偏好缓存，不阻断通知。
- **理由**：规则/JEV 解决低成本封闭集初判，LLM 解决低置信语义歧义，提取与简报解决开放字段和个人可读性；层层递进既提升质量，也避免每条消息都调用最贵模型。
- **被否方案**：规则/JEV 后直接结束（用户明确指出不完整）；每次同时调用大/小模型（浪费且可能互相覆盖）；简报失败阻断推送（降低可靠性）；为每个用户重复生成相同简报（忽略偏好差异与成本）。
- **后果**：新增 `pipeline/briefing.py`、`tests/test_briefing.py`、`tests/test_pipeline.py`，Runner 增加简报钩子，审核台默认值改为 auto。相关 **150 项通过**，全量 **384 项通过**（含既有 aiosqlite loop closed 警告）；覆盖大→小递进、大模型稳定提前结束、失败降级、规则模式深析、次类状态、按用户简报与去重分发。

## ADR-050 大模型真实响应归一、结果数组选择与逐条抢救

- **背景**：大模型历史重审出现整批失败。读取 `model_calls.resp_json` 后确认四类问题：模型输出 `check/review/prepare/acknowledge` 等动作同义词；个别条目漏 `urg`；单条模式在判定对象后追加回显输入数组；Markdown 包裹与多个数组导致旧正则选错。旧解析器一条不合法即整批返回 None，且错误详情把第一阶段的空 `cat2` 误报为次类非法。
- **决定**：
  1. **结果数组选择**：用 `JSONDecoder.raw_decode` 提取完整数组，优先选择含 `cat/is_info/confidence` 判定字段且长度匹配的结果数组，跳过模型回显的输入数组，兼容 Markdown。
  2. **动作归一**：`check/review/confirm → know`，`prepare/attend_exam → attend`；保留既有别名，未知动作仍拒绝。
  3. **逐条抢救**：批量复核用 `partial=True` 保留合法条目，仅对有效主类继续次类判定；坏条目不拖垮整批。单条试算仍严格要求完整结果。
  4. **第一阶段契约**：主类阶段不要求 `cat2`，提示词明确只输出主类与四种标准动作；错误详情不再误报次类，并补充缺失 `urg` 的定位。
- **理由**：模型格式漂移是常态，不能用一条格式错误惩罚整批；但合法条目也不能静默遗漏，因此返回带 `None` 占位的列表，让重审统计准确反映成功与失败。
- **被否方案**：继续整批拒绝（用户看到的 6 条失败会重复发生）；把所有未知动作当 know（掩盖真实需要提交/报名的动作）；只修提示词不修解析（无法处理历史与边缘输出）。
- **后果**：新增 `tests/test_adr050.py`；真实最近 8 批失败响应复检，7 批可完整恢复，另 1 批保留部分有效条目。核心 **124 项通过**，全量 **393 项通过**（含既有 aiosqlite loop closed 警告）。

## ADR-051 后台界面统一为 HarmonyOS Next Design 视觉语言

- **背景**：后台业务能力已覆盖仪表盘、采集源、信息流、提醒、订阅、全量配置与 AI 语义审核，但主界面仍是传统暗色驾驶舱，审核页使用独立靛蓝色系；缺少统一的液态玻璃材质、弹性阻尼、行星/星环语言与一镜到底视图切换。用户要求前端完全按 HarmonyOS Next Design 的设计语言重做，同时不能破坏现有业务交互与便携版离线运行。
- **决定**：
  1. **表现层独立**：新增 `ui_theme.py` 集中管理外壳 CSS、审核页覆盖样式、SVG 图标与动效脚本；继续由 Flask 返回自包含 HTML，不引入构建链、CDN、外部字体或图片。
  2. **统一 token**：深色/浅色共用语义变量，品牌色沿用东大清绿并调整为极光青绿；统一 8pt 栅格、12–30px 圆角、玻璃边框高光、内外阴影与焦点环。
  3. **液态玻璃**：侧栏、顶栏、卡片、表格、弹层、输入框使用分层半透明背景、`backdrop-filter` 与高光描边；浅色模式单独校准对比度。
  4. **行星/星环**：仪表盘新增纯 CSS/SVG 行星主视觉，侧栏标识与背景轨道呼应；公转与呼吸光晕低频运行，不干扰信息阅读。
  5. **弹性阻尼**：导航、按钮、开关、 chip、卡片按压使用弹簧曲线；视图内容错峰入场，支持 View Transitions API，不支持时回退为弹性淡入。
  6. **一镜到底**：保留 hash 路由与全部 API，只替换视图切换表现；共享外壳与轨道背景不重绘，标题与内容连续过渡。
  7. **响应式与可访问性**：桌面为悬浮玻璃侧栏，窄屏为底部玻璃导航；触控目标不小于 44px，支持键盘焦点与 `prefers-reduced-motion`。
  8. **审核台同构**：通过作用域覆盖样式把 AI 审核页纳入同一设计系统，不修改其轮询、重审、纠偏与配置保存逻辑。
- **理由**：业务功能已较完整，下一阶段的主要短板是信息密度、视觉层级与操作质感。把主题抽成独立模块既满足 HarmonyOS Next 的材质与运动语言，又避免继续膨胀 `admin.py`，并保持 Windows 便携版零依赖、离线可用。
- **被否方案**：引入 Vue/React/Tailwind（破坏无构建与便携打包约束）；使用外部玻璃特效库或图片（离线与供应链风险）；只改仪表盘不改审核页（两套视觉语言割裂）；用大幅动画吸引注意（管理后台应优先保证信息可读性与操作效率）。
- **后果**：新增 `docs/ui-design.md` 与 `src/seu_alert/ui_theme.py`，调整 `admin.py` 的页面装配与少量图标/动效钩子；业务接口与数据结构不变。验证包括 pytest、页面 token/路由/无外部资源断言，以及深色/浅色、桌面/窄屏截图检查。

## ADR-052 生产闭环修复：默认重审、热重启遥测与后台鉴权

- **背景**：生产审计确认三个确定性断点：默认 `auto` 历史重审引用未定义局部变量；热重启收尾旧运行时清掉共享 Telemetry 的新 sink；Linux 服务器版默认对外监听却没有身份鉴权。全量测试另有两条 aiosqlite 连接未关闭导致的线程警告，不满足零警告验收。
- **决定**：
  1. **默认重审**：`auto` 分支不再引用 `_rerun_chunk` 作用域外的 `tree/th`；`_rerun_one(auto)` 本就通过 `classify_pipeline` 完整编排，删除无效参数即可恢复默认入口，不改变业务结果。
  2. **遥测所有权**：`Runtime` 记录本运行时注册的 `telemetry_sink`；旧运行时关闭只在 sink 仍归自己所有时清空。热重启失败时恢复旧 sink，成功时保留新 sink，并用真实 `model_calls` 写入断言验证。
  3. **后台鉴权**：新增进程级 `ADMIN_TOKEN`。配置后所有页面与业务 API 统一鉴权，`/api/identity` 保持公开；浏览器使用原生 Basic Auth（用户名 `admin`、密码为令牌），脚本可使用 Bearer。非回环监听未配置令牌时拒绝启动。
  4. **配置边界**：`ADMIN_TOKEN` 属于进程级安全配置，不通过配置页面修改，避免“保存成功但认证中间件未更新”的假象；修改后需完整重启进程。
  5. **零警告**：修正测试中 aiosqlite 连接未在同一个事件循环生命周期内关闭的问题，不修改数据库层、不过滤警告。
- **理由**：三个问题都位于生产主链路，最小修复即可恢复既有语义；Basic Auth 让浏览器自动完成授权且无需改动现有 `fetch` 调用，Bearer 兼容脚本与启动器。sink 所有权判断比“一律清空/一律保留”更安全，兼顾热重启与进程退出。
- **被否方案**：在 `_rerun_chunk` 重新读取 tree/th（多余且改变读取时机）；热重启时禁用遥测（直接违背要求）；只保护写接口（状态与配置仍会泄露）；把令牌放 URL 或写入 HTML（泄露风险）；过滤 aiosqlite 警告（掩盖资源泄漏）。
- **后果**：新增默认 auto 重审、sink 所有权与重启失败恢复、Basic/Bearer 鉴权、非回环 fail-closed、进程级配置隐藏等回归测试；全量严格模式 **409 passed, 0 warnings**。

## ADR-053 非校园网渠道连接实测与采集解析修复

- **背景**：本轮按用户要求测试所有非校园网专属采集渠道；明确排除 `labor`（劳动教育）与 `seu-lectures`（人文讲座预约系统）。实测发现三处问题：教务处/讲座网站的新版 WebPlus `news-list-item` 使用嵌套 `div` 闭合，旧解析器沿用 `</li>` 只取到每栏目 1 条且混入公众号外链；学院站 `tc.seu.edu.cn` 的封面空 `<a>` 先占用去重集合导致标题链接被误丢；公众号渠道在搜狗返回空 200 或验证码时静默返回 0 条，无法与“无新增”区分。
- **决定**：
  1. **新版教务处列表**：按每个 `news-list-item` 起点切块，在块内取标题链接与日期；只收路径符合站内文章页的链接，过滤 `mp.weixin.qq.com` 等外链；标题为空时读取 `title` 属性。
  2. **学院列表去重**：先确认标题非空，再把路径加入 `seen`；保留无标题封面锚点后的标题锚点。
  3. **公众号风控显式化**：搜索查询做 URL 编码并携带浏览器请求头；HTTP 非 200、验证码/反爬标记、空响应、无 `txt-box` 结构均归入 `WechatMpError`，无有效通知时抛出，让轮询器记录错误而不是静默 0 条；部分账号失败时保留成功结果并打印告警。`friendly_error` 给出可读中文原因。
  4. **测试范围**：仅覆盖非校园网渠道；`labor` 与 `seu-lectures` 不测试、不修改。
- **理由**：解析器只兼容旧模板和先占位去重会系统性漏通知；公众号反爬是外部可控性限制，不能伪装成连接成功，应让后台准确显示错误和修复方向。
- **被否方案**：强制遍历所有 `<div>` 闭合标签（易被嵌套结构破坏）；把空标题链接计入去重；为消除公众号报错而关闭该渠道（违背监控需求）；对搜狗验证码做绕过（不可靠且有合规风险）。
- **后果**：新增 `jwc` 新版列表、学院空封面锚点、公众号空响应/验证码与错误映射回归测试；实际探测 41 个列表/首篇文章中 35 个成功，剩余 6 个为学院站返回 410 的已下架旧文；`jwc`/讲座网站与 `tc` 解析恢复正常，全量测试需重新验收。
