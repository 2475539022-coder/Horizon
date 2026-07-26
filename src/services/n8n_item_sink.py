"""Send structured intelligence items to n8n for downstream ingestion."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import os
from typing import Any
from uuid import uuid4

import httpx
from pydantic import ValidationError

from ..ai.intelligence_schema import IntelligenceIngestAnalysis
from ..models import ContentItem, N8NItemSinkConfig
from ..url_normalization import normalize_url_for_identity
from ..url_security import UnsafeURLError, validate_http_url


@dataclass(frozen=True)
class N8NItemSinkResult:
    sent: bool
    status_code: int | None = None
    request_id: str | None = None
    detail: str | None = None
    skipped_reason: str | None = None


def validate_item_for_ingest(item: ContentItem) -> IntelligenceIngestAnalysis:
    """Validate the internal item fields required for intelligence ingestion."""
    return IntelligenceIngestAnalysis.model_validate(
        {
            "is_relevant": item.is_relevant,
            "summary": item.ai_summary,
            "category": item.ai_category,
            "tags": item.ai_tags,
            "priority": item.ai_priority,
            "product_insight": item.ai_product_insight,
            "prompt_version": item.prompt_version,
        }
    )


class N8NItemSink:
    """Posts relevant, schema-valid intelligence items to n8n."""

    def __init__(self, config: N8NItemSinkConfig, client: httpx.AsyncClient | None = None):
        self.config = config
        self._client = client

    def _webhook_url(self) -> str | None:
        value = os.getenv(self.config.url_env, "").strip()
        if not value:
            return None
        parsed = httpx.URL(value)
        if parsed.scheme not in {"http", "https"} or not parsed.host:
            raise ValueError(f"n8n webhook URL in {self.config.url_env} must be http(s)")
        return value

    def _headers(self, request_id: str) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "X-Request-ID": request_id,
        }
        secret = os.getenv(self.config.secret_env, "").strip()
        if secret:
            headers["X-Webhook-Secret"] = secret
        return headers

    def build_payload(self, item: ContentItem, *, request_id: str | None = None) -> dict[str, Any]:
        """Build the n8n payload with public field names only."""
        analysis = validate_item_for_ingest(item)
        url = str(item.url)
        validate_http_url(url)
        normalized_url = normalize_url_for_identity(url)
        collected_at = item.fetched_at or datetime.now(timezone.utc)
        source_name = (
            item.metadata.get("feed_name")
            or item.metadata.get("source_name")
            or item.metadata.get("channel")
            or item.metadata.get("subreddit")
            or item.author
            or item.source_type.value
        )

        return {
            "title": str(item.metadata.get("intelligence_title") or item.title),
            "url": url,
            "normalized_url": normalized_url,
            "source_name": str(source_name),
            "source_type": item.source_type.value,
            "ingestion_type": self.config.input_mode,
            "summary": analysis.summary,
            "category": analysis.category,
            "tags": analysis.tags,
            "priority": analysis.priority,
            "product_insight": analysis.product_insight,
            "reading_status": "unread",
            "reminder_status": "pending",
            "reading_batch_id": None,
            "reminded_at": None,
            "published_at": item.published_at.isoformat(),
            "collected_at": collected_at.isoformat(),
            "request_id": request_id or f"horizon:{uuid4().hex}",
            "source_item_id": item.id,
            "prompt_version": analysis.prompt_version,
        }

    async def send_item(self, item: ContentItem) -> N8NItemSinkResult:
        """Send one item if it satisfies the MVP ingestion rules."""
        if not self.config.enabled:
            return N8NItemSinkResult(sent=False, skipped_reason="disabled")

        try:
            webhook_url = self._webhook_url()
        except Exception as exc:
            return N8NItemSinkResult(sent=False, skipped_reason="invalid_webhook_url", detail=str(exc))
        if not webhook_url:
            return N8NItemSinkResult(sent=False, skipped_reason="missing_webhook_url")

        request_id = f"horizon:{uuid4().hex}"
        try:
            payload = self.build_payload(item, request_id=request_id)
        except (ValidationError, UnsafeURLError, ValueError) as exc:
            return N8NItemSinkResult(
                sent=False,
                request_id=request_id,
                skipped_reason="invalid_item",
                detail=str(exc),
            )

        attempts = self.config.max_retries + 1
        last_detail = None
        client = self._client
        close_client = False
        if client is None:
            client = httpx.AsyncClient(timeout=self.config.timeout_seconds)
            close_client = True

        try:
            for attempt in range(attempts):
                try:
                    response = await client.post(
                        webhook_url,
                        json=payload,
                        headers=self._headers(request_id),
                    )
                    if 200 <= response.status_code < 300:
                        return N8NItemSinkResult(
                            sent=True,
                            status_code=response.status_code,
                            request_id=request_id,
                        )
                    last_detail = response.text[:500]
                except httpx.HTTPError as exc:
                    last_detail = str(exc)

                if attempt < attempts - 1:
                    await asyncio.sleep(2**attempt)

            return N8NItemSinkResult(
                sent=False,
                request_id=request_id,
                detail=last_detail,
            )
        finally:
            if close_client:
                await client.aclose()
