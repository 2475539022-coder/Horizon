import pytest
from pydantic import ValidationError

from src.ai.intelligence_schema import IntelligenceAnalysisResult


def test_relevant_intelligence_schema_accepts_required_fields():
    result = IntelligenceAnalysisResult.model_validate(
        {
            "is_relevant": True,
            "title": "Agent tool approvals",
            "summary": "A coding agent adds explicit tool approval controls.",
            "category": "agent_devtools",
            "tags": ["Coding Agent", "Tool Calling"],
            "priority": "high",
            "product_insight": "The approval flow can reduce user anxiety around autonomous code changes.",
            "rejection_reason": None,
            "prompt_version": "content-analysis-v2",
            "score": 4.0,
            "reason": "Useful but not a broad industry shift.",
        }
    )

    assert result.is_relevant is True
    assert result.category == "agent_devtools"
    assert result.priority == "high"
    assert result.score == 4.0


def test_relevant_intelligence_schema_requires_product_insight():
    with pytest.raises(ValidationError):
        IntelligenceAnalysisResult.model_validate(
            {
                "is_relevant": True,
                "summary": "A model update.",
                "category": "model_updates",
                "tags": ["Model"],
                "priority": "medium",
                "product_insight": "",
                "prompt_version": "content-analysis-v2",
            }
        )


def test_irrelevant_intelligence_schema_requires_rejection_reason():
    with pytest.raises(ValidationError):
        IntelligenceAnalysisResult.model_validate(
            {
                "is_relevant": False,
                "summary": "A generic login page.",
                "category": None,
                "tags": ["Login"],
                "priority": None,
                "product_insight": None,
                "rejection_reason": "",
                "prompt_version": "content-analysis-v2",
                "score": 1,
            }
        )
