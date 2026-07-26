# Day 2 n8n 工作流说明

本目录提供 AI 情报助手 Day 2 的离线 n8n 交付物：3 个可导入工作流、测试 fixture、环境变量模板和人工验证步骤。当前文件不包含真实飞书凭证、Base Token、Table ID、Credential ID 或线上跑通结果。

## 工作流职责

`01_horizon_auto_ingest.json`

- 接收 Horizon `N8NItemSink` 的单条 POST Payload。
- 校验 `X-Webhook-Secret` 与必填字段。
- 使用 `normalized_url`、`request_id`、`source_item_id` 查询同一张飞书多维表格，避免重复写入。
- 新记录写入后调用统一的 `03 Reading Batch Trigger`。
- 返回 `success`、`duplicate`、`record_id`、`request_id`、`batch_triggered`。

`02_feishu_manual_intake.json`

- 接收飞书机器人消息事件。
- 处理 URL verification challenge。
- 用 `event_id` 做幂等键。
- MVP 只处理单个公开 HTTP/HTTPS 链接或一段纯文本。
- URL 输入会尝试抓取网页并提取标题/正文；纯文本直接作为正文。
- 调用 LLM，按 `content-analysis-v2` 输出 `summary`、`category`、`tags`、`priority`、`product_insight`。
- 写入成功后调用同一个批次检查工作流。

`03_reading_batch_trigger.json`

- 被自动入口和手动入口共同调用，也可每小时补偿执行。
- 查询 `reminder_status=pending` 且 `reading_batch_id` 为空的记录。
- 少于 5 条返回 `batch_triggered=false`。
- 达到 5 条时按 `collected_at` 升序选最早 5 条，生成 `reading_batch_id`。
- 推送前先标记为 `processing` 并按批次号二次查询。
- 推送成功后标记为 `reminded`，写入 `reminded_at` 和 `reading_batch_id`。
- 推送失败时回滚为 `pending` 并清空 `reading_batch_id`。

## 导入顺序

1. 导入 `n8n/workflows/03_reading_batch_trigger.json`。
2. 导入 `n8n/workflows/01_horizon_auto_ingest.json`。
3. 导入 `n8n/workflows/02_feishu_manual_intake.json`。
4. 在 `01` 和 `02` 的 `Execute Reading Batch Trigger` 节点中确认选择的是刚导入的 `03 Reading Batch Trigger` 工作流。

## 飞书应用权限

请在飞书开放平台自建应用中开启机器人能力，并申请至少这些权限：

- 接收消息事件：用于 `im.message.receive_v1`。
- 发送消息：用于手动入口回复和阅读批次卡片。
- 多维表格记录读取：查询重复 URL 和 pending 记录。
- 多维表格记录写入：创建情报记录。
- 多维表格记录更新：标记 `processing`、`reminded` 和回滚。

具体权限名会随飞书后台版本变化，请在权限管理里搜索“消息”“机器人”“多维表格记录”并按最小权限授权。

## 手动建表

MVP 不通过代码自动创建表格。请在飞书多维表格中手动创建一张情报内容表，字段名必须完全一致：

| 字段名 | 建议类型 |
|---|---|
| `title` | 单行文本 |
| `url` | URL |
| `normalized_url` | 单行文本 |
| `source_name` | 单行文本 |
| `source_type` | 单选 |
| `ingestion_type` | 单选：`auto` / `manual` |
| `summary` | 多行文本 |
| `category` | 单选：`大模型动态` / `Agent 与开发工具` / `RAG 与知识库` / `AI 产品设计与案例` |
| `tags` | 多选 |
| `priority` | 单选：`high` / `medium` / `low` |
| `product_insight` | 多行文本 |
| `reading_status` | 单选：`unread` / `read` |
| `reminder_status` | 单选：`pending` / `processing` / `reminded` |
| `reading_batch_id` | 单行文本 |
| `reminded_at` | 日期时间 |
| `published_at` | 日期时间 |
| `collected_at` | 日期时间 |
| `request_id` | 单行文本 |
| `source_item_id` | 单行文本 |
| `prompt_version` | 单行文本 |

建议给 `normalized_url`、`request_id`、`source_item_id` 建立便于检索的视图或筛选器。最终幂等仍由工作流查询保证。

## 环境变量

复制 `n8n/env.example` 到 n8n 的环境变量配置中，填入真实值。不要把真实值提交到 Git。

| 变量 | 说明 |
|---|---|
| `FEISHU_APP_ID` | 飞书自建应用 App ID |
| `FEISHU_APP_SECRET` | 飞书自建应用 App Secret |
| `FEISHU_BITABLE_BASE_TOKEN` | 多维表格 Base/App Token |
| `FEISHU_BITABLE_TABLE_ID` | 情报内容表 Table ID |
| `FEISHU_RECEIVE_ID` | 阅读批次推送目标，如用户 `open_id` 或群 `chat_id` |
| `FEISHU_RECEIVE_ID_TYPE` | `open_id`、`chat_id` 等，和 `FEISHU_RECEIVE_ID` 匹配 |
| `N8N_WEBHOOK_SECRET` | Horizon 调用 n8n 时的共享密钥 |
| `LLM_API_KEY` | 手动入口调用模型 API 的 Key |
| `LLM_BASE_URL` | OpenAI-compatible API base URL，例如 `https://api.openai.com/v1` |
| `LLM_MODEL` | 手动入口模型名 |

## 凭证绑定位置

这些模板优先使用 HTTP Request 节点和环境变量，不绑定 n8n Credential ID。导入后请在 n8n 环境变量或实例配置中提供变量。

如果你的 n8n 团队规范必须使用 Credentials，可以在导入后手动替换 HTTP Request 节点的鉴权方式，但不要把 Credential ID 写回仓库。

## Test URL 与 Production URL

n8n Webhook 节点通常有两类 URL：

- Test URL：工作流处于编辑页并点击“Listen for test event”时使用，只用于调试。
- Production URL：工作流激活后长期有效，用于 Horizon 和飞书事件订阅。

配置 Horizon 时必须使用 `01 Horizon Auto Ingest` 的 Production URL。配置飞书事件订阅时必须使用 `02 Feishu Manual Intake` 的 Production URL。

## 激活工作流

1. 先设置环境变量。
2. 导入并保存三个工作流。
3. 确认 `01` 和 `02` 的 Execute Workflow 节点指向 `03`。
4. 建议将 `03` 的并发设置为 1，避免重复批次。
5. 激活 `03`，再激活 `01` 和 `02`。

## 配置回 Horizon

将 `01 Horizon Auto Ingest` 的 Production Webhook URL 配置为：

```dotenv
N8N_HORIZON_ITEM_WEBHOOK_URL=https://your-n8n.example/webhook/horizon-item
N8N_WEBHOOK_SECRET=your-shared-secret
```

并在 `data/config.json` 中启用：

```json
{
  "n8n_item_sink": {
    "enabled": true,
    "url_env": "N8N_HORIZON_ITEM_WEBHOOK_URL",
    "secret_env": "N8N_WEBHOOK_SECRET",
    "timeout_seconds": 15,
    "max_retries": 2,
    "input_mode": "auto"
  }
}
```

## 自动入口测试

1. 在 `01` 工作流编辑页点击 Test URL 监听。
2. 使用 `n8n/fixtures/horizon_item.json` 作为 POST body。
3. Header 加上 `X-Webhook-Secret: <N8N_WEBHOOK_SECRET>`。
4. 预期新 URL 返回 `status=success`；再次发送同一 `normalized_url` 或同一 `request_id` 返回 `duplicate`。
5. 使用 fixture 中 `_invalid_schema_sample` 可测试 400 分支。Schema 校验失败不得调用批次检查。

## 手动入口测试

1. 在飞书开放平台事件订阅中先用 `02` 的 Test URL 完成 challenge。
2. 使用 `n8n/fixtures/feishu_message_event.json` 模拟文本消息。
3. 单 URL 消息应进入网页抓取、LLM 分析、查重、写入、批次检查。
4. 纯文本消息应跳过网页抓取，直接进入 LLM 分析。
5. 多链接、非文本、正文提取失败、模型 JSON 异常都应回复明确失败原因。

## 第 5 条触发测试

1. 将 `n8n/fixtures/five_pending_records.json` 的前 4 条写入飞书表，执行 `03`，预期 `batch_triggered=false`。
2. 写入第 5 条后再次执行 `03`，预期生成 `reading_batch_id`，发送卡片。
3. 卡片发送成功后，5 条记录应更新为 `reminder_status=reminded`，并写入 `reminded_at`。
4. 模拟发送失败响应时，应走回滚分支：`reminder_status=pending`，`reading_batch_id` 为空。

## 常见报错

- `UNAUTHORIZED_WEBHOOK`：`X-Webhook-Secret` 与 `N8N_WEBHOOK_SECRET` 不一致。
- `INVALID_PAYLOAD`：Horizon payload 缺少必填字段，或 `category`/`priority` 不在枚举内。
- 飞书 token 失败：检查 `FEISHU_APP_ID`、`FEISHU_APP_SECRET` 和应用权限。
- 多维表格写入失败：检查 Base Token、Table ID、字段名是否完全一致。
- 重复写入：检查 `normalized_url`、`request_id`、`source_item_id` 查询分支是否启用。
- 第 5 条不触发：检查记录是否满足 `reminder_status=pending` 且 `reading_batch_id` 为空。
- 重复批次：将 `03` 并发设为 1，并确认推送前二次查询和 `processing` 标记没有被删除。

## 当前限制

- 本仓库只提供离线模板，没有连接真实飞书，也没有线上跑通声明。
- 真实 App Secret、Base Token、Table ID、Credential 都需要你在 n8n 和飞书界面手动配置。
- 手动入口的网页正文提取是 MVP 级 HTML 文本清洗，不处理登录页、付费墙、图片、附件、语音和多链接消息。
- 周报和 Langfuse/评测属于 Day 3，本阶段未实现。
