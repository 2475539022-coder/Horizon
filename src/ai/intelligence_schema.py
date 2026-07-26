"""Structured schema for AI intelligence item analysis."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


IntelligenceCategory = Literal[
    "model_updates",
    "agent_devtools",
    "rag_knowledge",
    "ai_product_cases",
]
IntelligencePriority = Literal["high", "medium", "low"]


class IntelligenceAnalysisResult(BaseModel):
    """Validated structured result for AI intelligence assistant ingestion."""

    is_relevant: bool
    title: str | None = None
    summary: str = Field(min_length=1)
    category: IntelligenceCategory | None = None
    tags: list[str] = Field(default_factory=list, min_length=1, max_length=3)
    priority: IntelligencePriority | None = None
    product_insight: str | None = None
    rejection_reason: str | None = None
    prompt_version: str
    score: float | None = Field(default=None, ge=0, le=10, allow_inf_nan=False)
    reason: str | None = None

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        normalized = [tag.strip() for tag in tags if tag and tag.strip()]
        if not normalized:
            raise ValueError("tags must include at least one non-empty tag")
        if len(normalized) > 3:
            raise ValueError("tags must include at most three tags")
        return normalized

    @model_validator(mode="after")
    def validate_relevance_fields(self) -> "IntelligenceAnalysisResult":
        if self.is_relevant:
            if self.category is None:
                raise ValueError("category is required when is_relevant is true")
            if self.priority is None:
                raise ValueError("priority is required when is_relevant is true")
            if not self.product_insight or not self.product_insight.strip():
                raise ValueError("product_insight is required when is_relevant is true")
        elif not self.rejection_reason or not self.rejection_reason.strip():
            raise ValueError("rejection_reason is required when is_relevant is false")
        return self


class IntelligenceIngestAnalysis(BaseModel):
    """Internal item fields required before sending to n8n."""

    is_relevant: Literal[True]
    summary: str = Field(min_length=1)
    category: IntelligenceCategory
    tags: list[str] = Field(min_length=1, max_length=3)
    priority: IntelligencePriority
    product_insight: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
