# AI 情报助手 MVP 实施计划

> 基于当前 `feat/ai-intelligence-assistant-mvp` 分支审计结果。本文只做实施分析与开发计划，等待确认后再修改业务代码。

## 1. 当前 Horizon 已有能力

### 1.1 信息采集

当前仓库已经具备完整的多源采集框架，统一输出 `ContentItem`：

- `src/orchestrator.py` 负责整体调度，按配置并发拉取 GitHub、Hacker News、RSS、Reddit、Telegram、Twitter、OpenBB、OSSInsight、GDELT、Google News。
- `src/scrapers/rss.py` 已支持 RSS/Atom Feed，按发布时间窗口过滤，提取 `title`、`link`、`author`、`published_at`、`summary/description/content`，并写入 `metadata.feed_name`、`metadata.category`、Feed 标签。
- `src/extractors/registry.py` 与 `src/extractors/trafilatura.py` 已有可选正文提取机制，RSS 源可通过 `content_extractor` 替换 Feed 摘要为网页正文。
- `src/storage/manager.py` 负责读取 `data/config.json`，并支持 `${VAR}` 环境变量展开，适合把私有 Feed URL、Webhook URL、模型代理地址留在环境变量中。

### 1.2 RSS 与 we-mp-rss 适配基础

Horizon 对 RSS 源只要求配置 `name`、`url`、`enabled`、`category`、可选 `content_extractor`。we-mp-rss 对 Horizon 来说可以直接作为普通 RSS URL 接入，不需要 Horizon 感知公众号登录、授权、刷新等细节。

可直接复用：

- `RSSSourceConfig`
- `RSSScraper`
- RSS 单元测试风格：`tests/test_rss.py`
- 配置环境变量展开能力：私有 we-mp-rss 地址可写成 `${WE_MP_RSS_BASE_URL}/feed/...`

### 1.3 URL 去重

当前已有两层去重能力：

- 精确 URL 去重：`HorizonOrchestrator.merge_cross_source_duplicates()` 按 `_deduplication_url_key()` 合并跨来源同 URL 条目。
- AI 语义去重：`merge_topic_duplicates()` 对已过分数阈值的内容做主题级合并，失败时降级为不去重。

当前 URL key 已满足 PRD 大部分要求：

- scheme、host 小写；
- 移除默认端口 80/443；
- path 去尾部 `/`，根路径保留；
- 忽略 fragment；
- 删除 `utm_*` 和常见 tracking 参数，如 `gclid`、`fbclid`；
- 保留有业务含义的 query 参数，不展开短链，不做语义相似度。

已有覆盖：`tests/test_cross_source_duplicates.py`。

### 1.4 AI 分析

当前 AI 分析链路是评分式，不是 PRD 要求的情报结构化式：

- `src/ai/client.py` 已支持 Anthropic、OpenAI、Azure、Gemini、DeepSeek、Doubao、MiniMax、Ollama 和 OpenAI-compatible API。
- `src/ai/analyzer.py` 调用 `CONTENT_ANALYSIS_SYSTEM/USER`，解析 JSON，写入 `ai_score`、`ai_reason`、`ai_summary`、`ai_tags`。
- `src/ai/prompts.py` 已有内容评分、主题去重、背景增强 Prompt。
- `src/ai/enricher.py` 已能对高分内容做二次背景增强。
- `src/ai/summarizer.py` 已能生成中英文 Markdown 日报、Webhook item/overview。

缺口：

- 缺少 `is_relevant`、固定四分类、`priority`、`product_insight`、`prompt_version`。
- 缺少 PRD 里的严格结构化 Schema 与 JSON 修复 Prompt。
- 当前过滤主要依赖 `ai_score_threshold`，还没有 `is_relevant=false` 不入库的明确分支。

### 1.5 Webhook 能力

当前 Webhook 是“日报/失败通知”级别，不是“每条情报入库”级别：

- `src/services/webhook.py` 支持 GET/POST、JSON/dict/list body 模板渲染、Header、Feishu/Lark/DingTalk/Slack/Discord 等平台失败码识别。
- 支持 Feishu/Lark 折叠卡片日报。
- 支持 URL 与 Header 日志脱敏。
- 使用 `safe_request()` 做 SSRF 防护。

可复用为降级通道和失败告警，但不建议直接拿它承载 Horizon → n8n 单条入库。MVP 更适合新增独立 `N8NItemSink`，避免把日报通知配置和业务入库配置混在一起。

已有覆盖：`tests/test_webhook.py`、`tests/test_url_security.py`。

## 2. PRD 中可直接复用的功能

- 自动采集：复用 `HorizonOrchestrator.fetch_all_sources()`、`RSSScraper`、配置文件机制。
- we-mp-rss 接入：复用 RSS 配置，把公众号 Feed 当普通 RSS。
- URL 精确去重：复用 `_deduplication_url_key()` 和 `merge_cross_source_duplicates()`；必要时只把 URL 标准化函数提取为公共 helper，保持行为不变。
- AI Provider：复用 `create_ai_client()` 和现有 provider 配置。
- AI JSON 解析：复用 `src/ai/utils.py::parse_json_response()`。
- Webhook 降级通知：保留原有 `WebhookNotifier` 发送日报或失败告警。
- 测试体系：复用 pytest、现有 mock 风格和配置验证方式。
- Docker/uv/CLI：复用当前 `pyproject.toml`、`horizon` 命令和 Docker 基础。
- 正文提取：优先复用 RSS Feed content；需要全文时复用 trafilatura extractor。

## 3. 需要修改的文件

等待确认后，建议按最小改动修改：

- `src/models.py`
  - 给 `ContentItem` 增加 PRD 的可选 AI 字段。
  - 增加 `N8NItemSinkConfig` 或在 `Config` 中增加 `item_sink`/`n8n` 配置。

- `src/ai/prompts.py`
  - 增加 `CONTENT_ANALYSIS_V1/V2`、JSON repair、weekly report Prompt 常量，或改为从 `prompts/` 文件加载。

- `src/ai/analyzer.py`
  - 增加结构化结果模型。
  - 将模型输出映射到 `is_relevant`、`ai_category`、`ai_priority`、`ai_product_insight`、`prompt_version`。
  - 保留原 `ai_score` 兼容逻辑，避免破坏 Horizon 原有日报。

- `src/orchestrator.py`
  - 在 AI 分析和过滤后调用 n8n item sink。
  - `is_relevant=false` 的内容不发送入库。
  - 保留原有摘要、email、webhook、GitHub Pages 流程作为可选输出。

- `data/config.example.json`
  - 增加 MVP RSS 示例、n8n sink 配置、Prompt 版本配置示例。

- `README.md`
  - 增加 MVP 复现说明、环境变量、n8n/飞书/we-mp-rss/Langfuse 边界、Demo 命令。

- `pyproject.toml`
  - 仅在确实需要 Langfuse SDK 或评测依赖时新增 optional extra；三天 MVP 可先不改，使用 JSONL/CSV 降级评测。

## 4. 需要新增的文件

建议新增：

- `src/services/n8n_item_sink.py`
  - 负责构造 Horizon → n8n 单条标准 payload、Header Secret、15 秒超时、2 次重试、2xx 成功判断。

- `src/ai/intelligence_schema.py`
  - 放结构化分析 Pydantic Schema、枚举、校验规则，降低 `analyzer.py` 体积。

- `src/url_normalization.py`
  - 如果需要让 n8n payload、测试、去重共享同一套 URL 标准化逻辑，可从 `orchestrator.py` 提取；否则先不新增，避免过度拆分。

- `prompts/content_analysis_v1.md`
- `prompts/content_analysis_v2.md`
- `prompts/json_repair.md`
- `prompts/weekly_report.md`

- `n8n/workflows/horizon_auto_ingest.json`
- `n8n/workflows/feishu_manual_intake.json`
- `n8n/workflows/reading_batch_trigger.json`
- `n8n/workflows/weekly_report.json`
- `n8n/fixtures/horizon_item.json`
- `n8n/fixtures/feishu_message_event.json`
- `n8n/README.md`

- `evals/dataset_v1.jsonl`
- `evals/run_eval.py`
- `evals/scoring.py`
- `evals/eval_report.md`

- `docs/DEMO.md`
- `docs/ARCHITECTURE.md`

- `tests/test_analysis_schema.py`
- `tests/test_n8n_item_sink.py`
- `tests/test_prompt_output.py`
- 可选：`tests/test_url_normalization.py`

## 5. 外部组件职责边界

### Horizon

职责：自动采集、RSS/we-mp-rss Feed 消费、URL 去重、AI 结构化分析、标准条目发送到 n8n、保留日报和失败通知降级能力。

不负责：飞书 API 编排、手动飞书消息处理、阅读批次状态机、周报实际发送、公众号授权。

### we-mp-rss

职责：把用户选定公众号转换成 RSS Feed。

不负责：AI 分析、去重、飞书写入、批次提醒。授权失败时 Horizon 只能看到 Feed 失败或无更新，不能伪装数据。

### n8n

职责：作为工作流胶水层，接收 Horizon 自动条目和飞书手动链接，负责 URL 幂等查询、飞书多维表格写入、5 条阅读批次、周报、错误通知与基础重试。

不负责：成为独立业务前端、复杂数据库、长期多用户权限系统、Horizon 自动采集逻辑。

### Langfuse

职责：Prompt 版本、Trace、V1/V2 评测观测、Bad Case 记录。

降级边界：若 SDK 接入受阻，用 `evals/*.jsonl/csv/md` 完成同等指标输出；代码仍保留 `prompt_version` 和可替换 Trace 接口。

## 6. 已确认实现约束

### 6.1 知识入库筛选规则

Horizon → n8n 的单条知识入库条件只包括：

1. `is_relevant = true`；
2. AI 结构化结果通过 Pydantic Schema 校验；
3. URL 合法。

原 Horizon 的 `ai_score_threshold` 继续只用于原有日报筛选，不作为 AI 情报助手入库的硬条件。不要要求内容同时满足 `is_relevant` 和旧的 score threshold。`ai_score` 保留用于兼容原功能，`priority` 由新 Prompt 独立输出。

### 6.2 字段映射

Horizon 内部保持兼容字段：

- `ai_summary`
- `ai_category`
- `ai_tags`
- `ai_priority`
- `ai_product_insight`
- `prompt_version`

`N8NItemSink` 输出时统一映射为：

- `summary`
- `category`
- `tags`
- `priority`
- `product_insight`
- `prompt_version`

禁止在 n8n 和飞书中同时出现 `ai_category` 与 `category` 两套字段。

### 6.3 信息源配置范围

MVP 的“用户自定义 3～5 个信息源”通过 `data/config.json` 完成，支持 `enabled` 开关和 Feed URL 替换，不开发独立信息源管理页面。

we-mp-rss 只提供用户主动选择的公众号 Feed，不读取或同步用户全部微信公众号关注列表。

Day 1 验收至少使用：

- 2 个可稳定访问的普通 RSS；
- 预留 1 个 we-mp-rss Feed 配置示例。主 `data/config.example.json` 使用合法占位 URL，且该源默认 `enabled=false`，确保不设置任何额外环境变量时也能通过配置校验。真实使用时，将占位 URL 替换为用户主动选择并在 we-mp-rss 中授权后的实际 Feed URL，再改为 `enabled=true`。

we-mp-rss 真实授权失败不能阻塞普通 RSS 链路。

### 6.4 飞书情报内容表字段

MVP 允许用户手动创建飞书多维表格，不要求代码自动建表。情报内容表字段固定为：

- `title`
- `url`
- `normalized_url`
- `source_name`
- `source_type`
- `ingestion_type`
- `summary`
- `category`
- `tags`
- `priority`
- `product_insight`
- `reading_status`
- `reminder_status`
- `reading_batch_id`
- `reminded_at`
- `published_at`
- `collected_at`
- `request_id`
- `source_item_id`
- `prompt_version`

### 6.5 五条触发计数口径

只有成功写入飞书多维表格、`reminder_status=pending`、`reading_batch_id` 为空的记录才参与 5 条触发计数。

自动入口和手动入口必须在写入成功后调用同一个批次检查流程。重复 URL、写入失败和 Schema 校验失败的内容不得参与计数。

### 6.6 n8n 交付边界

Codex 需要生成可导入的 n8n 工作流 JSON、fixture 和配置文档，但不得虚构真实飞书凭证、Base Token、Table ID、Credential ID 或线上跑通结果。

真实凭证由用户在 n8n 界面手动绑定。Day 1 暂不生成 n8n 工作流，也不连接真实飞书。

## 7. 三天 MVP 开发顺序

### Day 1：Horizon 自动链路打通

1. 增加结构化分析 Schema 与 Prompt V1/V2。
2. 扩展 `ContentItem` 字段，保持旧字段兼容。
3. 实现 `N8NItemSink` 和 Mock Webhook 测试。
4. 在 orchestrator 中只对 `is_relevant=true`、结构化 Schema 校验通过、URL 合法的内容发送单条 payload；不使用 `ai_score_threshold` 作为入库条件。
5. 准备 2 个普通 RSS + 1 个 we-mp-rss 示例配置。

验收：本地能抓取 RSS，AI 结构化字段可解析，Mock n8n 收到标准 payload。

### Day 2：n8n 与飞书闭环

1. 完成 `horizon_auto_ingest` 工作流。
2. 完成 URL/event_id 去重与飞书多维表格写入。
3. 完成 `feishu_manual_intake` 手动链接流程。
4. 完成 `reading_batch_trigger`，前 4 条不推送，第 5 条只推送一次。

验收：自动和手动入口写入同一张表，相同 URL 不重复，第 5 条触发阅读卡片。

### Day 3：周报、评测、文档

1. 完成 `weekly_report` 工作流。
2. 准备 20 条固定样本。
3. 跑 Prompt V1/V2，输出指标和 Bad Case。
4. 补 README、n8n README、Demo 文档、已知限制。
5. 跑核心单元测试与一次端到端冒烟。

验收：能完整演示“自动发现/手动收纳 → 入库 → 五条提醒 → 周报 → V1/V2 对比”。

## 8. 主要风险与降级方案

- we-mp-rss 授权或风控失败
  - 降级：保留普通 RSS 跑通自动链路；文档记录公众号 Feed 依赖授权状态。

- 手动链接正文提取失败
  - 降级：n8n 明确回复无法提取正文；自动入口优先使用 RSS 摘要或 trafilatura。

- Horizon 和 n8n Prompt 不一致
  - 降级：两边使用相同版本号和同一份 Prompt 文本；三天后再收敛为共享分析服务。

- 飞书 API 权限不足
  - 降级：先用 n8n Mock/fixture 验证 payload 与去重；飞书权限补齐后再接真实表。

- n8n 并发导致重复批次
  - 降级：工作流并发设为 1；推送前二次查询 pending；发送成功后才更新状态。

- Langfuse SDK 接入耗时
  - 降级：先用本地 JSONL/CSV/Markdown 完成 V1/V2 真实评测，保留 `prompt_version`。

- 三天范围过大
  - 降级优先级：自动入库和 URL 去重 > 5 条触发 > 手动链接 > 周报 > Langfuse Trace 美化。

## 9. 建议确认点

开发前建议确认：

- 是否接受新增独立 `N8NItemSink`，而不是复用当前日报 Webhook。
- `ContentItem` 新字段是否按 PRD 命名：`is_relevant`、`ai_category`、`ai_priority`、`ai_product_insight`、`prompt_version`。
- Day 1 是否先以 Mock n8n 验收，Day 2 再接真实飞书。
- Langfuse 若三天内受阻，是否允许先用本地评测文件降级交付。
