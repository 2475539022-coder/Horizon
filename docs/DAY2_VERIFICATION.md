# Day 2 人工验证步骤

本文用于你在 n8n 和飞书界面手动完成 Day 2 验证。当前仓库只提供离线模板，不包含真实凭证，也不声明已经在线跑通。

## 1. 飞书准备

1. 创建或打开飞书自建应用。
2. 开启机器人能力。
3. 申请消息与多维表格相关权限：
   - 接收用户私聊消息；
   - 发送机器人消息；
   - 读取多维表格记录；
   - 新增多维表格记录；
   - 更新多维表格记录。
4. 发布或启用测试版本，使测试用户可以和机器人私聊。
5. 记录以下值，稍后填入 n8n 环境变量：
   - `FEISHU_APP_ID`
   - `FEISHU_APP_SECRET`
   - `FEISHU_RECEIVE_ID`
   - `FEISHU_RECEIVE_ID_TYPE`

## 2. 多维表格建表

1. 新建飞书多维表格。
2. 新建一张情报内容表。
3. 按 `n8n/README.md` 的字段表逐一创建字段，字段名必须完全一致。
4. 记录：
   - `FEISHU_BITABLE_BASE_TOKEN`
   - `FEISHU_BITABLE_TABLE_ID`
5. 建议创建一个视图，筛选 `reminder_status=pending` 且 `reading_batch_id` 为空，方便验证第 5 条触发。

## 3. n8n 环境变量

在 n8n 实例环境变量中配置：

```dotenv
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_BITABLE_BASE_TOKEN=
FEISHU_BITABLE_TABLE_ID=
FEISHU_RECEIVE_ID=
FEISHU_RECEIVE_ID_TYPE=open_id
N8N_WEBHOOK_SECRET=
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=
```

不要把真实值写入仓库。

## 4. 导入工作流

按顺序导入：

1. `n8n/workflows/03_reading_batch_trigger.json`
2. `n8n/workflows/01_horizon_auto_ingest.json`
3. `n8n/workflows/02_feishu_manual_intake.json`

导入后检查：

- `01` 的 `Execute Reading Batch Trigger` 指向 `03 Reading Batch Trigger`；
- `02` 的 `Execute Reading Batch Trigger` 指向同一个 `03 Reading Batch Trigger`；
- 三个工作流的 HTTP Request 节点没有绑定仓库里的 Credential ID；
- 所有飞书请求 URL 都通过环境变量拼接 Base Token 和 Table ID。

## 5. 自动入口验证

1. 打开 `01 Horizon Auto Ingest`。
2. 点击 Webhook 节点的 Test URL 监听。
3. 使用 HTTP 客户端向 Test URL 发送 `n8n/fixtures/horizon_item.json`。
4. Header 设置：

```text
Content-Type: application/json
X-Webhook-Secret: 你设置的 N8N_WEBHOOK_SECRET
```

5. 首次发送预期：
   - 飞书表新增 1 条；
   - 返回 `status=success`；
   - 返回包含 `record_id`、`request_id`、`batch_triggered`。
6. 再次发送相同 fixture，预期：
   - 不新增记录；
   - 返回 `status=duplicate`。
7. 使用 fixture 中 `_invalid_schema_sample` 构造缺字段请求，预期：
   - 返回 `INVALID_PAYLOAD`；
   - 不写入飞书；
   - 不进入批次计数。

## 6. 手动入口验证

1. 打开 `02 Feishu Manual Intake`。
2. 使用 Test URL 完成飞书事件订阅 URL verification。
3. 在飞书开放平台把 Production URL 配置为事件订阅回调。
4. 给机器人私聊发送一条公开 URL。
5. 预期：
   - 工作流提取 URL；
   - 标准化 URL；
   - 抓取网页标题和正文；
   - 调用 LLM，输出 `content-analysis-v2` 结构；
   - 查询同一张表；
   - 新内容写入，重复内容回复“已收纳”。
6. 发送一段纯文本，预期跳过网页抓取，直接进入 LLM 分析和入库逻辑。
7. 发送多个 URL、图片、附件、语音或空文本，预期返回明确失败或忽略原因。

## 7. 第 5 条触发验证

1. 清空或备份测试表中的旧数据。
2. 先写入 `n8n/fixtures/five_pending_records.json` 里的前 4 条 pending 记录。
3. 执行 `03 Reading Batch Trigger`，预期：
   - `batch_triggered=false`；
   - 不发送阅读卡片。
4. 写入第 5 条 pending 记录。
5. 再执行 `03 Reading Batch Trigger`，预期：
   - 最早 5 条被选中；
   - 生成 `reading_batch_id`；
   - 推送前记录变为 `processing`；
   - 推送成功后变为 `reminded`；
   - 写入 `reminded_at` 和相同 `reading_batch_id`。
6. 模拟飞书消息发送失败，预期：
   - 进入回滚分支；
   - `reminder_status` 回到 `pending`；
   - `reading_batch_id` 清空；
   - 同一批不应被标记为已提醒。

## 8. Horizon 配置回填

工作流激活后，将 `01 Horizon Auto Ingest` 的 Production URL 写入本地环境：

```dotenv
N8N_HORIZON_ITEM_WEBHOOK_URL=https://your-n8n.example/webhook/horizon-item
N8N_WEBHOOK_SECRET=同 n8n 环境变量
```

确认 `data/config.json` 中：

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

## 9. 并发降级设置

1. 将 `03 Reading Batch Trigger` 的生产并发控制为 1。
2. 不要删除 `processing` 标记和推送前二次查询节点。
3. 自动入口和手动入口都必须调用同一个 `03`，不要复制第二套批次逻辑。

## 10. 验证记录

建议记录以下结果：

- 自动入口首次写入返回体；
- 自动入口重复 URL 返回体；
- 手动 URL 入库回复；
- 手动纯文本入库回复；
- 第 4 条不触发结果；
- 第 5 条触发卡片截图；
- 推送失败回滚记录；
- 遇到的飞书权限或字段错误。

这些记录用于后续 Day 3 文档和 Demo 汇总。
