# 分类体系与分类树

> 版本 v0.1 · 2026-10-25 · 分类规则与题干的唯一权威
>
> 实现见 `config/classification.yml`（本地规则，来源/频道白名单）与
> `config/tree.yml`（JEV 分类树），两者独立配置。

**来源差异**：`web_crawl`（教务处/学院/讲座网站/公众号）不产 `homework`——
课程作业只可能来自 QQ 课程群或用户投稿；网站与频道允许的类别由
`source_categories` / `group_categories` 白名单约束，规则命中不在白名单内则降级。

## 9 类总览

| cat | 中文 | 定义 | 典型来源 |
|---|---|---|---|
| `homework` | 作业 | 课程作业、实验、报告、习题提交（有明确提交物和课程归属） | 课程群 · 老师/课代表 |
| `exam` | 考试 | 考试安排、补考、成绩/绩点、考点范围、考试类日程（含"期末考试总体规划"） | 课程群/年级群 · 老师/教务处 |
| `competition` | 竞赛 | 学科竞赛、创业大赛、招新选拔（有评选/排名性质） | 年级群/竞赛群 |
| `research` | 科研 | 科研训练项目流程（SRTP/大创/国省创）：立项发布、选题、开题、中期、结题答辩、分数公告 | SRTP群/学院群 · 负责老师 |
| `exchange` | 国际交流 | 国际交流、访学、交换生、国际会议、奖学金（涉外） | 年级群 · 国际处/学院 |
| `lecture` | 讲座活动 | 参加型：讲座、宣讲会、大会、团建、运动会集合、赛事观摩（有时间地点、去参加） | 年级群/社团群 |
| `task` | 事务任务 | 事务型：信息收集、填表、接龙、截图上报、团课学习、班会签到（要做一个动作，但不是课程作业） | 班群/班干部群 |
| `notice` | 通知 | 其他正式通知：停水停电、放假、缴费、调课、场馆关闭（仅需知晓） | 任意群 · 辅导员/教务处 |
| `chat` | 闲聊 | 寒暄、灌水、表情包、与信息无关 | 任意 |

**边界判据**（写进题干，供 JEV 区分）：

- `lecture` vs `task`：去参加 vs 做一个动作
- `homework` vs `task`：课程提交物 vs 事务动作
- `competition` vs `research`：评选/排名性质 vs 项目制流程（立项→阶段→结题）
- `notice` vs `task`：仅需知晓 vs 需要动作

**cat2（次类别，ADR-042）**：主类别下的从属类别。先选主类别，再仅在该主类别的次类别集合内选一个；例如 `homework → problem_set / lab_report / course_paper`。历史 `cat2=主类别` 或空值在读取时归一为该主类别的默认次类。次类不再承担“第二主类别”语义，订阅仍只按主类别匹配。

**urg 等级**（score 0-3）：0 无时限或闲聊 / 1 本周内需关注 / 2 三天内需行动 / 3 当天截止或已截止。

## L2 · JEV 根调用（1 次 5 题）

ADR-042 起根调用只判断主类别与实质信息；次类别在通过后单独调用（见下文「第二层分类」）。

**所有独立判断塞进一次调用**——题数在 1~16 间几乎不增加成本（同一份 state），拆多次顺序调用只是白加延迟。

```json
{
  "model": "NeoHorse-Jev-4B",
  "state": "【群：计科2201班群（画像：课程群·无绑定课程）】【发送者：学习委员-小陈（学生干部）】@全体成员 高等数学(下)第五章习题册作业已发布，请于11月15日(周五) 23:59 前提交至学习通，逾期不计分。",
  "questions": {
    "is_info": { "type": "noul", "instructions": "是否包含学生需要知晓或采取行动的实质性信息（排除寒暄、灌水、纯表情、无实质内容的转发）" },
    "cat": { "type": "choice", "criteria": {
      "homework": "课程作业、实验、报告、习题提交",
      "exam": "考试安排、补考、成绩、考点范围",
      "competition": "学科竞赛、创业大赛、招新选拔",
      "research": "科研训练项目（SRTP/大创/国省创）流程：立项、选题、开题、中期、结题、分数",
      "exchange": "国际交流、访学、交换、国际会议、奖学金",
      "lecture": "参加型活动：讲座、宣讲会、大会、团建、集合",
      "task": "事务任务：信息收集、填表、接龙、截图上报、团课学习",
      "notice": "其他正式通知：停水停电、放假、缴费、调课",
      "chat": "寒暄、灌水、表情、与信息无关" } },
    "urg": { "type": "score", "criteria": ["无时限或闲聊", "本周内需关注", "3 天内需行动", "当天截止或已截止"] },
    "has_ddl": { "type": "noul", "instructions": "是否包含具体或可推算的截止时间（如 11月15日 23:59、本周五前、两周内）" },
    "action": { "type": "choice", "criteria": {
      "submit": "需要提交作业/作品/材料", "signup": "需要报名或注册",
      "attend": "需要出席或参加", "know": "仅需知晓，无需行动" } }
  }
}
```

**state 模板**：`【群：{group_name}（画像：{kind}{·绑定课程 course}）】【发送者：{sender_card}（{role}）】{text}`——画像写入 state 当 JEV 上下文；课程群已绑课程时 JEV 知道语境，`course` 字段免识别。

**用法要点**：

- `choice` 返回 probabilities：前两名接近 → `low_conf` 进人工复核队列（免费质检信号）
- state 自行截断到 ~1500 字 + 截断标记（上游 422 不静默截断）
- 丢弃条件：`is_info` 低于阈值（初值 0.6）或 `cat = chat`
- 后备方案（金标准集准确率不达标时再启用）：后三题（urg/has_ddl/action）下沉到 L3 分支，代价是正类消息多一次调用

**实现口径（ADR-035，`pipeline/jev.py` + `pipeline/tree.py`）**：

- **请求**：`POST {JEV_BASE_URL}/v1/decision`，`Authorization: Bearer <JEV_API_KEY>`，请求体即上面的 JSON。
- **响应**：`{"model", "answers": {"<题名>": {...}}, "usage": {"input_tokens", "output_tokens"}}`；
  `noul` 题 → `{"noul": 0~1}`；`choice` 题 → `{"choice", "probabilities": {选项: 概率}, "confidence"}`；
  `score` 题 → `{"score": 期望值, "probabilities": {"等级编号": 概率}, "confidence"}`。答案以题名为键，与请求一一对应。
- **强校验**：缺题、`choice` 落在选项集外、概率非法、`noul` 不在 0~1，一律视为本次调用无效（走降级链），不拿残缺结果硬判。
- **state**：`【审核口径】{口径}\n【群：{group_name}（画像：{kind}{·绑定课程 course}）】【发送者：{sender_card}（{role}）】{text}`。
  口径段按 `ai-review.yml` 依次取：`jev.preamble` → `jev.system_prompt` → 内置默认（随 `bias.stance`），
  再追加 `jev.extra_prompt`（补充审核规则），整段上限 1500 字；文本截断到
  `tree.yml` 的 `root.state_max_chars` 并追加截断标记，防上游 422。
- **类别白名单**：主类 `cat` 按来源 / 频道 / 学院 / 群默认类别 / 角色先验收窄；次类 `cat2` 只在该主类别的次类集合内选择，并继续受学院与群/角色的次类白名单约束。
- **urg**：取 `score` 四舍五入到 0~3；`action`：取 `choice`。
- **低置信**：`cat` 的前两名概率差 < `thresholds.low_conf_margin` → `low_conf=True`，按 `bias.escalate_on_low_conf` 决定是否升级复核。
- **丢弃**：`is_info < thresholds.is_info_below` 或 `cat ∈ drop_if.cat_in` → 记 `filtered_log(stage=jev_drop)`，
  事件仍写 `events` 表（便于复核误杀，且重启后同内容拷贝不再重复付费）。

## 第二层分类：次类别（ADR-042）

主类别通过后，JEV 发起 `stage=secondary` 的独立调用，选项严格限定为该主类别的次类集合（1–16 项）：

```json
{
  "model": "NeoHorse-Jev-4B",
  "state": "【审核口径】…【群：马原群】高等数学第五章习题册作业…",
  "questions": {
    "cat2": { "type": "choice", "instructions": "这条消息在「homework」下的具体次类别",
              "criteria": { "problem_set": "习题册、课后习题与在线练习",
                            "lab_report": "课程实验、实验数据与报告提交",
                            "course_paper": "课程论文、调研报告与课程设计" } }
  }
}
```

- 次类集合来自 `tree.yml.secondary_categories`，后台可视化编辑后模型提示词同步更新；
- 次类判定失败：保留主类结论，使用该主类默认次类并标 `low_conf`；
- 大/小模型复核同样两阶段：第一批只选主类，第二批只选该主类下的次类；
- 每层最多 16 个选项，后台保存与加载均强制校验；不同主类别的次类集合不得完全相同；
- 学院采集与群/角色先验可进一步收窄主类与次类白名单。

## L3 · 分支问题组（按 cat 条件触发）

只对通过 L2 的消息发起第二次 JEV 调用，成本 ≈ 正类消息数。

| cat | 分支问题 | 说明 |
|---|---|---|
| homework / exam | `channel`（chaoxing/yuketang/email/offline/other）；`exam_type`（期末/期中/补考/四六级/其他，仅 exam） | **画像已绑课程的群跳过课程识别**；未绑课程才做候选课程 noul（别名词典预筛 1~3 门，上限 16 题） |
| competition | `reg_ddl`（报名截止?）/ `final_ddl`（作品截止?）/ `team`（是否组队?）三个 noul | 双 deadline 场景 |
| research | `stage`（choice：立项发布/选题申报/开题/中期检查/结题答辩/分数公告） | SRTP 项目生命周期 |
| exchange | `program_type`（交换/访学/会议/奖学金/其他）/ `eligibility`（限年级专业?） | |
| lecture | `format`（线上/线下）/ `signup`（需报名?） | |
| task | `form_channel`（接龙/问卷星/邮件/线下）/ `scope` | |
| notice | `scope`（全校/院/班） | |
| chat | 无（L2 即丢弃） | |

**定义深、实现浅**：分支结构一次定全（题干占位），先实现 homework/exam 分支；其余等金标准集攒出标注数据再填题干——没有标注数据的分支问了也是瞎问。

**候选课程识别（未绑课程群）**：课程别名词典（"高数/高等数学/微积分"→ 高等数学）在原文做字面匹配，命中的 1~3 门课变成 noul 问题让 JEV 确认；词典未命中时只剩 channel 题。

**内置题干（`pipeline/jev.py` 的 `BRANCH_QUESTIONS`）**：`tree.yml` 的分支只写题名，题干内置在代码里，
按 `cat` 命中分支后只问该类别 applicable 的题（如 `exam_type` 仅 `exam` 问）。题名不在下表的分支问题会被跳过并留痕。

| 题名 | 题型 | 选项 / 说明 | 写入字段 |
|---|---|---|---|
| `channel` | choice | chaoxing 学习通 / yuketang 雨课堂 / email / offline 线下 / other | `channel` |
| `exam_type` | choice | final 期末 / midterm 期中 / makeup 补考缓考 / cet 四六级 / other | 仅留痕 |
| `reg_ddl` / `final_ddl` / `team` | noul | 报名截止？/ 成果提交截止？/ 需要或允许组队？ | 仅留痕，供 L4 配对 |
| `stage` | choice | announce 立项发布 / topic 选题 / opening 开题 / midterm 中期 / closing 结题 / score 分数公告 | `stage` |
| `program_type` | choice | exchange 交换 / visiting 访学 / conference 会议 / scholarship 奖学金 / other | 仅留痕 |
| `eligibility` | noul | 是否限定年级或专业 | 仅留痕 |
| `format` | choice | online 线上 / offline 线下 / hybrid 混合 / unknown 未说明 | 仅留痕 |
| `signup` | noul | 是否需要报名 | 仅留痕 |
| `form_channel` | choice | jielong 接龙 / wenjuanxing 问卷 / email / offline / other | 仅留痕 |
| `scope` | choice | school 全校 / grade 年级 / class 班级或课程 | `scope` |

分支调用同样走统一审核追踪（`stage=branch`），失败只丢分支字段、不影响 L2 的主判定。

## L4 · 信息提取（Chat 小模型，按需触发）

**触发器**（全部满足才调用）：该字段规则未拿到 ∧ `has_ddl` 高于阈值（或该类别需要）∧ 原文 ≤1500 字。

| cat | 提取字段（开放集） |
|---|---|
| homework | deadline |
| exam | exam_time |
| competition | deadlines[报名, 作品]（**注意配对**） |
| research | deadline |
| exchange | deadline |
| lecture | time + place |
| task | deadline |
| notice | 通常无 |
| chat | 无 |

**契约**：

```
输入: 原文 + 正则提取到的候选时间片段（或空）
输出: {"deadline": "2026-11-15T23:59:00+08:00" | null, "raw_expr": "本周五前", "confidence": 0.0-1.0}
硬约束: 禁止携带任何思考参数（neohorse-1-9b 400 坑）
回落链: 解析失败 → 带错误重试 1 次 → 正则结果 → "截止时间见原文" + low_conf 进复核队列
```

DDL 规则兜底（L4 之前先跑）：正则 + 中文日期解析（Python `dateparser` / `chrono`）提"11月15日 23:59""本周五前"这类；**提取不到就只推原文 + 紧急度，不硬猜**——猜错的截止时间比没有更糟。

**实现口径（ADR-035，`pipeline/extract.py`）**：`rule_deadline(text)` 用正则找候选时间片段并交给 `dateparser`
解析成带 `+08:00` 的 ISO8601（缺年份按"不早于昨天"取今年或明年，因为截止时间总在未来）；
命中即 `deadline_src=regex`，不再调模型。未命中且 `has_ddl=True`、该类别配置了提取字段、原文 ≤1500 字时，
才调小模型（`tree.yml` 的 `extract.fields`，`stage=extract`，禁思考参数）：

```
输入: 原文（截断）+ 类别 + 需要的字段名
输出: {"deadline": ISO8601 | null, "raw_expr": "原文表述", "confidence": 0.0-1.0, ...}
回落链: 解析失败 → 带错误信息重试 1 次 → 规则结果 → deadline 留空 + low_conf 进复核队列
```

模型给出的时间必须能解析且落在合理区间，否则弃用——**宁可留空，不写入编造的截止时间**。

## 语义复核（大模型 / 小模型，ADR-035）

LLM **不替代 JEV 做主分类**（ADR-003/004 不变），只在四种情况介入：

| 场景 | 触发 | 结果去向 |
|---|---|---|
| 升级复核 | JEV 判定低置信（`bias.escalate_on_low_conf`） | 按 `bias.conflict` 决定采信谁 |
| 失败兜底 | JEV 未配置 / 调用失败 / 熔断 / 暂停（`bias.fallback_on_error`） | 直接采信复核结论 |
| 影子抽样 | 规则树判定后按 `bias.shadow_rate` 抽样 | 只写 `labels(source=shadow)`，不生效 |
| 历史重审 | 管理员在审核页发起 | 写回 `items` 或只出报告（见 config.md 重审模式） |

**契约**：一次请求打包若干条，system 为审核口径，user 为 JSON 数组
`[{"index": 0, "source": "qq_group", "group": "马原群", "text": "..."}]`；模型必须回等长 JSON 数组，元素形如
`{"index": 0, "cat": "homework", "cat2": "problem_set", "is_info": 0.93, "urg": 3, "has_ddl": true,
"action": "submit", "confidence": 0.8, "reason": "不超过 30 字的依据"}`。

**强校验**（任一条不满足即整批无效 → 重试一次 → 仍无效则保持原判定并标低置信）：

- 必须是 JSON 数组且长度等于送审条数；`index` 必须是整数、属于本批且不重复（防串批、防漏判被记成成功）；
- `cat` 必须是合法主类别；`cat2` 必须是该主类别下的合法次类别（旧值 `cat2=主类`/空值归一为默认次类）；
- `is_info` / `confidence` 必须是 0~1 的数值，`urg` 必须是 0~3 的整数，`has_ddl` 必须是布尔，`action` 必须合法；
  **`"false"`、`"0.9"` 这类字符串一律不接受**（参考 freebie-radar：字符串 false 会被当成通过）；
- `reason` 必须是字符串（截断 60 字）。

**动作归一（ADR-041）**：模型偶尔用同义词表达动作，校验器只归一语义明确的别名，未知值仍拒绝：
`none/read/view/acknowledge/no_action → know`；
`apply/fill_form/fill_in/complete_form/submit_materials/submit_documents/submit_material → submit`；
`register → signup`；`participate/join → attend`。`cat2=""` 或旧值 `cat2=主类` 归一为该主类的默认次类。

**调用成败与契约校验一致（ADR-041）**：HTTP 200 不代表审核成功。`ChatClient.complete(validate=...)` 在追踪上下文内执行业务校验，
失败抛 `ChatValidationError`，该次调用记为 `ok=false` 并保留 token、原始响应与具体错误；批次重试一次仍失败才记条目失败。
契约错误计入失败但不触发服务熔断（429/5xx/网络故障仍熔断）。

**提示词分层**（`ai-review.yml`，保存即热生效）：

```
[system_prompt 覆盖 || 内置默认口径]
+ 类别清单与边界判据（取自 tree.yml 的 categories，单一权威，加类别不用改提示词）
+ 审核偏向（bias.stance）
+ 补充审核规则（extra_prompt，"务必优先遵守"）
+ 纠偏样本（bias.learn_from_review：管理员改过的正例 / 模型判错的反例）
```

复核自身的 `confidence` 低于 `bias.confidence_floor` 时标低置信；JEV 与复核结论的类别不一致时按
`bias.conflict` 处理——`jev` 保持 JEV，`llm` 采信复核，`review`（默认）保持 JEV 的类别并标低置信进人工复核队列。

## 发送者过滤（L1a，可选有损）

**四原则：默认关闭 · 可 dry-run · 可审计 · 一键恢复。** 过滤只发生在分类之前，不改变分类与分发语义。

- **用途是限流保命，不是提准**：避免达到 JEV 并发/容量限制（429）的最后一道静态闸
- **黑名单优先于白名单**：黑名单只丢已知噪音（营销号、刷屏机器人），代价近乎零；白名单"只信这几个人"会漏掉转发通知的普通同学——只有 dry-run 报告显示收益远大于代价时才开
- **角色表达优先于 user_id**：`allow: [课程老师, 辅导员]` 耐换届；user_id 留给个别例外（如拉黑某个营销号）
- **顺序在去重之前**（见 architecture.md 不变量 2）
- dry-run：只记录不滤除，24h 后报告"该滤掉 N 条，其中 M 条含预筛关键词命中"——M 就是开启后的已知漏报基线，先看数再决定
- audit：持续复盘"被滤消息里有关键词命中的清单"

## 限流防线（从无损到有损）

1. **去重**（免费）——砍重复转发
2. **关键词预筛**（免费）——砍灌水；预筛词 = 通用词 ∪ 画像词（只画像词会在课程群漏掉转发的竞赛通知）
3. **发送者过滤**（免费但有损，可选默认关）
4. **有界并发队列 + 指数退避**——429 的正面防线；traceId 留档；超时请求按内容 hash 幂等，不无条件重试
5. **压力降级**——队列积压/429 频繁时临时切"仅关键词强命中"或 digest-only，按群公平降级：**宁可晚到，不可静默丢**

## 阈值校准方法

- **noul 概率不是校准正确率**（API 文档原话）：阈值不拍脑袋——先人工标 200~500 条真实群消息，看分数分布再定（如 0.7），标注集留下当回归测试
- **金标准集**：30~50 条真实课程通知（从任何渠道复制的真通知），贴进测试群或存文件；同时是验收基准、调 prompt 依据、回归测试
- **稳定性抽检**：同一批消息隔天重跑，输出抖动大的字段只能进 Digest，不能触发即时推送
- **跨画像冲突样本单独统计**（画像先验与内容判断不一致的消息）——画像设计的风向标，金标准集里专门留一批
