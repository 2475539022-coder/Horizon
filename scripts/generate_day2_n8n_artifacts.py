"""Generate Day 2 n8n workflow templates and fixtures.

The generated workflows intentionally contain only environment-variable
placeholders. They do not include real Feishu credentials, base tokens, table
IDs, credential IDs, or online execution results.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
N8N_DIR = ROOT / "n8n"
WORKFLOWS_DIR = N8N_DIR / "workflows"
FIXTURES_DIR = N8N_DIR / "fixtures"

FIELD_NAMES = [
    "title",
    "url",
    "normalized_url",
    "source_name",
    "source_type",
    "ingestion_type",
    "summary",
    "category",
    "tags",
    "priority",
    "product_insight",
    "reading_status",
    "reminder_status",
    "reading_batch_id",
    "reminded_at",
    "published_at",
    "collected_at",
    "request_id",
    "source_item_id",
    "prompt_version",
]

CATEGORIES = [
    "大模型动态",
    "Agent 与开发工具",
    "RAG 与知识库",
    "AI 产品设计与案例",
]


def node(
    node_id: str,
    name: str,
    node_type: str,
    position: list[int],
    parameters: dict[str, Any] | None = None,
    *,
    type_version: int | float = 1,
) -> dict[str, Any]:
    return {
        "parameters": parameters or {},
        "id": node_id,
        "name": name,
        "type": node_type,
        "typeVersion": type_version,
        "position": position,
    }


def chain(names: list[str]) -> dict[str, Any]:
    connections: dict[str, Any] = {}
    for current, nxt in zip(names, names[1:]):
        connections[current] = {"main": [[{"node": nxt, "type": "main", "index": 0}]]}
    return connections


def add_if(
    connections: dict[str, Any],
    if_name: str,
    true_node: str,
    false_node: str,
) -> None:
    connections[if_name] = {
        "main": [
            [{"node": true_node, "type": "main", "index": 0}],
            [{"node": false_node, "type": "main", "index": 0}],
        ]
    }


def http_request(name: str, method: str, url: str, position: list[int], body: Any | None = None) -> dict[str, Any]:
    params: dict[str, Any] = {
        "method": method,
        "url": url,
        "sendHeaders": True,
        "headerParameters": {
            "parameters": [
                {
                    "name": "Authorization",
                    "value": "=Bearer {{$json.tenant_access_token || $json.feishu?.tenant_access_token || $json.auth?.tenant_access_token}}",
                },
                {"name": "Content-Type", "value": "application/json"},
            ]
        },
        "options": {"timeout": 30000},
    }
    if body is not None:
        params.update(
            {
                "sendBody": True,
                "specifyBody": "json",
                "jsonBody": body,
            }
        )
    return node(name.lower().replace(" ", "-"), name, "n8n-nodes-base.httpRequest", position, params, type_version=4.2)


def respond(name: str, position: list[int], status_code: str = "={{$json.statusCode || 200}}") -> dict[str, Any]:
    return node(
        name.lower().replace(" ", "-"),
        name,
        "n8n-nodes-base.respondToWebhook",
        position,
        {
            "respondWith": "json",
            "responseBody": "={{$json.response || $json}}",
            "options": {"responseCode": status_code},
        },
        type_version=1.1,
    )


def build_horizon_auto_ingest() -> dict[str, Any]:
    validate_code = r"""
const headers = $json.headers || {};
const body = $json.body || $json;
const provided = headers['x-webhook-secret'] || headers['X-Webhook-Secret'];
if (!provided || provided !== $env.N8N_WEBHOOK_SECRET) {
  return [{ json: { statusCode: 401, response: { status: 'unauthorized', error: 'UNAUTHORIZED_WEBHOOK', request_id: body.request_id || null } } }];
}

const required = ['title', 'url', 'normalized_url', 'summary', 'category', 'priority', 'product_insight', 'request_id', 'source_item_id'];
const missing = required.filter((key) => body[key] === undefined || body[key] === null || body[key] === '');
const allowedCategories = ['大模型动态', 'Agent 与开发工具', 'RAG 与知识库', 'AI 产品设计与案例', 'model_updates', 'agent_devtools', 'rag_knowledge', 'ai_product_cases'];
const allowedPriorities = ['high', 'medium', 'low'];
let normalizedUrl;
try {
  normalizedUrl = new URL(body.normalized_url);
} catch (error) {
  missing.push('normalized_url(valid URL)');
}
if (!allowedCategories.includes(body.category)) missing.push('category(enum)');
if (!allowedPriorities.includes(body.priority)) missing.push('priority(enum)');
if (missing.length) {
  return [{ json: { statusCode: 400, response: { status: 'invalid_schema', error: 'INVALID_PAYLOAD', missing, request_id: body.request_id || null } } }];
}

return [{ json: {
  ...body,
  ingestion_type: 'auto',
  reading_status: 'unread',
  reminder_status: 'pending',
  reading_batch_id: null,
  reminded_at: null,
  collected_at: body.collected_at || new Date().toISOString(),
  statusCode: 200,
  valid: true
} }];
"""
    normalize_code = r"""
const item = $json;
const u = new URL(item.normalized_url || item.url);
u.hash = '';
u.protocol = u.protocol.toLowerCase();
u.hostname = u.hostname.toLowerCase();
if ((u.protocol === 'https:' && u.port === '443') || (u.protocol === 'http:' && u.port === '80')) u.port = '';
if (u.pathname.length > 1) u.pathname = u.pathname.replace(/\/+$/, '');
for (const key of Array.from(u.searchParams.keys())) {
  const lowered = key.toLowerCase();
  if (lowered.startsWith('utm_') || ['gclid', 'fbclid', 'dclid', 'msclkid', 'ttclid', 'twclid', '_ga'].includes(lowered)) {
    u.searchParams.delete(key);
  }
}
return [{ json: { ...item, normalized_url: u.toString() } }];
"""
    route_duplicate_code = r"""
const records = $json.data?.items || $json.items || [];
const record = records[0] || null;
if (record) {
  return [{ json: {
    is_duplicate: true,
    record_id: record.record_id || record.id,
    request_id: $node['Normalize URL'].json.request_id,
    response: {
      status: 'duplicate',
      duplicate: true,
      record_id: record.record_id || record.id,
      request_id: $node['Normalize URL'].json.request_id,
      batch_triggered: false
    }
  } }];
}
return [{ json: { ...$node['Normalize URL'].json, is_duplicate: false } }];
"""
    create_record_body = """={{
  "fields": {
    "title": $json.title,
    "url": { "link": $json.url, "text": $json.title },
    "normalized_url": $json.normalized_url,
    "source_name": $json.source_name || "Horizon",
    "source_type": $json.source_type || "rss",
    "ingestion_type": "auto",
    "summary": $json.summary,
    "category": $json.category,
    "tags": Array.isArray($json.tags) ? $json.tags : [],
    "priority": $json.priority,
    "product_insight": $json.product_insight,
    "reading_status": "unread",
    "reminder_status": "pending",
    "reading_batch_id": null,
    "reminded_at": null,
    "published_at": $json.published_at || null,
    "collected_at": $json.collected_at,
    "request_id": $json.request_id,
    "source_item_id": $json.source_item_id,
    "prompt_version": $json.prompt_version || "content-analysis-v2"
  }
}}"""
    created_code = r"""
const created = $json.data?.record || $json.record || {};
const recordId = created.record_id || created.id || $json.record_id;
return [{ json: { ...$node['Normalize URL'].json, record_id: recordId } }];
"""
    merge_response_code = r"""
const batch = $json;
return [{ json: {
  statusCode: 200,
  response: {
    status: 'success',
    duplicate: false,
    record_id: $node['Prepare Created Response'].json.record_id,
    request_id: $node['Prepare Created Response'].json.request_id,
    batch_triggered: Boolean(batch.batch_triggered),
    reading_batch_id: batch.reading_batch_id || null
  }
} }];
"""
    duplicate_response_code = r"""
return [{ json: { statusCode: 200, response: $json.response } }];
"""
    token_body = '={{ { "app_id": $env.FEISHU_APP_ID, "app_secret": $env.FEISHU_APP_SECRET } }}'
    search_body = """={{
  "filter": {
    "conjunction": "or",
    "conditions": [
      { "field_name": "normalized_url", "operator": "is", "value": [$json.normalized_url] },
      { "field_name": "request_id", "operator": "is", "value": [$json.request_id] },
      { "field_name": "source_item_id", "operator": "is", "value": [$json.source_item_id] }
    ]
  },
  "page_size": 1
}}"""
    nodes = [
        node("webhook-horizon-item", "Webhook - Horizon Item", "n8n-nodes-base.webhook", [0, 0], {"httpMethod": "POST", "path": "horizon-item", "responseMode": "responseNode"}, type_version=2),
        node("validate-secret-payload", "Validate Secret and Payload", "n8n-nodes-base.code", [260, 0], {"jsCode": validate_code}, type_version=2),
        node("if-valid", "IF Valid Payload", "n8n-nodes-base.if", [520, 0], {"conditions": {"boolean": [{"value1": "={{$json.valid === true}}", "value2": True}]}}, type_version=1),
        respond("Respond Invalid or Unauthorized", [780, 180]),
        node("normalize-url", "Normalize URL", "n8n-nodes-base.code", [780, -80], {"jsCode": normalize_code}, type_version=2),
        http_request("Get Feishu Tenant Token", "POST", "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal", [1040, -80], token_body),
        http_request("Search Bitable By URL or IDs", "POST", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/search'}}", [1300, -80], search_body),
        node("route-duplicate", "Route Duplicate", "n8n-nodes-base.code", [1560, -80], {"jsCode": route_duplicate_code}, type_version=2),
        node("if-duplicate", "IF Duplicate", "n8n-nodes-base.if", [1820, -80], {"conditions": {"boolean": [{"value1": "={{$json.is_duplicate === true}}", "value2": True}]}}, type_version=1),
        node("prepare-duplicate-response", "Prepare Duplicate Response", "n8n-nodes-base.code", [2080, 80], {"jsCode": duplicate_response_code}, type_version=2),
        respond("Respond Duplicate", [2340, 80]),
        http_request("Create Bitable Record", "POST", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records'}}", [2080, -180], create_record_body),
        node("prepare-created-response", "Prepare Created Response", "n8n-nodes-base.code", [2340, -180], {"jsCode": created_code}, type_version=2),
        node("execute-batch-trigger", "Execute Reading Batch Trigger", "n8n-nodes-base.executeWorkflow", [2600, -180], {"workflowId": "03_reading_batch_trigger", "options": {}}, type_version=1),
        node("merge-created-batch-response", "Merge Created and Batch Response", "n8n-nodes-base.code", [2860, -180], {"jsCode": merge_response_code}, type_version=2),
        respond("Respond Created", [3120, -180]),
    ]
    connections = chain(["Webhook - Horizon Item", "Validate Secret and Payload", "IF Valid Payload"])
    add_if(connections, "IF Valid Payload", "Normalize URL", "Respond Invalid or Unauthorized")
    connections.update(chain(["Normalize URL", "Get Feishu Tenant Token", "Search Bitable By URL or IDs", "Route Duplicate", "IF Duplicate"]))
    add_if(connections, "IF Duplicate", "Prepare Duplicate Response", "Create Bitable Record")
    connections.update(chain(["Prepare Duplicate Response", "Respond Duplicate"]))
    connections.update(chain(["Create Bitable Record", "Prepare Created Response", "Execute Reading Batch Trigger", "Merge Created and Batch Response", "Respond Created"]))
    return {
        "name": "01 Horizon Auto Ingest",
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
        "versionId": "template-day2-horizon-auto-ingest",
    }


def build_feishu_manual_intake() -> dict[str, Any]:
    parse_code = r"""
const body = $json.body || $json;
if (body.challenge) {
  return [{ json: { kind: 'challenge', statusCode: 200, response: { challenge: body.challenge } } }];
}
const header = body.header || {};
const event = body.event || {};
const message = event.message || {};
const eventId = header.event_id || body.event_id || event.event_id;
if (!eventId) {
  return [{ json: { kind: 'invalid', statusCode: 400, response: { status: 'failed', error: 'MISSING_EVENT_ID' } } }];
}
if (header.event_type && header.event_type !== 'im.message.receive_v1') {
  return [{ json: { kind: 'ignored', statusCode: 200, response: { status: 'ignored', reason: 'unsupported_event_type', event_id: eventId } } }];
}
if (message.message_type !== 'text') {
  return [{ json: { kind: 'unsupported', statusCode: 200, event_id: eventId, response: { status: 'failed', reason: '仅支持文本消息', event_id: eventId } } }];
}
let content = {};
try { content = JSON.parse(message.content || '{}'); } catch (error) {}
const text = String(content.text || '').trim();
const urls = text.match(/https?:\/\/[^\s"'<>]+/g) || [];
if (urls.length > 1) {
  return [{ json: { kind: 'unsupported', statusCode: 200, event_id: eventId, response: { status: 'failed', reason: 'MVP 暂不处理一条消息中的多个链接', event_id: eventId } } }];
}
if (!text) {
  return [{ json: { kind: 'invalid', statusCode: 400, event_id: eventId, response: { status: 'failed', reason: '消息为空', event_id: eventId } } }];
}
return [{ json: {
  kind: urls.length ? 'url' : 'text',
  event_id: eventId,
  open_id: event.sender?.sender_id?.open_id,
  message_id: message.message_id,
  raw_text: text,
  url: urls[0] || null,
  collected_at: new Date().toISOString()
} }];
"""
    normalize_code = r"""
const item = $json;
if (!item.url) {
  return [{ json: { ...item, normalized_url: 'manual-text:' + item.event_id } }];
}
const u = new URL(item.url);
u.hash = '';
u.protocol = u.protocol.toLowerCase();
u.hostname = u.hostname.toLowerCase();
if ((u.protocol === 'https:' && u.port === '443') || (u.protocol === 'http:' && u.port === '80')) u.port = '';
if (u.pathname.length > 1) u.pathname = u.pathname.replace(/\/+$/, '');
for (const key of Array.from(u.searchParams.keys())) {
  const lowered = key.toLowerCase();
  if (lowered.startsWith('utm_') || ['gclid', 'fbclid', 'dclid', 'msclkid', 'ttclid', 'twclid', '_ga'].includes(lowered)) u.searchParams.delete(key);
}
return [{ json: { ...item, normalized_url: u.toString() } }];
"""
    extract_code = r"""
const input = $json;
if (input.kind === 'text') {
  return [{ json: { ...input, title: input.raw_text.slice(0, 60), content: input.raw_text, extraction_ok: true } }];
}
const html = $json.body || $json.data || '';
const titleMatch = String(html).match(/<title[^>]*>([^<]+)<\/title>/i);
const text = String(html).replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
if (!text || text.length < 40) {
  return [{ json: { ...$node['Normalize Manual URL'].json, extraction_ok: false, statusCode: 200, response: { status: 'failed', reason: '无法提取有效正文', event_id: $node['Normalize Manual URL'].json.event_id } } }];
}
return [{ json: { ...$node['Normalize Manual URL'].json, title: titleMatch?.[1] || $node['Normalize Manual URL'].json.url, content: text.slice(0, 6000), extraction_ok: true } }];
"""
    manual_text_code = r"""
return [{ json: { ...$json, title: $json.raw_text.slice(0, 60), content: $json.raw_text, extraction_ok: true } }];
"""
    llm_code = r"""
const item = $json;
const response = await this.helpers.httpRequest({
  method: 'POST',
  url: String($env.LLM_BASE_URL || '').replace(/\/$/, '') + '/chat/completions',
  headers: {
    Authorization: 'Bearer ' + $env.LLM_API_KEY,
    'Content-Type': 'application/json'
  },
  body: {
    model: $env.LLM_MODEL,
    temperature: 0.2,
    messages: [
      {
        role: 'system',
        content: '你是 AI 情报助手。按 content-analysis-v2 规则输出单个 JSON 对象。分类只能是：大模型动态、Agent 与开发工具、RAG 与知识库、AI 产品设计与案例。priority 只能是 high、medium、low。字段必须包含 summary、category、tags、priority、product_insight、prompt_version。不得编造原文没有的信息。'
      },
      {
        role: 'user',
        content: `标题：${item.title}\n链接：${item.url || 'manual-text'}\n正文：${item.content}`
      }
    ]
  },
  json: true
});
return [{ json: { ...item, llm_response: response } }];
"""
    parse_llm_code = r"""
const source = $json;
let raw = $json.llm_response?.choices?.[0]?.message?.content || $json.llm_response?.content || $json.llm_response?.text || '';
let parsed;
try {
  parsed = JSON.parse(String(raw).replace(/^```json\s*/i, '').replace(/```$/i, '').trim());
} catch (error) {
  return [{ json: { ...source, analysis_ok: false, statusCode: 200, response: { status: 'failed', reason: '模型输出不是合法 JSON', event_id: source.event_id } } }];
}
const required = ['summary', 'category', 'tags', 'priority', 'product_insight'];
const missing = required.filter((key) => parsed[key] === undefined || parsed[key] === null || parsed[key] === '');
if (missing.length) {
  return [{ json: { ...source, analysis_ok: false, statusCode: 200, response: { status: 'failed', reason: '模型输出缺少字段: ' + missing.join(', '), event_id: source.event_id } } }];
}
return [{ json: {
  ...source,
  ...parsed,
  tags: Array.isArray(parsed.tags) ? parsed.tags.slice(0, 3) : [String(parsed.tags)],
  prompt_version: 'content-analysis-v2',
  analysis_ok: true,
  request_id: 'feishu:' + source.event_id,
  source_item_id: source.event_id,
  source_name: 'Feishu Manual',
  source_type: source.kind === 'url' ? 'manual_link' : 'manual_text',
  ingestion_type: 'manual',
  reading_status: 'unread',
  reminder_status: 'pending',
  reading_batch_id: null,
  reminded_at: null,
  published_at: null
} }];
"""
    route_duplicate_code = r"""
const records = $json.data?.items || $json.items || [];
const record = records[0] || null;
if (record) {
  return [{ json: {
    is_duplicate: true,
    record_id: record.record_id || record.id,
    event_id: $node['Parse Feishu Message'].json.event_id,
    response: { status: 'duplicate', message: '已收纳', record_id: record.record_id || record.id, event_id: $node['Parse Feishu Message'].json.event_id, batch_triggered: false }
  } }];
}
return [{ json: { ...$node['Parse LLM Output'].json, is_duplicate: false } }];
"""
    create_record_body = """={{
  "fields": {
    "title": $json.title,
    "url": $json.url ? { "link": $json.url, "text": $json.title } : null,
    "normalized_url": $json.normalized_url,
    "source_name": $json.source_name,
    "source_type": $json.source_type,
    "ingestion_type": "manual",
    "summary": $json.summary,
    "category": $json.category,
    "tags": $json.tags,
    "priority": $json.priority,
    "product_insight": $json.product_insight,
    "reading_status": "unread",
    "reminder_status": "pending",
    "reading_batch_id": null,
    "reminded_at": null,
    "published_at": null,
    "collected_at": $json.collected_at,
    "request_id": $json.request_id,
    "source_item_id": $json.source_item_id,
    "prompt_version": "content-analysis-v2"
  }
}}"""
    success_code = r"""
const recordId = $json.data?.record?.record_id || $json.record_id || $json.id;
return [{ json: { ...$node['Parse LLM Output'].json, record_id: recordId } }];
"""
    final_code = r"""
return [{ json: {
  statusCode: 200,
  response: {
    status: 'success',
    message: '已收纳',
    record_id: $node['Prepare Manual Created'].json.record_id,
    event_id: $node['Prepare Manual Created'].json.event_id,
    batch_triggered: Boolean($json.batch_triggered),
    reading_batch_id: $json.reading_batch_id || null
  }
} }];
"""
    token_body = '={{ { "app_id": $env.FEISHU_APP_ID, "app_secret": $env.FEISHU_APP_SECRET } }}'
    search_body = """={{ { "filter": { "conjunction": "or", "conditions": [
  { "field_name": "normalized_url", "operator": "is", "value": [$json.normalized_url] },
  { "field_name": "source_item_id", "operator": "is", "value": [$json.event_id] }
] }, "page_size": 1 } }}"""
    nodes = [
        node("webhook-feishu-events", "Webhook - Feishu Events", "n8n-nodes-base.webhook", [0, 0], {"httpMethod": "POST", "path": "feishu-events", "responseMode": "responseNode"}, type_version=2),
        node("parse-feishu-message", "Parse Feishu Message", "n8n-nodes-base.code", [260, 0], {"jsCode": parse_code}, type_version=2),
        node("if-challenge-or-invalid", "IF Challenge or Early Response", "n8n-nodes-base.if", [520, 0], {"conditions": {"boolean": [{"value1": "={{['challenge','invalid','ignored','unsupported'].includes($json.kind)}}", "value2": True}]}}, type_version=1),
        respond("Respond Early Manual Status", [780, 180]),
        node("normalize-manual-url", "Normalize Manual URL", "n8n-nodes-base.code", [780, -80], {"jsCode": normalize_code}, type_version=2),
        node("if-has-url", "IF Has URL", "n8n-nodes-base.if", [1040, -80], {"conditions": {"boolean": [{"value1": "={{Boolean($json.url)}}", "value2": True}]}}, type_version=1),
        http_request("Fetch Manual Article", "GET", "={{$json.url}}", [1300, -220]),
        node("extract-manual-content", "Extract Manual Content", "n8n-nodes-base.code", [1560, -220], {"jsCode": extract_code}, type_version=2),
        node("use-manual-text-content", "Use Manual Text Content", "n8n-nodes-base.code", [1300, 80], {"jsCode": manual_text_code}, type_version=2),
        node("if-extraction-ok", "IF Extraction OK", "n8n-nodes-base.if", [1820, -80], {"conditions": {"boolean": [{"value1": "={{$json.extraction_ok === true}}", "value2": True}]}}, type_version=1),
        respond("Respond Extraction Failed", [2080, 100]),
        node("llm-content-analysis", "LLM Content Analysis", "n8n-nodes-base.code", [2080, -180], {"jsCode": llm_code}, type_version=2),
        node("parse-llm-output", "Parse LLM Output", "n8n-nodes-base.code", [2340, -180], {"jsCode": parse_llm_code}, type_version=2),
        node("if-analysis-ok", "IF Analysis OK", "n8n-nodes-base.if", [2600, -180], {"conditions": {"boolean": [{"value1": "={{$json.analysis_ok === true}}", "value2": True}]}}, type_version=1),
        respond("Respond Analysis Failed", [2860, 20]),
        http_request("Get Feishu Tenant Token", "POST", "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal", [2860, -280], token_body),
        http_request("Search Bitable By URL", "POST", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/search'}}", [3120, -280], search_body),
        node("route-duplicate", "Route Manual Duplicate", "n8n-nodes-base.code", [3380, -280], {"jsCode": route_duplicate_code}, type_version=2),
        node("if-duplicate", "IF Duplicate", "n8n-nodes-base.if", [3640, -280], {"conditions": {"boolean": [{"value1": "={{$json.is_duplicate === true}}", "value2": True}]}}, type_version=1),
        respond("Respond Manual Duplicate", [3900, -80]),
        http_request("Create Manual Bitable Record", "POST", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records'}}", [3900, -380], create_record_body),
        node("prepare-manual-created", "Prepare Manual Created", "n8n-nodes-base.code", [4160, -380], {"jsCode": success_code}, type_version=2),
        node("execute-batch-trigger", "Execute Reading Batch Trigger", "n8n-nodes-base.executeWorkflow", [4420, -380], {"workflowId": "03_reading_batch_trigger", "options": {}}, type_version=1),
        node("merge-manual-response", "Merge Manual Response", "n8n-nodes-base.code", [4680, -380], {"jsCode": final_code}, type_version=2),
        respond("Respond Manual Success", [4940, -380]),
    ]
    connections = chain(["Webhook - Feishu Events", "Parse Feishu Message", "IF Challenge or Early Response"])
    add_if(connections, "IF Challenge or Early Response", "Respond Early Manual Status", "Normalize Manual URL")
    connections.update(chain(["Normalize Manual URL", "IF Has URL"]))
    add_if(connections, "IF Has URL", "Fetch Manual Article", "Use Manual Text Content")
    connections.update(chain(["Fetch Manual Article", "Extract Manual Content", "IF Extraction OK"]))
    connections.update(chain(["Use Manual Text Content", "IF Extraction OK"]))
    add_if(connections, "IF Extraction OK", "LLM Content Analysis", "Respond Extraction Failed")
    connections.update(chain(["LLM Content Analysis", "Parse LLM Output", "IF Analysis OK"]))
    add_if(connections, "IF Analysis OK", "Get Feishu Tenant Token", "Respond Analysis Failed")
    connections.update(chain(["Get Feishu Tenant Token", "Search Bitable By URL", "Route Manual Duplicate", "IF Duplicate"]))
    add_if(connections, "IF Duplicate", "Respond Manual Duplicate", "Create Manual Bitable Record")
    connections.update(chain(["Create Manual Bitable Record", "Prepare Manual Created", "Execute Reading Batch Trigger", "Merge Manual Response", "Respond Manual Success"]))
    return {
        "name": "02 Feishu Manual Intake",
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
        "versionId": "template-day2-feishu-manual-intake",
    }


def build_reading_batch_trigger() -> dict[str, Any]:
    select_code = r"""
const records = ($json.data?.items || $json.items || [])
  .filter((record) => {
    const f = record.fields || record;
    return f.reminder_status === 'pending' && !f.reading_batch_id;
  })
  .sort((a, b) => new Date((a.fields || a).collected_at || 0) - new Date((b.fields || b).collected_at || 0));

if (records.length < 5) {
  return [{ json: { batch_triggered: false, pending_count: records.length, selected_records: [] } }];
}
const selected = records.slice(0, 5);
const batchId = 'batch_' + new Date().toISOString().replace(/[-:.TZ]/g, '').slice(0, 14);
return [{ json: { batch_triggered: true, pending_count: records.length, reading_batch_id: batchId, selected_records: selected } }];
"""
    prepare_processing_code = r"""
const selected = $json.selected_records || [];
return selected.map((record) => ({
  json: {
    record_id: record.record_id || record.id,
    reading_batch_id: $json.reading_batch_id,
    fields: {
      reminder_status: 'processing',
      reading_batch_id: $json.reading_batch_id
    }
  }
}));
"""
    card_code = r"""
const selected = $node['Select First 5 Pending'].json.selected_records || [];
const batchId = $node['Select First 5 Pending'].json.reading_batch_id;
const elements = [
  { tag: 'markdown', content: `**新一期 AI 情报阅读清单**\n\n批次：${batchId}\n已累计 5 条值得关注的内容。` }
];
selected.forEach((record, index) => {
  const f = record.fields || record;
  elements.push({
    tag: 'div',
    text: {
      tag: 'lark_md',
      content: `${index + 1}. [${f.title}](${typeof f.url === 'object' ? f.url.link : f.url})\n分类：${f.category}｜优先级：${f.priority}\n摘要：${f.summary}\n产品启发：${f.product_insight}`
    }
  });
});
return [{ json: {
  reading_batch_id: batchId,
  selected_records: selected,
  card: {
    receive_id: $env.FEISHU_RECEIVE_ID,
    msg_type: 'interactive',
    content: JSON.stringify({
      config: { wide_screen_mode: true },
      header: { template: 'blue', title: { tag: 'plain_text', content: 'AI 情报集中阅读提醒' } },
      elements
    })
  }
} }];
"""
    success_updates_code = r"""
const selected = $node['Build Feishu Reading Card'].json.selected_records || [];
const batchId = $node['Build Feishu Reading Card'].json.reading_batch_id;
const now = new Date().toISOString();
return selected.map((record) => ({
  json: {
    record_id: record.record_id || record.id,
    reading_batch_id: batchId,
    fields: {
      reminder_status: 'reminded',
      reminded_at: now,
      reading_batch_id: batchId
    }
  }
}));
"""
    rollback_code = r"""
const selected = $node['Build Feishu Reading Card'].json.selected_records || [];
return selected.map((record) => ({
  json: {
    record_id: record.record_id || record.id,
    fields: {
      reminder_status: 'pending',
      reading_batch_id: null,
      reminded_at: null
    }
  }
}));
"""
    final_success_code = r"""
return [{ json: { batch_triggered: true, reading_batch_id: $node['Build Feishu Reading Card'].json.reading_batch_id, count: 5 } }];
"""
    final_noop_code = r"""
return [{ json: { batch_triggered: false, pending_count: $json.pending_count || 0, reading_batch_id: null } }];
"""
    query_body = """={{ { "filter": { "conjunction": "and", "conditions": [
  { "field_name": "reminder_status", "operator": "is", "value": ["pending"] },
  { "field_name": "reading_batch_id", "operator": "isEmpty", "value": [] }
] }, "page_size": 100 } }}"""
    requery_processing_body = """={{ { "filter": { "conjunction": "and", "conditions": [
  { "field_name": "reminder_status", "operator": "is", "value": ["processing"] },
  { "field_name": "reading_batch_id", "operator": "is", "value": [$node["Select First 5 Pending"].json.reading_batch_id] }
] }, "page_size": 5 } }}"""
    update_body = '={{ { "fields": $json.fields } }}'
    nodes = [
        node("execute-trigger", "Execute Workflow Trigger", "n8n-nodes-base.executeWorkflowTrigger", [0, -120], {}, type_version=1),
        node("schedule-trigger", "Hourly Compensation Trigger", "n8n-nodes-base.scheduleTrigger", [0, 120], {"rule": {"interval": [{"field": "hours", "hoursInterval": 1}]}}, type_version=1.2),
        http_request("Get Feishu Tenant Token", "POST", "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal", [260, 0], '={{ { "app_id": $env.FEISHU_APP_ID, "app_secret": $env.FEISHU_APP_SECRET } }}'),
        http_request("Query Pending Items", "POST", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/search'}}", [520, 0], query_body),
        node("select-first-5-pending", "Select First 5 Pending", "n8n-nodes-base.code", [780, 0], {"jsCode": select_code}, type_version=2),
        node("if-count-gte-5", "IF Count >= 5", "n8n-nodes-base.if", [1040, 0], {"conditions": {"boolean": [{"value1": "={{$json.batch_triggered === true}}", "value2": True}]}}, type_version=1),
        node("return-no-batch", "Return No Batch", "n8n-nodes-base.code", [1300, 180], {"jsCode": final_noop_code}, type_version=2),
        node("prepare-processing-updates", "Prepare Processing Updates", "n8n-nodes-base.code", [1300, -140], {"jsCode": prepare_processing_code}, type_version=2),
        http_request("Mark Selected Processing", "PATCH", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/' + $json.record_id}}", [1560, -140], update_body),
        http_request("Requery Selected Records Before Push", "POST", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/search'}}", [1820, -140], requery_processing_body),
        node("build-feishu-reading-card", "Build Feishu Reading Card", "n8n-nodes-base.code", [2080, -140], {"jsCode": card_code}, type_version=2),
        http_request("Send Feishu Reading Card", "POST", "={{'https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=' + $env.FEISHU_RECEIVE_ID_TYPE}}", [2340, -140], "={{$json.card}}"),
        node("if-send-success", "IF Send Success", "n8n-nodes-base.if", [2600, -140], {"conditions": {"boolean": [{"value1": "={{Boolean($json.data?.message_id || $json.message_id || $json.code === 0)}}", "value2": True}]}}, type_version=1),
        node("prepare-success-updates", "Prepare Success Updates", "n8n-nodes-base.code", [2860, -260], {"jsCode": success_updates_code}, type_version=2),
        http_request("Mark Selected Reminded", "PATCH", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/' + $json.record_id}}", [3120, -260], update_body),
        node("return-batch-success", "Return Batch Success", "n8n-nodes-base.code", [3380, -260], {"jsCode": final_success_code}, type_version=2),
        node("prepare-rollback-updates", "Prepare Rollback Updates", "n8n-nodes-base.code", [2860, 20], {"jsCode": rollback_code}, type_version=2),
        http_request("Rollback Selected Pending", "PATCH", "={{'https://open.feishu.cn/open-apis/bitable/v1/apps/' + $env.FEISHU_BITABLE_BASE_TOKEN + '/tables/' + $env.FEISHU_BITABLE_TABLE_ID + '/records/' + $json.record_id}}", [3120, 20], update_body),
        node("return-batch-failed", "Return Batch Failed", "n8n-nodes-base.code", [3380, 20], {"jsCode": "return [{ json: { batch_triggered: false, error: 'BATCH_SEND_FAILED', rolled_back: true } }];"}, type_version=2),
    ]
    connections = {
        "Execute Workflow Trigger": {"main": [[{"node": "Get Feishu Tenant Token", "type": "main", "index": 0}]]},
        "Hourly Compensation Trigger": {"main": [[{"node": "Get Feishu Tenant Token", "type": "main", "index": 0}]]},
    }
    connections.update(chain(["Get Feishu Tenant Token", "Query Pending Items", "Select First 5 Pending", "IF Count >= 5"]))
    add_if(connections, "IF Count >= 5", "Prepare Processing Updates", "Return No Batch")
    connections.update(chain(["Prepare Processing Updates", "Mark Selected Processing", "Requery Selected Records Before Push", "Build Feishu Reading Card", "Send Feishu Reading Card", "IF Send Success"]))
    add_if(connections, "IF Send Success", "Prepare Success Updates", "Prepare Rollback Updates")
    connections.update(chain(["Prepare Success Updates", "Mark Selected Reminded", "Return Batch Success"]))
    connections.update(chain(["Prepare Rollback Updates", "Rollback Selected Pending", "Return Batch Failed"]))
    return {
        "name": "03 Reading Batch Trigger",
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
        "versionId": "template-day2-reading-batch-trigger",
    }


def fixtures() -> dict[str, Any]:
    horizon_item = {
        "title": "Agent browser workflows add approval checkpoints",
        "url": "https://example.org/agent-browser-workflows?id=42&utm_source=rss",
        "normalized_url": "https://example.org/agent-browser-workflows?id=42",
        "source_name": "Example AI Blog",
        "source_type": "rss",
        "ingestion_type": "auto",
        "summary": "一个 Agent 工作流产品加入浏览器自动化和人工审批节点，降低自动执行带来的误操作风险。",
        "category": "Agent 与开发工具",
        "tags": ["Agent", "工作流", "审批"],
        "priority": "high",
        "product_insight": "在高风险工具调用前加入可解释的审批节点，可以提升用户对自动化 Agent 的信任。",
        "reading_status": "unread",
        "reminder_status": "pending",
        "reading_batch_id": None,
        "reminded_at": None,
        "published_at": "2026-07-26T08:00:00+08:00",
        "collected_at": "2026-07-26T09:00:00+08:00",
        "request_id": "horizon:req_20260726_001",
        "source_item_id": "rss:example-ai-blog:001",
        "prompt_version": "content-analysis-v2",
        "_duplicate_url_sample": {
            "normalized_url": "https://example.org/agent-browser-workflows?id=42",
            "request_id": "horizon:req_20260726_retry",
            "source_item_id": "rss:example-ai-blog:001-retry",
        },
        "_invalid_schema_sample": {
            "title": "Missing required fields",
            "url": "https://example.org/missing",
            "normalized_url": "https://example.org/missing",
            "request_id": "horizon:req_invalid",
        },
        "_feishu_api_samples": {
            "create_record_success": {"code": 0, "data": {"record": {"record_id": "rec_mock_001"}}},
            "write_failed": {"code": 1254045, "msg": "mock bitable write failed"},
            "send_message_success": {"code": 0, "data": {"message_id": "om_mock_001"}},
            "send_message_failed": {"code": 99991663, "msg": "mock message send failed"},
        },
    }
    feishu_event = {
        "schema": "2.0",
        "header": {
            "event_id": "evt_mock_20260726_001",
            "event_type": "im.message.receive_v1",
            "tenant_key": "tenant_mock",
            "create_time": "1785037200000",
            "app_id": "cli_mock_app_id",
        },
        "event": {
            "sender": {"sender_id": {"open_id": "ou_mock_user"}},
            "message": {
                "message_id": "om_mock_message_001",
                "message_type": "text",
                "content": "{\"text\":\"请收纳这篇文章 https://example.org/agent-browser-workflows?id=42&utm_source=chat\"}",
                "chat_type": "p2p",
            },
        },
        "_url_verification_sample": {"challenge": "mock_challenge_value", "token": "mock_token", "type": "url_verification"},
    }
    pending_records = []
    cats = ["Agent 与开发工具", "RAG 与知识库", "AI 产品设计与案例", "大模型动态", "Agent 与开发工具"]
    for idx in range(5):
        pending_records.append(
            {
                "record_id": f"rec_pending_{idx + 1:03d}",
                "fields": {
                    "title": f"Pending AI item {idx + 1}",
                    "url": {"link": f"https://example.org/pending-{idx + 1}", "text": f"Pending AI item {idx + 1}"},
                    "normalized_url": f"https://example.org/pending-{idx + 1}",
                    "source_name": "Fixture Source",
                    "source_type": "rss" if idx < 4 else "manual_link",
                    "ingestion_type": "auto" if idx < 4 else "manual",
                    "summary": f"第 {idx + 1} 条待提醒情报摘要。",
                    "category": cats[idx],
                    "tags": ["AI", "MVP"],
                    "priority": "high" if idx == 0 else "medium",
                    "product_insight": f"第 {idx + 1} 条产品启发。",
                    "reading_status": "unread",
                    "reminder_status": "pending",
                    "reading_batch_id": None,
                    "reminded_at": None,
                    "published_at": f"2026-07-26T0{idx}:00:00+08:00",
                    "collected_at": f"2026-07-26T0{idx + 1}:00:00+08:00",
                    "request_id": f"fixture:req_{idx + 1:03d}",
                    "source_item_id": f"fixture:item_{idx + 1:03d}",
                    "prompt_version": "content-analysis-v2",
                },
            }
        )
    return {
        "horizon_item.json": horizon_item,
        "feishu_message_event.json": feishu_event,
        "five_pending_records.json": {
            "data": {"items": pending_records},
            "_four_pending_records_no_trigger": {"data": {"items": pending_records[:4]}},
            "_push_failure_expected_rollback": {
                "send_message_failed": {"code": 99991663, "msg": "mock message send failed"},
                "expected_record_patch": {"reminder_status": "pending", "reading_batch_id": None, "reminded_at": None},
            },
        },
    }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    WORKFLOWS_DIR.mkdir(parents=True, exist_ok=True)
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    workflows = {
        "01_horizon_auto_ingest.json": build_horizon_auto_ingest(),
        "02_feishu_manual_intake.json": build_feishu_manual_intake(),
        "03_reading_batch_trigger.json": build_reading_batch_trigger(),
    }
    for filename, workflow in workflows.items():
        write_json(WORKFLOWS_DIR / filename, workflow)
    for filename, fixture in fixtures().items():
        write_json(FIXTURES_DIR / filename, fixture)

    (N8N_DIR / "env.example").write_text(
        "\n".join(
            [
                "FEISHU_APP_ID=",
                "FEISHU_APP_SECRET=",
                "FEISHU_BITABLE_BASE_TOKEN=",
                "FEISHU_BITABLE_TABLE_ID=",
                "FEISHU_RECEIVE_ID=",
                "FEISHU_RECEIVE_ID_TYPE=open_id",
                "N8N_WEBHOOK_SECRET=",
                "LLM_API_KEY=",
                "LLM_BASE_URL=https://api.openai.com/v1",
                "LLM_MODEL=",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
