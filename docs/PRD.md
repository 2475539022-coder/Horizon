# AI Intelligence Assistant｜AI 情报助手 MVP PRD（Codex 开发版）

> 版本：V2.0（3 天可演示 Demo）  
> 日期：2026-07-25  
> 产品负责人：杨倩倩  
> 文档用途：作为 Codex 的开发上下文、任务拆解、测试标准和验收依据  
> 核心底座：Horizon + we-mp-rss + n8n + 飞书多维表格 + Langfuse

---

## 0. Codex 使用说明

### 0.1 开发目标

在现有开源项目基础上完成一个**单用户、可演示、可重复运行**的飞书 AI 情报助手 Demo，跑通：

```text
用户选择 3～5 个重点信息源
→ 自动发现新内容 / 手动发送临时链接
→ AI 筛选与结构化整理
→ 写入飞书多维表格
→ 每累计 5 条触发集中阅读提醒
→ 手动生成一次周报
→ 用 20 条样本完成 Prompt V1/V2 对比
```

### 0.2 Codex 执行原则

1. **先读后改**：先阅读 Horizon 的 `README_zh.md`、`docs/configuration.md`、`src/models.py`、`src/orchestrator.py`、`src/services/webhook.py`，再提交改动。
2. **优先扩展，不重写底座**：保留 Horizon 原有 RSS 抓取、URL 去重、AI 分析和 Webhook 机制，只新增本项目需要的数据字段与 n8n 输出适配。
3. **按 Task 顺序提交**：每完成一个 Task，先运行测试并给出改动文件、运行命令、测试结果，再进入下一个 Task。
4. **不擅自扩展范围**：不得新增独立前端、RAG、向量数据库、多用户权限、浏览器插件或自动读取微信关注列表。
5. **密钥不入库**：所有 API Key、飞书 App Secret、Webhook URL 只通过环境变量注入。
6. **所有外部写操作可幂等重试**：相同 URL、相同 `source_item_id` 或相同飞书事件不得重复入库、重复提醒。
7. **输出必须可演示**：最终仓库必须包含 README、环境变量模板、n8n 工作流 JSON、测试样本、Demo 操作脚本和已知限制。

### 0.3 完成定义（Definition of Done）

同时满足以下条件才视为完成：

- 至少 2 个真实 RSS 源可被 Horizon 正常读取，其中至少 1 个可替换为 we-mp-rss 生成的公众号 Feed；
- 自动入口与飞书手动链接入口均可生成统一知识条目；
- 知识条目成功写入飞书多维表格；
- 相同 URL 不重复写入；
- 第 5 条合格内容写入后自动生成阅读批次并推送飞书；
- 同一批内容不会重复触发；
- 可手动生成最近 7 天情报周报；
- 完成 20 条固定样本的 Prompt V1/V2 对比；
- 核心单元测试通过，README 可指导他人复现。

---

## 1. 产品概述

### 1.1 产品名称

**AI Intelligence Assistant｜AI 情报助手**

### 1.2 一句话定位

面向需要持续跟踪 AI 行业动态的产品从业者，允许用户自定义选择 3～5 个重点公众号或 RSS 信息源，通过 AI 自动筛选、结构化整理和飞书知识沉淀，并以“每累计 5 条触发集中阅读、每周触发阶段复盘”的机制推动资讯从收藏走向消费。

### 1.3 核心用户

MVP 仅面向单个个人用户：

- AI 产品经理、AI 产品实习生或 AI 方向求职者；
- 日常关注大模型、Agent、RAG、AI 产品案例；
- 已使用飞书作为资料整理或工作平台；
- 有 3～5 个长期关注的重点信息源；
- 希望减少逐个平台检查、筛选、复制和手动整理的时间。

### 1.4 核心问题

当前行为链路：

```text
关注大量公众号和网站
→ 零散浏览与收藏
→ 内容分散、重复、缺少摘要
→ 收藏列表持续增长
→ 很少再次打开
→ 难以沉淀为产品观点
```

目标行为链路：

```text
主动控制少量高质量信息源
→ 系统自动发现与整理
→ 统一沉淀到飞书
→ 达到适合集中消费的数量后提醒
→ 每周完成趋势与观点复盘
```

### 1.5 产品闭环

```text
发现（Horizon / we-mp-rss / 手动链接）
→ 整理（去重、筛选、摘要、分类、标签、优先级、产品启发）
→ 沉淀（飞书多维表格）
→ 阅读（每 5 条触发批次提醒）
→ 复盘（周报）
→ 优化（Langfuse Prompt V1/V2 与 Bad Case）
```

---

## 2. 开源组件定位与职责边界

### 2.1 Horizon：自动采集与 AI 分析底座

Horizon 负责：

- RSS 信息源配置和定时运行；
- 新内容抓取；
- 跨来源 URL 去重；
- 内容分析与摘要；
- 输出标准化内容对象；
- 将合格内容 POST 到 n8n 自动入库 Webhook；
- 保留原有摘要和 Webhook 能力作为调试与降级能力。

本项目对 Horizon 的改造范围：

- 扩展 AI 输出字段：`is_relevant`、`category`、`priority`、`product_insight`、`prompt_version`；
- 新增 `N8NItemSink`，将每条合格内容发送给 n8n；
- 新增项目 Prompt 文件和结构化输出校验；
- 增加对应单元测试。

**不改造** Horizon 的多源架构、存储架构和主要调度方式。

### 2.2 we-mp-rss：公众号 RSS 适配器

we-mp-rss 只负责：

- 用户主动选择的公众号授权与订阅；
- 获取公众号更新；
- 输出 RSS Feed；
- 向 Horizon 提供与普通 RSS 一致的 Feed 地址。

MVP 不要求 Horizon 感知公众号细节。对 Horizon 而言，we-mp-rss 只是一条 RSS URL。

约束：

- 仅接入用户选定的 3～5 个来源，不读取用户全部关注列表；
- 不承诺支持任意公众号；
- 不自行绕过微信风控、验证码、登录态或内容权限；
- 授权失效时记录为数据源异常，不伪造“无更新”。

### 2.3 n8n：飞书编排与触发机制

n8n 负责：

- 接收 Horizon 自动采集后的标准化条目；
- 接收飞书机器人中的手动网页链接或文本；
- 手动入口的正文提取与 LLM 分析；
- 调用飞书多维表格 API 完成查询、写入和更新；
- URL 精确去重；
- 统计“未提醒”内容数量；
- 每累计 5 条生成一个阅读批次并推送飞书；
- 手动或定时生成周报；
- 基础失败重试和错误通知。

n8n 是**工作流胶水层**，不是独立产品前端，也不承担复杂业务数据库。

### 2.4 Reading Block：触发机制参考

本项目不直接复制 `reading-block-lark` 代码，只参考其产品机制：

```text
内容持续积累
→ 达到数量阈值
→ 形成一个集中消费批次
→ 提醒用户采取阅读行动
```

MVP 只实现：

- 每 5 条触发一次集中阅读提醒；
- 同一条内容只属于一个提醒批次；
- 批次推送后重新累计。

暂不实现：

- 自动查找飞书日历空闲时间；
- 创建 30 分钟阅读日程；
- 阅读结束后完成检查；
- 未完成内容滚入下一批。

### 2.5 Langfuse：Prompt 评测与可观测层

Langfuse 负责：

- 保存 Prompt V1 和 V2；
- 标记 `prompt_version`；
- 记录核心 LLM 输入、输出、时延和 Token；
- 管理或关联 20 条固定测试样本；
- 对比 V1/V2 指标；
- 保存 Bad Case，支持后续回归测试。

若三天内 Langfuse SDK 接入受阻，可使用表格或 JSONL 完成相同的 V1/V2 对比，但代码中必须保留 `prompt_version` 与可替换的 Trace 接口。

---

## 3. MVP 范围

### 3.1 P0：三天内必须实现

| 编号 | 功能 | 验收结果 |
|---|---|---|
| P0-01 | 配置 3～5 个白名单来源 | 在 Horizon 配置文件中可启停；至少 2 个真实来源跑通 |
| P0-02 | we-mp-rss 公众号适配 | 至少配置 1 个公众号 Feed，或提供可复现的授权接入步骤 |
| P0-03 | Horizon 自动采集 | 新文章可被抓取、分析并发送至 n8n |
| P0-04 | 飞书手动链接收纳 | 用户向飞书机器人发送公开链接后可自动处理 |
| P0-05 | AI 结构化输出 | 生成摘要、分类、标签、优先级和产品启发 |
| P0-06 | URL 精确去重 | 相同标准化 URL 不重复入库 |
| P0-07 | 飞书多维表格入库 | 自动与手动入口均写入同一张知识表 |
| P0-08 | 5 条批次阅读触发 | 第 5 条有效内容写入后生成阅读提醒并标记批次 |
| P0-09 | 阅读批次防重 | 已提醒内容不再次参与触发 |
| P0-10 | 手动周报 | 可对最近 7 天条目生成并发送一次周报 |
| P0-11 | Prompt V1/V2 评测 | 20 条样本完成指标对比与 Bad Case 说明 |
| P0-12 | 基础日志和错误处理 | 每次处理可定位 request_id、来源和失败环节 |

### 3.2 P1：Demo 完成后再做

- 飞书多维表格中的信息源配置自动同步到 Horizon；
- 用户在飞书卡片中新增、暂停、删除信息源；
- 自动创建飞书日历阅读时间块；
- 阅读结束后的“已完成 / 未完成”反馈；
- 未完成条目滚入下一批；
- 标题相似度或语义去重；
- 高优先级单篇即时提醒；
- 月报、主题专题总结；
- 多用户与个性化阈值。

### 3.3 明确不做

- 自动读取用户全部微信关注公众号；
- 输入任意公众号名称后自动稳定订阅；
- 自动同步微信、小红书、YouTube 收藏夹；
- 登录态、付费墙、私域或非公开内容抓取；
- 独立 Web 前端；
- 浏览器插件；
- RAG、向量数据库、知识图谱；
- 多智能体协作；
- 多租户、组织权限和生产级高并发。

---

## 4. 系统架构

### 4.1 总体架构

```text
                   ┌────────────────────────┐
                   │ 用户选择的 3～5 个来源 │
                   └───────────┬────────────┘
                               │
          ┌────────────────────┴───────────────────┐
          │                                        │
┌─────────▼─────────┐                    ┌─────────▼─────────┐
│ 普通 RSS / Blog   │                    │ we-mp-rss        │
│ GitHub Release 等 │                    │ 公众号 → RSS     │
└─────────┬─────────┘                    └─────────┬─────────┘
          └────────────────────┬───────────────────┘
                               ▼
                    ┌─────────────────────┐
                    │ Horizon             │
                    │ 抓取 / 去重 / AI分析│
                    └──────────┬──────────┘
                               │ 标准化条目 POST
                               ▼
                    ┌─────────────────────┐
                    │ n8n 自动入库流程    │
                    └──────────┬──────────┘
                               │
              ┌────────────────┴────────────────┐
              │                                 │
              ▼                                 ▼
┌────────────────────────┐          ┌────────────────────────┐
│ 飞书多维表格知识库     │          │ 5 条阅读批次触发       │
└────────────────────────┘          └───────────┬────────────┘
                                                ▼
                                      ┌──────────────────────┐
                                      │ 飞书机器人阅读提醒   │
                                      └──────────────────────┘

飞书用户手动发送链接
        ↓
n8n 飞书事件工作流
        ↓
正文提取 + LLM 结构化
        ↓
复用同一套入库与批次触发逻辑

Langfuse 横向记录 Horizon 与 n8n 的核心 LLM 调用和 Prompt 版本。
```

### 4.2 运行方式

- Horizon：Python 3.11+，通过 CLI、Cron、GitHub Actions 或容器定时运行；Demo 推荐每 2 小时运行一次，演示时支持手动执行。
- we-mp-rss：Docker 容器，默认端口按部署配置；只提供被选公众号的 RSS。
- n8n：自托管或云端实例；导入 3 个工作流 JSON。
- 飞书：企业自建应用机器人 + 多维表格。
- Langfuse：Cloud 或自托管；Demo 推荐 Cloud。

### 4.3 关键设计决策

1. **取消每篇文章即时推送**，避免普通 RSS 机器人式打扰。
2. **所有自动和手动条目统一进入飞书知识表**，再判断是否触发阅读批次。
3. **Horizon 原生飞书日报推送默认关闭**；仅保留失败告警或冒烟测试。
4. **每 5 条提醒是主触发机制**，周报是阶段复盘机制。
5. **三天版采用配置级自定义**：用户选择 3～5 个来源后，由部署配置写入 Horizon；运行中自助增删来源进入 P1。

---

## 5. 核心业务流程

### 5.1 自动信息采集流程

```text
Horizon 定时启动
→ 读取 enabled=true 的 3～5 个 RSS 源
→ 获取时间窗口内的新条目
→ 规范化 URL 并去重
→ 抓取正文或使用 Feed 正文/摘要
→ 调用内容分析 Prompt
→ is_relevant=false：不写入知识表，保留日志/Trace
→ is_relevant=true：构造 IntelligenceItem
→ POST 到 n8n /webhook/horizon-item
→ n8n 再次执行 URL 幂等检查
→ 写入飞书多维表格
→ 检查未提醒条目数量
→ 达到 5 条时创建阅读批次并推送
```

### 5.2 飞书手动链接流程

```text
用户在飞书私聊机器人发送公开网页链接
→ 飞书事件订阅回调到 n8n Webhook
→ 校验 URL verification challenge 或消息事件
→ 仅处理文本消息
→ 从文本中提取第一个 http/https URL
→ 查询飞书知识表是否已存在
→ 已存在：回复“已收录”，流程结束
→ 未存在：HTTP 获取网页
→ 提取标题和正文
→ 调用与 Horizon 语义一致的结构化 Prompt
→ is_relevant=false：回复“不符合当前关注范围，未入库”
→ is_relevant=true：写入飞书知识表
→ 检查是否达到 5 条阈值
→ 回复本条收录结果
```

MVP 允许用户直接发送一段文本，但不是强制验收项；优先保证公开网页 URL。

### 5.3 五条阅读批次触发流程

触发候选条件：

- `processing_status = success`；
- `reminder_status = pending`；
- `read_status = unread`；
- `is_relevant = true`；
- 尚未分配 `batch_id`。

触发规则：

```text
每次成功入库后 + 每小时补偿检查
→ 查询候选条目，按 captured_at 升序
→ count < 5：结束
→ count ≥ 5：取最早 5 条
→ 生成 batch_id
→ 生成飞书集中阅读卡片
→ 推送成功后，批量更新 5 条记录：
   reminder_status = sent
   batch_id = 当前批次
   reminded_at = 当前时间
→ 剩余条目继续等待下一批
```

冷却规则：

- Demo 默认 `BATCH_COOLDOWN_HOURS=0`，便于连续演示；
- 生产建议为 24 小时；
- 若开启冷却，达到 5 条但未到冷却时间时只入库，不推送，由补偿检查在冷却结束后触发。

### 5.4 周报流程

```text
手动执行 n8n Weekly Report 工作流
→ 查询最近 7 天 processing_status=success 的内容
→ 统计新增量和分类分布
→ 选择高优先级内容，最多 5 条
→ 调用周报 Prompt
→ 输出：本周概览、重点内容、主题趋势、可复用产品启发
→ 发送飞书卡片
```

MVP 手动触发即可；定时周日发送属于可配置但非强制验收。

---

## 6. AI 能力设计

### 6.1 固定分类

`category` 只能从以下四类中选择：

1. `model_updates`：大模型发布、能力更新、模型评测、推理与多模态进展；
2. `agent_devtools`：Agent 平台、Coding Agent、工具调用、工作流、开发者工具；
3. `rag_knowledge`：RAG、知识库、检索、Embedding、重排、知识管理；
4. `ai_product_cases`：AI 产品设计、商业化、用户体验、行业案例和产品拆解。

### 6.2 结构化输出 Schema

```json
{
  "is_relevant": true,
  "title": "内容标题",
  "summary": "80～150 字，忠实覆盖核心信息",
  "category": "agent_devtools",
  "tags": ["Coding Agent", "Tool Calling"],
  "priority": "high",
  "product_insight": "说明可复用的产品机制、功能设计或评测思路",
  "rejection_reason": null,
  "prompt_version": "content-analysis-v2"
}
```

约束：

- `tags` 为 1～3 个短标签；
- `priority` 仅允许 `high`、`medium`、`low`；
- `product_insight` 必须具体，不允许只输出“值得关注”“有助于了解趋势”；
- 不得编造原文中不存在的事实、数据和结论；
- `is_relevant=false` 时必须填写 `rejection_reason`；
- 输出必须为单个 JSON 对象，不包含 Markdown 代码块或额外解释。

### 6.3 相关性标准

判断为相关需至少满足一项：

- 直接涉及四个固定分类；
- 可转化为 AI 产品功能、交互、工作流、评测或商业化启发；
- 对当前 AI 产品求职、项目设计或行业判断具有明确参考价值。

以下内容默认不相关：

- 仅为泛科技娱乐、营销软文或无实质信息的转载；
- 与 AI 产品、模型、Agent、RAG 无直接关系；
- 内容过短且无法判断核心信息；
- 仅包含导航、登录提示、广告或无法解析的正文。

### 6.4 优先级标准

- `high`：重要模型或产品发布；对当前项目可直接复用；具有明显行业变化；内容具体且可信；
- `medium`：有学习价值和局部启发，但时效性或影响范围一般；
- `low`：相关但信息增量有限，适合归档而非优先阅读。

优先级不直接触发单篇推送，只用于批次排序和周报选材。

### 6.5 Prompt 版本

#### V1：基础版本

- 给出任务描述；
- 要求生成摘要、分类、标签、优先级和产品启发；
- 只做基础 JSON 要求。

#### V2：优化版本

在 V1 基础上增加：

- 固定枚举和分类边界；
- 字段长度与数量约束；
- `is_relevant` 与拒绝原因；
- 两至四个 Few-shot 边界案例；
- 忠实度和禁止编造要求；
- 产品启发的具体性 Rubric；
- JSON Schema 校验失败后的单次修复 Prompt。

### 6.6 周报输出 Schema

```json
{
  "period": "2026-07-20~2026-07-26",
  "overview": "本周共收录 X 条，主要集中在……",
  "top_items": [
    {
      "title": "标题",
      "reason": "为什么值得优先阅读",
      "url": "https://..."
    }
  ],
  "theme_trends": ["趋势1", "趋势2"],
  "product_takeaways": ["可复用启发1", "可复用启发2"]
}
```

---

## 7. 数据模型

### 7.1 Horizon `ContentItem` 扩展字段

在不破坏原有字段的前提下增加可选字段：

```python
is_relevant: bool | None = None
ai_category: str | None = None
ai_priority: str | None = None
ai_product_insight: str | None = None
prompt_version: str | None = None
```

已有字段继续复用：

- `id`
- `source_type`
- `title`
- `url`
- `content`
- `author`
- `published_at`
- `fetched_at`
- `ai_score`
- `ai_reason`
- `ai_summary`
- `ai_tags`

### 7.2 Horizon → n8n 标准请求

`POST N8N_HORIZON_ITEM_WEBHOOK_URL`

```json
{
  "event_id": "horizon:rss:source-native-id",
  "input_mode": "auto",
  "source": {
    "type": "rss",
    "name": "OpenAI Blog",
    "native_id": "source-native-id"
  },
  "content": {
    "title": "Example title",
    "url": "https://example.com/article",
    "author": "Author",
    "published_at": "2026-07-25T05:00:00Z",
    "captured_at": "2026-07-25T06:00:00Z"
  },
  "analysis": {
    "is_relevant": true,
    "summary": "...",
    "category": "agent_devtools",
    "tags": ["Agent"],
    "priority": "high",
    "product_insight": "...",
    "prompt_version": "content-analysis-v2"
  }
}
```

要求：

- 请求超时 15 秒；
- 网络失败重试 2 次，指数退避；
- Header 携带 `X-Webhook-Secret`；
- n8n 必须校验 Secret；
- n8n 返回 2xx 后视为接收成功；
- `event_id` 和标准化 URL 均作为幂等键。

### 7.3 飞书多维表格：`AI 情报知识库`

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| 标题 | 单行文本 | 是 | 原始或 AI 修正标题 |
| 原始链接 | URL | 是 | 标准化 URL，主去重键 |
| 来源名称 | 单行文本 | 是 | 公众号、博客或手动收纳 |
| 来源类型 | 单选 | 是 | RSS / 公众号RSS / 手动链接 |
| 输入方式 | 单选 | 是 | auto / manual |
| 发布时间 | 日期时间 | 否 | 原内容发布时间 |
| 收录时间 | 日期时间 | 是 | 系统写入时间 |
| 摘要 | 多行文本 | 是 | 80～150 字 |
| 分类 | 单选 | 是 | 四个固定分类 |
| 标签 | 多选 | 是 | 1～3 个 |
| 优先级 | 单选 | 是 | high / medium / low |
| 产品启发 | 多行文本 | 是 | 可复用设计或评测启发 |
| 阅读状态 | 单选 | 是 | unread / read，默认 unread |
| 提醒状态 | 单选 | 是 | pending / sent，默认 pending |
| 阅读批次 | 单行文本 | 否 | 例如 `batch_20260725_001` |
| 提醒时间 | 日期时间 | 否 | 批次推送成功时间 |
| Prompt 版本 | 单行文本 | 是 | content-analysis-v1/v2 |
| 来源条目ID | 单行文本 | 否 | Horizon event_id |
| 处理状态 | 单选 | 是 | success / failed |
| 错误信息 | 多行文本 | 否 | 失败原因 |

### 7.4 URL 标准化规则

用于 Horizon 与 n8n 的精确去重：

- scheme 和 host 转小写；
- 删除 URL fragment；
- 删除尾部 `/`，根路径除外；
- 删除 `utm_*`、`gclid`、`fbclid` 等跟踪参数；
- 默认端口 80/443 移除；
- 保留可能影响正文的其他 query 参数；
- 不做短链展开和语义相似度判断。

---

## 8. n8n 工作流规格

### 8.1 WF-01：`horizon_auto_ingest`

**触发器：** Webhook `POST /horizon-item`

节点顺序：

1. `Webhook - Horizon Item`
2. `Validate Secret`
3. `Validate Payload`
4. `Normalize URL`
5. `Get Feishu Tenant Token`
6. `Search Bitable By URL/Event ID`
7. `IF Duplicate`
8. `Create Bitable Record`
9. `Execute Sub-workflow - Batch Trigger Check`
10. `Respond 200`

输出：

- 新增成功：`{"status":"created","record_id":"..."}`
- 重复：`{"status":"duplicate","record_id":"..."}`
- 校验失败：HTTP 400；
- Secret 错误：HTTP 401；
- 飞书写入失败：HTTP 502，允许 Horizon 重试。

### 8.2 WF-02：`feishu_manual_intake`

**触发器：** Webhook `POST /feishu-events`

节点顺序：

1. `Webhook - Feishu Events`
2. `IF URL Verification`：原样返回 `challenge`
3. `Validate Event Type = im.message.receive_v1`
4. `Ignore Bot/Self Message`
5. `Parse Message Content`
6. `Extract URL`
7. `Reply Processing`
8. `Normalize URL`
9. `Search Bitable By URL`
10. `IF Duplicate → Reply Existing`
11. `HTTP Fetch Article`
12. `Extract Main Text`
13. `LLM Content Analysis`
14. `Parse/Validate JSON`
15. `IF Irrelevant → Reply Not Stored`
16. `Create Bitable Record`
17. `Execute Sub-workflow - Batch Trigger Check`
18. `Reply Intake Result`

手动回复示例：

```text
已收录
分类：Agent 与开发工具
优先级：高
摘要：……
产品启发：……
```

异常回复必须明确区分：

- 已经收录；
- 无法访问网页；
- 未提取到有效正文；
- 不符合关注范围；
- 模型输出异常；
- 飞书入库失败。

### 8.3 WF-03：`reading_batch_trigger`

**触发器：** Execute Workflow；另加每小时 Schedule Trigger 作为补偿。

节点顺序：

1. `Query Pending Items`
2. `Sort By Captured At`
3. `IF Count >= BATCH_SIZE`
4. `Check Cooldown`
5. `Select First 5`
6. `Build Batch ID`
7. `Build Feishu Card`
8. `Send Feishu Message`
9. `IF Send Success`
10. `Update 5 Records To Sent`
11. `Return Batch Result`

并发要求：

- 工作流并发设置为 1；
- 推送前再次查询 5 条记录仍为 `pending`；
- 只有消息发送成功后才能更新为 `sent`；
- 更新失败时不得生成新批次，补偿工作流应可继续处理原批次。

阅读卡片建议内容：

```text
新一期 AI 情报阅读清单
已累计 5 条值得关注的内容

分类分布：Agent 2｜RAG 1｜AI 产品 2
本批优先阅读：XXX
预计阅读时间：20～30 分钟

1. 标题 A
2. 标题 B
3. 标题 C
4. 标题 D
5. 标题 E

[打开飞书知识库]
```

### 8.4 WF-04：`weekly_report`

**触发器：** Manual Trigger；可选 Schedule Trigger。

节点顺序：

1. `Get Feishu Tenant Token`
2. `Query Last 7 Days Items`
3. `Aggregate Metrics`
4. `LLM Weekly Report`
5. `Validate JSON`
6. `Build Feishu Card`
7. `Send Feishu Message`
8. `Store Report Metadata`（可选）

空数据处理：最近 7 天无内容时，不调用 LLM，直接发送“本周暂无新增情报”。

### 8.5 n8n 工作流交付物

```text
n8n/workflows/
├── horizon_auto_ingest.json
├── feishu_manual_intake.json
├── reading_batch_trigger.json
└── weekly_report.json
```

每个工作流必须：

- 使用清晰节点名；
- 不包含真实密钥；
- 使用环境变量或 Credential；
- 在 README 中列出导入和配置步骤；
- 提供一份示例输入数据。

---

## 9. 飞书配置要求

### 9.1 应用形态

创建企业自建应用并开启机器人能力。该机器人需要：

- 接收用户私聊消息；
- 主动回复用户；
- 接收事件订阅回调；
- 主动发送阅读批次与周报；
- 读写指定飞书多维表格。

### 9.2 必须配置

- App ID；
- App Secret；
- 机器人能力；
- 事件订阅回调 URL 指向 n8n `feishu-events` Webhook；
- 订阅消息接收事件；
- 多维表格 App Token 与 Table ID；
- 机器人推送目标的 `open_id` 或 `chat_id`；
- 测试企业和测试用户。

### 9.3 消息边界

MVP 仅处理：

- 用户私聊机器人；
- `message_type=text`；
- 文本中第一个公开 `http/https` URL。

不处理：

- 图片、音视频、文件；
- 群聊中的复杂 @ 解析；
- 一条消息中的多个 URL；
- 登录后才能访问的网页。

---

## 10. Langfuse 与评测方案

### 10.1 数据集

创建 `evals/dataset_v1.jsonl`，共 20 条：

- 4 类固定分类各 4 条，共 16 条；
- 2 条跨分类边界案例；
- 2 条不相关或正文无效案例。

单条格式：

```json
{
  "id": "case_001",
  "input": {
    "title": "...",
    "content": "..."
  },
  "expected": {
    "is_relevant": true,
    "category": "rag_knowledge"
  },
  "human_notes": "摘要应覆盖检索与重排，不应归为 Agent"
}
```

### 10.2 自动指标

- JSON 合法率；
- 必填字段完整率；
- 分类准确率；
- 相关性准确率；
- 标签数量合规率；
- 摘要长度合规率；
- 平均响应耗时；
- 平均 Token 消耗（可获得时）。

### 10.3 人工评分

每条内容由人工按 1～5 分评分：

- 摘要忠实度；
- 核心信息覆盖度；
- 产品启发具体性；
- 优先级合理性。

### 10.4 Demo 验收门槛

| 指标 | V2 目标 |
|---|---:|
| JSON 合法率 | ≥ 95% |
| 必填字段完整率 | 100% |
| 分类准确率 | ≥ 80% |
| 相关性准确率 | ≥ 85% |
| 摘要忠实度均分 | ≥ 4.0/5 |
| 产品启发具体性均分 | ≥ 3.5/5 |

若未达到目标，不得虚构达标结果；README 中记录实际指标和主要 Bad Case。

### 10.5 评测脚本

```text
evals/
├── dataset_v1.jsonl
├── run_eval.py
├── scoring.py
├── results_v1.csv
├── results_v2.csv
└── eval_report.md
```

`run_eval.py` 参数：

```bash
python evals/run_eval.py --prompt-version v1
python evals/run_eval.py --prompt-version v2
```

输出必须包含：

- 总体指标；
- 按分类拆分指标；
- 失败样本列表；
- V1/V2 差异；
- 3～5 个典型 Bad Case 归因。

---

## 11. 错误处理与幂等

### 11.1 错误码

| 错误码 | 含义 | 用户/系统处理 |
|---|---|---|
| `INVALID_PAYLOAD` | Horizon 或飞书事件格式错误 | 拒绝并记录日志 |
| `UNAUTHORIZED_WEBHOOK` | n8n Secret 校验失败 | 返回 401 |
| `DUPLICATE_ITEM` | URL 或 event_id 已存在 | 不重复写入 |
| `FETCH_FAILED` | 网页获取失败 | 手动入口回复失败原因 |
| `CONTENT_EMPTY` | 未提取到正文 | 不调用模型或降级用摘要 |
| `LLM_INVALID_JSON` | 模型输出无法解析 | 修复重试 1 次 |
| `LLM_FAILED` | 模型请求失败 | 记录 failed，不伪装成功 |
| `FEISHU_TOKEN_FAILED` | 飞书鉴权失败 | 重试并告警 |
| `BITABLE_WRITE_FAILED` | 多维表格写入失败 | 返回 502，允许重试 |
| `BATCH_SEND_FAILED` | 阅读卡片发送失败 | 不更新 reminder_status |
| `WEEKLY_REPORT_EMPTY` | 最近 7 天无数据 | 发送空周提示 |

### 11.2 幂等键

优先级：

1. `source_item_id/event_id`；
2. 标准化 URL；
3. 飞书事件 `event_id`；
4. n8n 执行 ID 仅用于日志，不作为业务唯一键。

### 11.3 重试策略

- Horizon → n8n：2 次，指数退避；
- 网页抓取：1 次重试；
- LLM：网络错误重试 1 次；JSON 修复重试 1 次；
- 飞书 Token：失败重新获取 1 次；
- 飞书写入和消息发送：429/5xx 重试 2 次；
- 4xx 参数错误不盲目重试。

---

## 12. 安全与隐私

- `.env`、n8n Credential、飞书 Secret 和 Langfuse Secret 不提交 Git；
- 日志不得输出完整 API Key、App Secret、Webhook URL query 参数；
- Horizon → n8n 使用共享 Secret；
- 只处理公开网页和用户主动提供的文本；
- 不保存用户微信账号密码；we-mp-rss 的授权数据由其自身目录管理；
- Demo 默认单用户，不提供外部注册；
- 飞书多维表格权限限制为测试用户或指定成员；
- 对文章只保存链接、摘要和结构化信息，是否保存全文由配置决定，默认不保存全文到飞书。

---

## 13. 推荐仓库结构

```text
ai-intelligence-assistant/
├── README.md
├── .env.example
├── data/
│   ├── config.example.json
│   └── config.local.json              # gitignored
├── prompts/
│   ├── content_analysis_v1.md
│   ├── content_analysis_v2.md
│   ├── json_repair.md
│   └── weekly_report.md
├── src/
│   ├── models.py                      # 扩展 Horizon ContentItem
│   ├── orchestrator.py                # 接入 item sink
│   ├── services/
│   │   └── n8n_item_sink.py
│   └── ...                            # Horizon 原有代码
├── n8n/
│   ├── workflows/
│   │   ├── horizon_auto_ingest.json
│   │   ├── feishu_manual_intake.json
│   │   ├── reading_batch_trigger.json
│   │   └── weekly_report.json
│   ├── fixtures/
│   │   ├── horizon_item.json
│   │   └── feishu_message_event.json
│   └── README.md
├── evals/
│   ├── dataset_v1.jsonl
│   ├── run_eval.py
│   ├── scoring.py
│   └── eval_report.md
├── tests/
│   ├── test_analysis_schema.py
│   ├── test_url_normalization.py
│   ├── test_n8n_item_sink.py
│   └── test_prompt_output.py
└── docs/
    ├── PRD.md
    ├── DEMO.md
    └── ARCHITECTURE.md
```

若直接 Fork Horizon，则保留其原始目录，仅新增 `prompts/`、`n8n/`、`evals/` 和 `docs/`，不要重新嵌套 `src/`。

---

## 14. 环境变量

```dotenv
# LLM / Horizon
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
DASHSCOPE_API_KEY=
HORIZON_CONFIG_PATH=data/config.local.json
CONTENT_ANALYSIS_PROMPT_VERSION=content-analysis-v2

# Horizon → n8n
N8N_HORIZON_ITEM_WEBHOOK_URL=
N8N_WEBHOOK_SECRET=

# Feishu App
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_APP_TOKEN=
FEISHU_TABLE_ID=
FEISHU_RECEIVE_ID=
FEISHU_RECEIVE_ID_TYPE=open_id
FEISHU_KNOWLEDGE_BASE_URL=

# Reading trigger
BATCH_SIZE=5
BATCH_COOLDOWN_HOURS=0

# Langfuse
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
LANGFUSE_ENABLED=true

# we-mp-rss
WE_MP_RSS_BASE_URL=
```

`.env.example` 中只能保留变量名和空值。

---

## 15. 测试要求

### 15.1 单元测试

必须覆盖：

- URL 规范化；
- ContentItem 扩展字段校验；
- AI JSON Schema 校验；
- n8n sink 请求体；
- n8n sink Secret Header；
- 网络失败重试；
- `is_relevant=false` 不发送入库事件；
- prompt_version 正确写入。

### 15.2 工作流测试

| 编号 | 测试场景 | 预期结果 |
|---|---|---|
| T01 | Horizon 读取 2 个 RSS 源 | 获取到条目并完成分析 |
| T02 | 自动条目首次进入 n8n | 飞书知识表新增 1 条 |
| T03 | 同一自动条目重复发送 | 返回 duplicate，不新增 |
| T04 | 手动发送有效网页 URL | 回复收录成功并新增记录 |
| T05 | 手动发送已存在 URL | 回复已收录，不新增 |
| T06 | 手动发送无正文网页 | 回复无法提取正文 |
| T07 | 连续新增第 1～4 条 | 不发送阅读批次 |
| T08 | 新增第 5 条 | 发送一次阅读批次，5 条标记 sent |
| T09 | 重跑批次检查 | 不重复发送原批次 |
| T10 | 卡片发送失败 | 5 条仍保持 pending |
| T11 | 最近 7 天有内容 | 生成并发送周报 |
| T12 | 最近 7 天无内容 | 发送“暂无新增”而不调用 LLM |
| T13 | Prompt V1/V2 各跑 20 条 | 输出两份结果和对比报告 |

### 15.3 冒烟测试命令

```bash
uv sync --extra dev --extra trafilatura
pytest -q
horizon --force-hours 168
python evals/run_eval.py --prompt-version v1
python evals/run_eval.py --prompt-version v2
```

实际 Horizon CLI 参数以当前仓库实现为准；若参数不同，在 README 中写明正确命令。

---

## 16. 三天开发计划

### Day 1：底座、自动采集与结构化输出

- Fork/克隆 Horizon，完成本地运行；
- 配置 2 个 RSS 源；
- 部署 we-mp-rss 并配置 1 个用户选定公众号 Feed；
- 扩展 ContentItem 字段；
- 实现 Prompt V1/V2 和 JSON Schema；
- 完成 Horizon → n8n Item Sink；
- 用本地 Mock Webhook 验证请求体。

**Day 1 验收：** Horizon 能抓取、分析并向 Mock/n8n 发送至少 1 条标准化内容。

### Day 2：飞书入库、手动链接与五条触发

- 创建飞书企业自建应用和多维表格；
- 完成 `horizon_auto_ingest`；
- 完成 `feishu_manual_intake`；
- 完成 URL 去重；
- 完成 `reading_batch_trigger`；
- 连续写入 5 条测试数据，验证只发送一次阅读卡片。

**Day 2 验收：** 自动与手动入口均可入库，第 5 条触发阅读批次。

### Day 3：周报、评测、文档和 Demo

- 完成 `weekly_report`；
- 准备 20 条样本；
- 跑 Prompt V1/V2；
- 输出指标和 Bad Case；
- 补齐测试、README、环境变量说明；
- 录制 2～3 分钟 Demo 或准备现场演示脚本。

**Day 3 验收：** 完整演示“自动发现/手动收纳 → 入库 → 第 5 条触发 → 周报 → V1/V2 评测”。

---

## 17. Codex 开发任务拆解

### Task 0：仓库审计与开发计划

输出：

- 当前 Horizon 版本、Python 版本、关键模块说明；
- 拟修改文件清单；
- 风险和不修改区域；
- 逐 Task 执行顺序。

禁止在 Task 0 直接大规模改代码。

### Task 1：项目配置与 Prompt

完成：

- `.env.example`；
- `data/config.example.json`；
- 2 个 RSS 示例；
- Prompt V1/V2、JSON repair、weekly report；
- 结构化输出 Pydantic 模型。

验收：Prompt 输出可被严格解析。

### Task 2：扩展 Horizon 数据模型与分析

完成：

- ContentItem 新字段；
- 分析结果映射；
- 不相关内容过滤；
- prompt_version；
- 单元测试。

验收：原有 Horizon 测试不受破坏，新测试通过。

### Task 3：实现 n8n Item Sink

完成：

- `src/services/n8n_item_sink.py`；
- 配置模型；
- Header Secret；
- 超时、重试、日志；
- 在 orchestrator 分析后调用；
- Mock 测试。

验收：每条相关内容产生一次标准请求；不相关内容不发送。

### Task 4：自动入库工作流

完成并导出 `horizon_auto_ingest.json`。

验收：测试 payload 首次写入、再次发送判重。

### Task 5：飞书手动链接工作流

完成并导出 `feishu_manual_intake.json`。

验收：挑战验证、有效链接、重复链接和失败网页四类场景通过。

### Task 6：五条阅读批次触发

完成并导出 `reading_batch_trigger.json`。

验收：前 4 条不推送，第 5 条只推送一次；失败不更新状态。

### Task 7：周报工作流

完成并导出 `weekly_report.json`。

验收：有数据和无数据两类场景通过。

### Task 8：Langfuse 与 20 条评测

完成：

- Trace 包装；
- 数据集；
- V1/V2 评测脚本；
- 报告。

验收：可复现运行并得到真实结果。

### Task 9：文档、回归测试和 Demo

完成：

- README；
- n8n 导入说明；
- 飞书配置说明；
- 已知限制；
- Demo 脚本；
- 全量测试结果。

---

## 18. Demo 演示脚本

建议演示时长 2～3 分钟：

1. 展示 Horizon 配置中仅启用用户选择的 3～5 个来源；
2. 手动运行 Horizon，展示 2 个 RSS 源抓取与结构化结果；
3. 展示内容自动写入飞书多维表格；
4. 在飞书机器人中发送一条临时文章链接；
5. 展示机器人回复和新记录；
6. 预置 4 条 `pending` 内容，再新增第 5 条；
7. 展示飞书集中阅读卡片及 5 条记录被标记为同一批次；
8. 手动执行周报工作流，展示本周趋势和产品启发；
9. 展示 Langfuse 或评测表格中的 V1/V2 指标与一个典型 Bad Case。

演示重点：

> 产品不是把所有公众号内容机械搬到飞书，而是让用户控制 3～5 个重点来源，AI 完成整理，并在累计到适合消费的数量后推动集中阅读。

---

## 19. 验收清单

### 产品侧

- [ ] 用户可明确选择 3～5 个来源，系统不会读取全部公众号；
- [ ] 自动与手动入口都能形成统一知识条目；
- [ ] 每篇内容不会单独打扰用户；
- [ ] 每累计 5 条触发一次集中阅读；
- [ ] 周报用于阶段复盘；
- [ ] Demo 能解释各开源组件的职责和二次开发价值。

### 工程侧

- [ ] Horizon 2 个 RSS 源跑通；
- [ ] we-mp-rss Feed 可被 Horizon 读取；
- [ ] 飞书事件回调通过；
- [ ] 飞书多维表格写入、查询、更新通过；
- [ ] URL 去重通过；
- [ ] 第 5 条触发且不重复；
- [ ] 周报通过；
- [ ] 20 条 V1/V2 评测完成；
- [ ] 密钥未提交；
- [ ] README 可复现。

---

## 20. 已知风险与降级方案

| 风险 | 影响 | MVP 降级方案 |
|---|---|---|
| we-mp-rss 授权失效或受风控 | 公众号 Feed 无法更新 | 保留普通 RSS；演示中说明公众号适配依赖授权状态 |
| 网页正文提取失败 | 手动链接无法分析 | 使用 RSS 正文/摘要；返回明确失败，不伪造内容 |
| Horizon 与 n8n Prompt 不一致 | 自动/手动结果差异 | 两处使用相同版本号和同一份模板内容；P1 改为共享分析服务 |
| 飞书 API 权限不足 | 无法写表或发消息 | 开发前先用 API 调试台验证最小权限 |
| n8n 并发导致重复批次 | 重复提醒 | 并发设为 1；推送前二次查询 pending 状态 |
| 20 条样本过少 | 评测结论波动 | 明确标注为 MVP 回归集，不外推为生产结论 |
| 三天范围过大 | 无法全部完成 | 优先级：入库 → 5 条触发 → 手动链接 → 周报 → Langfuse Trace |

---

## 附录 A：最终产品逻辑

```text
用户配置 3～5 个重点来源
        ↓
Horizon / we-mp-rss 自动发现新内容
        ↓
AI 判断相关性并生成结构化知识卡片
        ↓
n8n 写入飞书多维表格
        ↓
未提醒内容累计达到 5 条
        ↓
飞书推送集中阅读清单
        ↓
每周汇总主题趋势和产品启发
        ↓
Langfuse 用真实样本验证 Prompt 优化是否有效
```

## 附录 B：对外介绍文案

> AI 情报助手面向需要持续跟踪行业动态的 AI 产品从业者，支持用户自定义选择 3～5 个重点公众号或 RSS 信息源。项目基于 Horizon 和 we-mp-rss 完成自动信息发现，通过 n8n 串联飞书手动收纳、多维表格入库和批次提醒；参考 Reading Block 设计“每累计 5 条触发集中阅读”的消费机制，并通过 Langfuse 对分类、摘要和产品启发进行 Prompt V1/V2 评测，形成“发现—整理—阅读—复盘—优化”的闭环。

## 附录 C：实现基线

- Horizon：`https://github.com/Thysrael/Horizon`
- we-mp-rss：`https://github.com/rachelos/we-mp-rss`
- reading-block-lark：`https://github.com/zarazhangrui/reading-block-lark`
- Langfuse：`https://langfuse.com/docs`
- n8n：`https://docs.n8n.io`
- 飞书开放平台：`https://open.feishu.cn`

