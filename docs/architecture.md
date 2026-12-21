# 架构总览

> 版本 v0.5 · 2026-10-25 · 本文是架构的唯一权威描述

## 设计原则（一句话）

> **封闭集的判断交给 JEV，开放集的抽取交给小模型，字面匹配交给规则，元数据（群/发送者）交给画像——模型调用量沿「免费 → 便宜 → 贵」单向递增。**

## 分层管线

```mermaid
graph TB
  M["L0 · 群画像 + 发送者角色（人工配置 · 免费）<br/>课程绑定 · 范围 · 角色先验 · 画像预筛词"] --> S{"L1a · 发送者过滤（可选 · 默认 off）"}
  S -->|"白/黑名单命中"| D1["丢弃 · 记录原因<br/>dry-run 时只记录"]
  S -->|"通过 / 未启用"| B["L1b · 内容去重（同通知多群只判一次）"]
  B --> K["L1c · 关键词预筛（通用词 ∪ 画像词）"]
  K -.->|未命中| X["丢弃并记录"]
  K -->|命中| L2["L2 · JEV 根调用 · 1 次 5 题<br/>is_info / cat / urg / has_ddl / action"]
  L2 -->|"通过"| S2["L2+ · 次类别判定<br/>仅该主类别的次类集合（≤16）"]
  S2 --> L3{"L3 · 按 cat 分支（JEV 条件调用）"}
  L2 -.->|"chat 或低于阈值"| X
  L3 -->|"作业 / 考试"| A1["渠道；画像未绑课程时候选课程 noul"]
  L3 -->|"竞赛"| A2["报名 ddl / 决赛 ddl / 组队"]
  L3 -->|"科研 SRTP"| A3["stage：立项/选题/开题/中期/结题/分数"]
  L3 -->|"讲座 / 任务 / 通知"| A4["形式 · 报名 · 范围 · 填表渠道"]
    A1 --> E{"has_ddl 且规则未拿到？"}
    A2 --> E
    A3 --> E
    A4 --> E
    E -->|是| L4["L4 · Chat 小模型：开放集提取<br/>禁思考参数 · 失败回落原文"]
    E -->|否| C["ClassifiedEvent"]
    L4 --> C
    L2 -.->|"主类/次类低置信"| DEEP["深度复核：大模型 → 小模型<br/>auto 递进，直到结论稳定"]
    DEEP --> C
    C --> BRIEF["个人简报：按订阅偏好生成<br/>小模型优先，大模型兜底，失败用模板"]
    BRIEF --> M5["L5 · 订阅匹配：群 × cat × 关键词 × 免打扰<br/>即时推送（urg ≥ 阈值）或 Digest"]
  classDef rule fill:#6b7280,stroke:#9ca3af,color:#ffffff
  classDef llm fill:#0d9488,stroke:#0f766e,color:#ffffff
  class M,S,D1,B,K,X,E,M5 rule
  class L4 llm
```

图例：**蓝 = JEV 判断（按消息计费）· 灰 = 规则与人工配置（免费）· 青 = Chat 小模型（仅按需触发）**。多数消息死在 L0/L1；JEV 低置信时进入大模型→小模型递进深析，分发前再按订阅偏好生成个人简报，模型不可用时均有规则或模板兜底。

## 各层职责

| 层 | 工具 | 输入 → 输出 | 成本 |
|---|---|---|---|
| L0 渠道画像 | 人工配置（groups.yml） | 群 + 发送者 → 课程绑定 / 范围 / 角色先验 / 画像预筛词 | 免费 |
| L1a 发送者过滤 | 规则（可选，默认 off） | 白/黑名单 → 丢弃或放行 | 免费（有损） |
| L1b 内容去重 | 规则（内容 hash） | 同内容多群转发 → 一次分类、多群 fan-in | 免费 |
| L1c 关键词预筛 | 规则（通用词 ∪ 画像词） | 命中才进模型 | 免费 |
| L2 JEV 根调用 | NeoHorse-Jev-4B `/v1/systemone` | 留/不留 + 主类 cat + urg + has_ddl + action | 按消息 |
| L2+ 次类判定 | JEV / 大模型 / 小模型 | 仅在该主类别的次类集合内选 cat2（≤16） | 按正类 |
| L3 分支 | JEV 条件调用 | 按 cat 问封闭集字段（stage/channel/format/scope…） | 按正类 |
| L4 信息提取 | neohorse-1-9b（Chat Completion） | 开放集字段：deadline / exam_time / time+place | 按需（极少） |
| L2+ 语义复核（ADR-035） | 大模型 / 小模型（Chat Completion） | JEV 低置信时升级复核、JEV 不可用时兜底、影子抽样、历史重审 | 按需（低置信个位数占比） |
| L5 匹配分发 | 规则（SQLite） | 群 × cat × 关键词 × 免打扰 → 即时推 / Digest | 免费 |

各层细节见 [classification.md](classification.md)，配置 schema 见 [config.md](config.md)。

### 审核闭环（ADR-035）

三条模型工作流（JEV 分类树、大模型、小模型）共用一个**审核追踪层**与一份**热配置口径**：

```mermaid
graph LR
  C["ClassifiedEvent 或 丢弃判定"] --> T["统一审核追踪<br/>调用记录 · 耗时 · token · 判定摘要"]
  T --> DB[("model_calls 表")]
  T --> UI["后台「AI 语义审核」<br/>实时进度 · 层状态 · 执行流水"]
  UI -->|"改口径 / 偏向 / 阈值"| CFG[("config/ai-review.yml<br/>tree.yml 阈值")]
  CFG -.->|"mtime 热重载，下次调用即生效"| L2
  UI -->|"单条纠偏"| LB[("labels(source=review)<br/>items.review_lock")]
  LB -.->|"few-shot 注入"| L2P["L2+ 语义复核"]
  UI -->|"历史重审"| L2P
```

分工不变（ADR-003/004）：封闭集判断仍由 JEV 主判；LLM 只做**复核**，且对模型输出了做逐字段强校验——
无效输出保持原判定并标低置信，绝不把无效输出当成通过。管理员的人工纠偏优先级高于一切自动流程，
重审默认不覆盖已锁定条目。

## 采集层（入口）

| 源 | 状态 | 说明 |
|---|---|---|
| QQ 群消息 | ✅ 已落地（内部增强） | OneBot 11 反向 WS（NapCat），`adapters/onebot.py`；ADR-023 后定位为内部通道，不专门维护 |
| **SEU-Monitor 归档库** | ✅ 已落地 | 教务处六栏目，`adapters/web/seu_monitor.py`，群 = `web-jwc`（ADR-022） |
| **SEUdaily 网页库** | ✅ 已落地 | jwc/cse 等站，`adapters/web/seudaily.py`，群 = `web-cse` 等 |
| **用户投稿** | ✅ 已落地（内部） | 公众号/私聊转发/拍图的引擎侧入口，`adapters/user_report.py`；提取栈见下 |
| **各学院官网（33 院系）** | ✅ 已落地 | `adapters/web/seu_colleges.py` 直采（WebPlus，config/colleges.yml），群 = `web-<学院>`（ADR-024） |
| **劳动教育课程平台** | ✅ 已落地（未联网验证） | `adapters/web/labor.py`，移植 SEU-Labor-Course-Pusher 源码（CAS 登录+课程表解析），群 = `web-labor`（ADR-024） |
| **公众号文章（多账号）** | ✅ 已落地 | `adapters/web/wechat_mp.py`：免登录（搜狗发现+mp 公开正文）+ 大/小模型代读汇总讲座字段，群 = `web-mp-<key>`（ADR-025） |
| **人文讲座预约系统** | ✅ 已落地（未联网验证） | `adapters/web/seu_lectures.py`：移植 seu-lecture-cli **仅监控**（不预约不抢票），群 = `web-lecture`（ADR-025） |
| 其他学校网站 | 后续 | 新 adapter 实现 Adapter 协议即可 |

web 源轮询：首次全量 backfill，之后增量（`web_seen` 表）；与 QQ 消息共用分类树，跨源同内容由去重自动合并（fan-in）。

## 投稿提取栈（ADR-023）

用户投稿（文字/图片）进入管道前，先把“图/口语/混乱格式”变成干净的 RawEvent.text。降级链可配置（`SUBMIT_EXTRACT_CHAIN`，默认 `vision,big,small`）：

| 层 | 协议 | 职责 | 失败后 |
|---|---|---|---|
| OCR/视觉模型（讯飞星火等） | Chat Completion（图片 base64）/ 专用 OCR 协议 | 图片 → 文本 | 下一层 |
| 大模型（可选层） | Chat Completion | 口语/混乱文本 → 规范通知文本 | 下一层 |
| 小模型（备用层，neohorse-1-9b） | Chat Completion | 同上，免费额度 | 原文 + low_conf |

结构化分类仍由 JEV 分类树负责（不替代）；DDL 等字段提取仍在 L4。所有层的原始输入/输出落 `submissions` 表备审。

## 临期提醒调度（ADR-023）

L5 匹配后，带 deadline 的 item 为每个匹配用户生成多轮临期提醒（默认截止前 24h/3h，可配），调度器每分钟扫描 `reminders` 表触发，走 deliver 层（与即时/Digest 同一出口）。

## 数据契约

```jsonc
// RawEvent —— 所有采集源（QQ群/爬虫/用户上报）归一后的唯一入口结构
{
  "source": "qq_group",              // qq_group | web_crawl | user_report
  "group_id": "123456789",
  "group_name": "马原群",
  "sender_id": "10001",
  "sender_card": "王老师",
  "msg_id": "...",
  "text": "...",
  "ts": 1761360000,
  "at_all": true
}

// ClassifiedEvent —— 分类树的唯一输出（分类器契约，与模型实现解耦）
{
  "event_id": "...",
  "groups": ["123456789", "987654321"],   // 去重后所有来源群；匹配任一命中即推
  "cat": "homework",                       // 9 类之一
  "cat2": "problem_set",                 // 主类 homework 下的次类别（ADR-042）
  "is_info": 0.93,                         // JEV noul 原始值
  "urg": 2,                                // 0-3
  "action": "submit",                      // submit | signup | attend | know
  "has_ddl": true,
  "course": "马原",                         // 画像绑定或提取
  "scope": "course",                       // course | grade | class | school
  "channel": "chaoxing",                   // chaoxing | yuketang | email | offline | other
  "stage": null,                           // research 类：立项/选题/开题/中期/结题/分数
  "deadline": "2026-11-15T23:59:00+08:00", // 规则或 L4 产出
  "deadline_src": "regex",                 // regex | llm | none
  "low_conf": false,                       // choice 概率边缘 / 兜底触发 / L4 失败
  "raw_text": "...",
  "model_calls": ["jev:root", "jev:branch:homework"]
}
```

**契约先于实现**：分类器模块只认 `RawEvent → ClassifiedEvent`。今天接 neohorse-1-9b 做提取、明天换模型/换 JEV，上层无感——与 OneBot「只对接协议」同一思路。

## 关键不变量

1. **分类一次，匹配多次**：每条消息只过树一次；匹配 N 个用户是本地查询。模型成本只与消息量有关，与用户数无关（规模化的前提）。
2. **预筛链顺序不可反**：发送者过滤 → 去重 → 关键词。若先去重，被发送者过滤丢掉的拷贝已登记 hash，同内容在其他群的拷贝会被误判“已见过”而跳过——过滤丢弃污染去重状态，造成静默漏报。
3. **去重 fan-in**：一条 ClassifiedEvent 记录所有来源群；省的是分类成本，不是分发覆盖面。
4. **宁漏勿误**：负类静默是生死线（误推十条九条垃圾 → 用户静音/删好友，试点即死）。所有阈值默认从严。
5. **有损过滤器四原则**：默认关闭 · 可 dry-run · 可审计 · 一键恢复。发送者过滤是唯一有损预筛，按此实现。
6. **画像绑定用 group_id 不用群名**：改名/换届不失效；群名只是标签。

## 模型接入

### JEV（NeoHorse-Jev-4B，主分类器）

| 项 | 值 |
|---|---|
| 端点 | `POST https://tokenrhythm.studio/v1/decision`（System One 兼容：`/v1/systemone`） |
| 鉴权 | `Authorization: Bearer <平台Key>`，`Content-Type: application/json` |
| 题型 | `noul`（0~1 成立概率）/ `choice`（选项 + probabilities）/ `score`（0 编号等级期望） |
| 限额 | 每次 1~16 题；纯文本 JSON ≤ 1 MiB；带图（1 张 PNG base64）≤ 8 MiB 且只能一题 |
| 计费口径 | `/v1/decision` 优先记打包输入 `input_tokens`，未提供用 `input_details.expanded_tokens`；**题数在 1~16 间几乎不增加成本**（同一份 state） |
| 错误 | 401 密钥无效 / 403 无灰度 / 413 超限 / 422 参数或上游输入限制 / 429 容量限流 / 502-504 上游故障；统一返回 `code`/`message`/`traceId` |
| 硬约束 | 上游有输入 token 上限且**不会静默截断**（长合并转发会 422）→ state 自行截断到 ~1500 字并加截断标记；**已发送的超时请求不要无条件重试**（用内容 hash 做幂等键）；概率与 confidence 不可当作经校准的正确率 |

调用纪律：有界并发队列 + 指数退避（429）；traceId 留档；相同 state 文本命中缓存直接复用。

### neohorse-1-9b（仅 L4 开放集提取）

| 项 | 值 |
|---|---|
| 协议 | Chat Completion（OpenAI 兼容），tokenrhythm.studio 平台 |
| **硬约束** | **请求禁止携带任何思考参数**——该模型只接受"不思考"，带任何推理档位字段一律 400（模型/网关自身限制，与客户端无关）。封装前先用最小请求（空 system + 一条 user message、无 reasoning 字段）验证 200 |
| 用途 | 仅开放集提取：deadline / exam_time / time+place 归一化。不判类别、不提课程 |
| 回落链 | 解析失败 → 带错误信息重试 1 次 → 规则结果 → "见原文" + `low_conf` 进人工复核队列 |
| 成本 | 免费额度有期限：从第一天记录每次调用 token 用量，到期前计算迁移成本（契约不变，换模型只是配置改动） |

### JEV 的备用位置（选项，不急着上）

小模型判了正类但 `is_info` 边缘时，可用 `/v1/decision` 单问一题 noul 做二级复核——便宜的二审。
ADR-035 落地的做法是把这一步交给大模型 / 小模型的**语义复核**（见 classification.md），JEV 仍是主判。

### 统一审核追踪与自保（ADR-035）

- **每次模型调用都留痕**：层 / 阶段 / 模型 / 耗时 / token / 成败 / traceId / 关联事件 / 判定摘要，
  先进进程内环形缓冲（实时面板读这里），再经 Runtime 连接落 `model_calls` 表（配额监控与排障）。
- **每层自保**：有界并发闸（`ai-review.yml` 的 `concurrency`，可在审核页实时调）→ 429 / 5xx 指数退避
  （最多重试 2 次；已发出的超时请求按内容 hash 幂等，不无条件重发）→ 连续失败达阈值自动熔断一段冷却期，
  期间直接走降级链。管理员可在审核页手动暂停某一层或复位熔断。
- **降级链**（`bias.fallback_on_error` / `bias.escalate_on_low_conf`）：JEV 不可用 → 小模型兜底 → 大模型兜底 →
  规则分类器；JEV 低置信 → 按配置升级到小模型或大模型复核。任何一层失败都不会让消息静默丢失：
  最差情况是按规则分类入库并标低置信进人工复核。
- **端点安全**：请求发出前校验模型端点，仅允许 http/https，拒绝 localhost / 环回 / 私有 / 保留地址；
  本地或局域网模型需显式 `ALLOW_PRIVATE_MODEL_ENDPOINTS=1`。

## 部署

| 阶段 | 环境 | 说明 |
|---|---|---|
| 开发/打通 | Windows 11 | NapCat + 业务进程 + SQLite 全在一台机 |
| 常驻 | 一台 ARM64 小主机（例：RK3588S / 6GB / Debian，局域网内） | 只是"搬家"：业务代码全平台通用，改 `.env` 里的 OneBot WS 地址与 token，零代码改动 |

迁移前必须埋好的点：

- 所有路径/端口/token 走 `.env` 或配置文件，代码零硬编码（同时满足"运行期不写系统目录"的约束）
- SQLite 单文件 + WAL，备份 = 拷贝文件
- NapCat 上 Pi：确认 arm64 部署方式（Docker 多架构镜像或 Python 直跑）；无头环境无扫码框，登录入口用日志链接或 WebUI，**提前试通**
- 掉线看门狗：QQ 登录态会过期，检测掉线 → 告警管理员（Pi 无人值守时是刚需）
- 业务机连 Pi 上的 NapCat 走局域网固定 IP / 主机名

## 风险与缓解

| 风险 | 缓解 |
|---|---|
| **封号**（非官方客户端固有） | 用注册过一段时间的**小号**，不用主号、不用刚注册的号；发送限速；避开 go-cqhttp/Mirai 等停更/被针对的实现 |
| **隐私**（群消息是他人内容） | 最小化保留（hash + 原文，N 天自动清理）；bot 进群明示存在；不把 A 群消息原文透给无关用户 |
| **平台 ToS** | 学习通/雨课堂 cookie 爬虫违反服务条款，只做个人尺度；先走"用户转发上报"零风险路径 |
| **模型配额/限流** | 五层防线（见 classification.md）；预筛 + 缓存 + 可选发送者过滤压量；超预算报警 |
| **画像配置错误**（绑错课程 = 路由错） | 画像变更写审计日志；dry-run 先评估；错误只影响路由不污染分类树 |
| **掉线**（登录态过期） | 看门狗告警；重扫流程文档化 |
