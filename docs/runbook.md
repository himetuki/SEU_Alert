# 操作手册（runbook）

> 版本 v0.1 · 2026-10-25 · P0/P1 的操作步骤。所有命令在**项目根目录**执行；venv、pip 缓存、数据、NapCat 全部在项目内。

## 0. 一次性环境搭建（已完成 ✅）

```bash
py -V:3.13 -m venv .venv
set PIP_CACHE_DIR=%CD%\.pipcache
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python -m seu_alert.store.db      # 建 10 张表
.venv\Scripts\python -m pytest                 # 22 项测试
```

> Windows 控制台中文输出乱码时，先 `set PYTHONIOENCODING=utf-8`。

## 1. NapCat 安装与配置（解压已完成 ✅，待用户运行/登录/配置）

**已就绪**：NapCat v4.18.41（Node 运行时自带，无需装 Node）已解压到 `napcat/`：

- 启动器：`napcat\napcat.bat`（顶层）/ `napcat\napcat\launcher.bat`
- 本机已装 QQ NT：`<QQ安装目录>`（启动器从注册表能找到，装到非系统盘）
- OneBot 反向 WS 配置模板：`config\napcat-onebot11-template.json`（见下）

**运行**：双击 `napcat\napcat.bat`（或在其目录开终端运行）。首次启动会拉起 QQ 登录窗。

**扫码登录（关键，只能你来）**：

- 用**小号**，**备用机**扫码（小号扫码会把该号手机 QQ 顶掉线；别用主号、别用刚注册的号）
- 登录成功后 NapCat 会自动连出反向 WS 到我们的 `127.0.0.1:3001`

**配置 OneBot 11 反向 WS**（两种方式任选，推荐先试 WebUI）：

- **WebUI**：启动后浏览器开 `http://127.0.0.1:6099` → OneBot 11 配置 → 新增**反向 WebSocket 客户端**：URL `ws://127.0.0.1:3001`、消息格式 array、Token 留空
- **配置文件**：登录后 NapCat 会生成 `napcat\napcat\config\onebot11_<你的QQ号>.json`，把 `config\napcat-onebot11-template.json` 的内容合并进去（websocketClients 数组）

**Token 现状**：项目当前**没有 .env**（创建被安全策略拦截，需你自行 `copy .env.example .env`）→ 服务端 token 默认为空 → NapCat 侧 Token 也留空即可；等你建了 .env 并设了 `ONEBOT_TOKEN`，两边改成同一个值。

## 2. 冒烟（验收 A1）

```bash
.venv\Scripts\python -m seu_alert.smoke --seconds 300     # 5 分钟观察
.venv\Scripts\python -m seu_alert.smoke --forever         # 持续跑，Ctrl-C 退出
```

**通过的判据**：控制台逐条打印群消息（含群名/发送者/延迟秒数），`data/logs/smoke-*.jsonl` 有原始事件。

**拿到群号**：冒烟日志里每条事件的 `group_id`/`group_name`——把它们填进 `config/groups.yml`（P3 画像用；P1 预筛先用通用词）。

## 3. 排障

| 现象 | 原因 / 处理 |
|---|---|
| 冒烟一直"连接 0 次" | NapCat 没连出来：① 反向 WS 配置的 URL/端口不对（我们是服务端，NapCat 来连）；② token 两边不一致；③ 冒烟没先启动（顺序：先起冒烟，再配/重启 NapCat） |
| 连上但立刻断 | token 不匹配（服务端回 4001 关闭）；核对 `.env` 与 NapCat 配置 |
| 端口 3001 被占用 | `netstat -ano \| findstr :3001` 找到占用进程；或改 `.env` 的 `ONEBOT_REVERSE_PORT`（两边同步） |
| 扫码后反复掉线 | 风控/互挤：换备用机、老号； NapCat 日志里看登录态 |
| 中文乱码 | `set PYTHONIOENCODING=utf-8` 后再运行 |
| 事件收得到但没有群消息 | 只解析 `message_type=group` 的事件；私聊/通知按设计忽略（见 onebot.py） |

## 4. P1 主管道（冒烟通过后）

```bash
.venv\Scripts\python -m seu_alert.main --seconds 300     # 5 分钟观察
.venv\Scripts\python -m seu_alert.main --forever         # 持续跑
```

**会发生什么**：

- 群消息 → 预筛链（发送者过滤[默认关] → 去重 → 关键词）→ 假分类器 → 订阅匹配 → **写文件**
- 每条推送落到 `data/outbox/<用户QQ>/<时间戳>_<类别>_<事件号>.txt`；低紧急度进 `digest-<日期>.txt`
- 同一条通知在多个群出现只分类一次（fan-in），只给新命中群的用户补文件
- 私聊 bot 可下命令：`/sub 群 <群名|all> 类别 <活动 通知 …>`、`/sub list`、`/unsub`、`/mute 23:00-07:00`、`/digest on|off`；回复"不感兴趣"记录负反馈

**检查点**：往测试群贴一条含"作业/截止"的通知 → 30 秒内 `data/outbox/<你的QQ>/` 出现 txt；灌水群不应产生任何新文件（验收 A3/A5）。

**当前订阅用户**：编辑 `config/subscriptions.yml`（真实文件不入库，首次运行自动从 `config/subscriptions.yml.example` 生成）或让用户私聊发 `/sub`（双通道同一份数据，ADR-018）。

## 5. web 采集源（教务处直采 / SEU-Monitor / SEUdaily，ADR-022/029）

各源在 `config/web-sources.yml` 配好，`python -m seu_alert.main` 启动时自动开始轮询（首次全量 backfill，之后按各自的 `interval` 增量）。`enabled: false` 的源不参与轮询。

- **教务处六栏目直采**（ADR-029，已就绪）：`kind: jwc`，配置 `config/jwc.yml`，直接抓 `jwc.seu.edu.cn` 六个栏目（最新动态/教务信息/学籍管理/实践教学/国际交流/文化素质教育），群 = `web-jwc`。**自包含，不需要任何外部程序**。
- **SEUdaily 网页库**（已就绪）：`seu-projects-test/SEUdaily/.seudaily/web-files` 里已有的通知会自动流入（已验证：免试公示通知 → Digest 文件）。库会随你使用 SEUdaily 增长，新增自动接入。
- **SEU-Monitor 归档库**（**已启用，Windows 原生**）：`kind: seu_monitor`，`web-sources.yml` 里 `enabled: true`。它消费 `store/web/教务处/<栏目>/<标题--ID>/` 下的 `meta.json` + `text.md`。本项目自带生成器，**不需要 Go / WSL**：

  ```powershell
  # Windows 直接生成一轮归档（抓教务处六栏目 → 写 store/web/教务处/…）
  .venv\Scripts\python -m seu_alert.tools.seu_archive --once
  # 可选参数：--root <归档目录> --config config/jwc.yml --max-articles 15
  ```

  生成后重启后台或点「立即扫描」，`seu-monitor` 源即把归档读入管线；与 `jwc` 直采内容相同，会自动去重合并（一条 item、多个来源群）。
- **人文讲座·网站渠道**（新增）：`kind: jwc` + `config/lecture-site.yml`，抓「文化素质教育」「六朝松大师讲堂」两个栏目，群 = `web-lecture`。与预约系统、公众号共用同一讲座频道。
- **教务处多源重叠**：直采、SEUdaily、SEU-Monitor（若启用）都会覆盖 jwc 站，重复通知由内容去重自动合并（一条 item、多个来源群）。

## 6. 投稿提取栈与本地投稿 CLI（ADR-023）

```bash
# 文字投稿
.venv\Scripts\python -m seu_alert.submit --text "高等数学作业 11月15日截止" --course 马原 --user 100001
# 图片投稿（走 OCR/视觉层；.env 配了才生效，没配自动降级为原文+low_conf）
.venv\Scripts\python -m seu_alert.submit --image shots\note.png --course 高等数学
```

- 层顺序 `SUBMIT_EXTRACT_CHAIN`（默认 `vision,big,small`）：OCR 专用协议（`OCR_PROVIDER=http|xunfei`，如讯飞）→ 视觉模型（`VISION_*`，Chat Completion 看图）→ 大模型（`BIG_*`，可选层）→ 小模型（`SMALL_*`，备用层；neohorse-1-9b 已强制禁思考参数）
- **JEV 分类树只管分类**（P2 接入）；投稿提取只负责"图→文、口语→规范文本"
- 每次投稿在 `submissions` 表留档（提取链、结果、low_conf）；分类后 course/deadline 等 hints 合并进 item

### AI 审核监控排障

配置页的每个区块均可独立折叠，首次访问默认全部收起；展开/收起状态保存在当前浏览器的
`localStorage` 中，刷新网页、重启后台或关闭服务后仍会恢复。需要清理时清除该站点数据即可。
「全部展开 / 全部收起」也会更新并记住所有区块状态。

- 「AI 语义审核」活动任务期间每 400ms 刷新，空闲 4s；左下显示最后更新时间。
- 健康区出现黄色或红色提示时，先看「原因」和「如何修复」，可用「定位到该层」或「打开模型配置」直接处理。
- 「部分失败」会说明失败/成功条数、是否仅预览，并保留首条具体错误；「无待审条目」与「已取消」也会解释为什么没有正常完成。
- 样本纠偏在点击行内展开；主类切换只联动该行次类，取消或提交不会跳到页面底部。

- 前端接入后：公众号消息/私聊转发 → 调 `SubmissionIntake.submit()`（同一入口，HTTP 封装后续加）

## 7. 分发出口与临期提醒（ADR-023）

- `DELIVER_MODE` 逗号组合：`file`（测试期留档 outbox/）、`pushplus`（微信强推）、`qq`（内部测试）。例：`DELIVER_MODE=file,pushplus`
- PushPlus：全局 token 填 `PUSHPLUS_TOKEN`；每用户 token 由用户绑定后写 `users` 表（`/bind_pushplus <token>` 或前端接口），无 token 的用户自动落到 file 留档
- 临期提醒：`REMINDER_OFFSETS=24,3`（截止前 24h/3h 两轮，可加小数档位）；L5 分发时自动排程，调度器每分钟扫描 `reminders` 表触发，走同一 deliver 出口
- 核验双按钮：用户回复 `/confirm`（+1确认，3 人标已核验）或 `/report <内容>`（报错转人工）；数据落 `votes` 表

## 8. P2 预告（真实群验证后）

JEV 分类树替换假分类器（`CLASSIFIER=tree`）：连通性测试先行（禁思考参数）→ JEV 客户端（队列/退避/缓存）→ L4 小模型提取 → 金标准 harness 校准。

## 9. 全院系采集与劳动教育（ADR-024）

- **33 个学院**：`config/colleges.yml`（官网院系设置页自动发现）；`seu-colleges` 源 30 分钟一轮，首次全量 backfill。学院缺 4 个（chem/math/futuretech/bme 首页未发现列表页），发现后往 colleges.yml 加一条即可。订阅：`/sub 群 建筑学院 类别 通知 讲座`
- **劳动教育**：`labor` 源 5 分钟一轮。会话二选一——`.env` 填 `LABOR_USERNAME/LABOR_PASSWORD`（CAS 自动登录，需短信/验证码时跳过本轮并告警）或 `LABOR_COOKIES`（浏览器导出的 cookie JSON）。筛选（校区白名单/类别黑名单）在 `config/labor.yml`
- 非校内网时劳动教育源会连续失败——只记日志不拖垮管道；回校内网自动恢复

## 10. 人文讲座三渠道 · 公众号监控（ADR-025/031）

人文讲座现在有**三个来源**，都归到 `web-lecture` 群，订阅一次即可全收：

- **预约系统**（`seu-lectures`，15 分钟一轮）：移植 seu-lecture-cli 的监控能力（**不预约不抢票**）。会话：`.env` 填 `SEU_LECTURE_USERNAME/PASSWORD`（CAS，需短信时跳过并告警）或 `SEU_LECTURE_COOKIES`。讲座（含预约开放时间、余量）→ `web-lecture`
- **学校网站**（`lecture-site`，复用 jwc 直采，**无需登录**）：抓「文化素质教育」`jwc.seu.edu.cn/cbxx` 与「六朝松大师讲堂」`jwc.seu.edu.cn/lcsdjt` 两个栏目 → `web-lecture`
- **公众号**（`wechat-mp`，30 分钟一轮，免登录）：默认监控「东南大学文化素质教育中心」，`config/wechat-mp.yml` 里 `group_id: web-lecture` 把讲座并入同一频道；加账号 = 加一条 accounts。链路：搜狗搜索 → mp 公开正文 → **大/小模型代读**（题目/时间/**校区+教室**/报名途径）。模型判非讲座自动忽略；模型未配置时降级原文入库。搜狗要验证码时跳过本轮

订阅示例：`/sub 群 人文讲座 类别 讲座`。三个源共用同一分类树与 deliver 出口；临期提醒对带 deadline 的 item 自动生效。

## 11. 打包便携版（ADR-026，Windows）

Windows 构建源码在 [win/](../win/)；产物仍输出到项目根 `dist/`。

```bash
# 一次性：venv 里装 pyinstaller（脚本也会自动装）
.venv\Scripts\python -m pip install pyinstaller
# 构建（约 6-10 分钟）
pwsh -NoProfile -ExecutionPolicy Bypass -File win/build_portable.ps1
```

产物 `dist/seu_alert-portable-win/`：`seu_alert.exe`（双击即跑，自带 Python 运行时）+
`_internal/` + `config/` + `.env.example` + `使用说明.md` + `WIN-README.md`；另产出
`dist/seu_alert-portable-win.zip` 供分发。数据/配置在 **exe 同级目录**
（`data/`、`.env`、`logs/`），不写 %APPDATA%、不写系统目录——整个文件夹拷走即用。

**签名**：本地构建默认对 EXE、`启动.ps1` 与 `安装证书.ps1` 做 Authenticode 签名并验证。
证书存于当前用户证书存储，不导出私钥。首次构建前运行
`powershell -ExecutionPolicy Bypass -File win\sign_portable.ps1 -CreateCertificate`。
接收者按 `使用说明.md` 安装随包证书；自签名只能显示发布者与验证完整性，**不能保证
SmartScreen 放行**，正式对外分发建议换商业证书和时间戳。CI 未配置证书时显式 `-SkipSigning`。

注意：`src/seu_alert/store/schema.sql` 是非 .py 数据文件，构建脚本已用 `--add-data`
（绝对路径，PyInstaller 会把相对路径解析到 spec 目录）打入；以后新增非 .py 资源
要同步改 `win/build_portable.ps1`。后台管理入口：`python -m seu_alert.admin`
或便携版 exe；主管道（含 QQ 内部通道）仍是 `python -m seu_alert.main`。

## 12. 配置页操作

- 配置页所有区块首次访问默认折叠，可用「全部展开 / 全部收起」批量切换。
- 每个区块的折叠状态保存在当前浏览器本地，刷新网页、关闭或重启后台后都会恢复；清除站点数据可重置。
- 「JEV 分类树」中可「＋ 添加主类别」，并为其配置次类别、分支和提取字段。总数最多 16 类，主类 ID 保存后只读，避免破坏历史引用。
- 新增主类会自动加入群画像、角色先验、学院白名单、规则分类与订阅的候选项；保存后自动热重启并同步模型提示词。

## 13. 打包 Linux 服务器版（ADR-028）

Linux 构建源码在 [linux/](../linux/)（WSL / Linux 上执行）：

```bash
bash linux/build_server.sh
```

产物 `dist/seu_alert-portable-server/`：无头二进制 `seu_alert-server`（不开浏览器，绑
`0.0.0.0:8000`，可用 `ADMIN_HOST`/`ADMIN_PORT` 覆盖）+ `_internal/` + `config/` +
`.env.example` + `seu_alert-server.service`（systemd unit）+ `LINUX-README.md`；
另产出 `dist/seu_alert-portable-server.tar.gz` 供分发。部署见 [linux/README.md](../linux/README.md)。

## 13. CI 自动构建与分发（ADR-028）

[.github/workflows/build.yml](../.github/workflows/build.yml)（GitHub Actions）：

| 触发 | 行为 |
|---|---|
| `push` / `pull_request` | 单元测试 → 构建 Windows 便携版 + Linux 服务器版 → 上传 artifact |
| 打 tag `v*` | 额外创建 GitHub Release，上传 `seu_alert-portable-win.zip` 与 `seu_alert-portable-server.tar.gz` |
| `workflow_dispatch` | 可勾选「创建 Release」手动发布 |

工作流使用 `windows-latest` / `ubuntu-latest` runner，`setup-python` 3.13 + `pip install
-r requirements.txt pyinstaller`，构建脚本自动回退到 runner 的 `python`/`python3`
（本地优先用项目内 `.venv`）。
