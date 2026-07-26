from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from types import SimpleNamespace

import httpx

from src.models import ContentItem, N8NItemSinkConfig, SourceType
from src.orchestrator import HorizonOrchestrator
from src.services.n8n_item_sink import N8NItemSink, N8NItemSinkResult


NOW = datetime(2026, 7, 25, 12, 0, tzinfo=timezone.utc)


def make_item(**overrides) -> ContentItem:
    data = {
        "id": "rss:test-feed:item-1",
        "source_type": SourceType.RSS,
        "title": "Agent workflow update",
        "url": "https://Example.com/story/?utm_source=newsletter&id=42#section",
        "content": "A coding agent added safer workflow controls.",
        "author": "Example Author",
        "published_at": NOW,
        "fetched_at": NOW,
        "metadata": {"feed_name": "Example Feed"},
        "ai_score": 3.0,
        "ai_summary": "A coding agent added safer workflow controls.",
        "ai_tags": ["Coding Agent", "Workflow"],
        "is_relevant": True,
        "ai_category": "agent_devtools",
        "ai_priority": "high",
        "ai_product_insight": "Approval checkpoints can make autonomous workflows easier to trust.",
        "prompt_version": "content-analysis-v2",
    }
    data.update(overrides)
    return ContentItem(**data)


def test_build_payload_maps_internal_ai_fields_to_public_fields():
    sink = N8NItemSink(N8NItemSinkConfig(enabled=True))
    payload = sink.build_payload(make_item(), request_id="req-1")

    assert payload["request_id"] == "req-1"
    assert payload["source_item_id"] == "rss:test-feed:item-1"
    assert payload["source_name"] == "Example Feed"
    assert payload["source_type"] == "rss"
    assert payload["ingestion_type"] == "auto"
    assert payload["normalized_url"] == "https://example.com/story?id=42"
    assert payload["summary"] == "A coding agent added safer workflow controls."
    assert payload["category"] == "agent_devtools"
    assert payload["tags"] == ["Coding Agent", "Workflow"]
    assert payload["priority"] == "high"
    assert payload["product_insight"] == "Approval checkpoints can make autonomous workflows easier to trust."
    assert payload["prompt_version"] == "content-analysis-v2"
    assert "ai_category" not in payload
    assert "ai_priority" not in payload


def test_irrelevant_item_is_not_sent(monkeypatch):
    monkeypatch.setenv("N8N_HORIZON_ITEM_WEBHOOK_URL", "https://n8n.example/webhook")
    requests = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"status": "created"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sink = N8NItemSink(N8NItemSinkConfig(enabled=True), client=client)

    result = asyncio.run(sink.send_item(make_item(is_relevant=False)))

    asyncio.run(client.aclose())
    assert result.sent is False
    assert result.skipped_reason == "invalid_item"
    assert requests == []


def test_send_item_posts_secret_header_and_payload(monkeypatch):
    monkeypatch.setenv("N8N_HORIZON_ITEM_WEBHOOK_URL", "https://n8n.example/webhook")
    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "secret-value")
    requests = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"status": "created"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sink = N8NItemSink(N8NItemSinkConfig(enabled=True), client=client)

    result = asyncio.run(sink.send_item(make_item()))

    asyncio.run(client.aclose())
    assert result.sent is True
    assert len(requests) == 1
    assert requests[0].headers["X-Webhook-Secret"] == "secret-value"
    assert requests[0].headers["X-Request-ID"].startswith("horizon:")
    payload = json.loads(requests[0].content.decode("utf-8"))
    assert payload["category"] == "agent_devtools"
    assert payload["reading_status"] == "unread"
    assert payload["reminder_status"] == "pending"
    assert payload["reading_batch_id"] is None


def test_orchestrator_intelligence_ingest_does_not_require_score_threshold():
    item = make_item(ai_score=1.0)
    sent_items = []

    class FakeSink:
        async def send_item(self, candidate):
            sent_items.append(candidate)
            return N8NItemSinkResult(sent=True)

    orchestrator = object.__new__(HorizonOrchestrator)
    orchestrator.n8n_item_sink = FakeSink()
    orchestrator.console = SimpleNamespace(print=lambda *args, **kwargs: None)

    asyncio.run(orchestrator._send_intelligence_items([item]))

    assert sent_items == [item]
