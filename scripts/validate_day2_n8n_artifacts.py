"""Offline validation for Day 2 n8n workflow templates and fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
N8N_DIR = ROOT / "n8n"
WORKFLOWS_DIR = N8N_DIR / "workflows"
FIXTURES_DIR = N8N_DIR / "fixtures"

REQUIRED_WORKFLOWS = [
    "01_horizon_auto_ingest.json",
    "02_feishu_manual_intake.json",
    "03_reading_batch_trigger.json",
]
REQUIRED_FIXTURES = [
    "horizon_item.json",
    "feishu_message_event.json",
    "five_pending_records.json",
]
REQUIRED_FIELDS = [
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
REQUIRED_ENV = [
    "FEISHU_APP_ID",
    "FEISHU_APP_SECRET",
    "FEISHU_BITABLE_BASE_TOKEN",
    "FEISHU_BITABLE_TABLE_ID",
    "FEISHU_RECEIVE_ID",
    "FEISHU_RECEIVE_ID_TYPE",
    "N8N_WEBHOOK_SECRET",
    "LLM_API_KEY",
    "LLM_BASE_URL",
    "LLM_MODEL",
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def check_workflow_json() -> list[str]:
    messages = []
    for filename in REQUIRED_WORKFLOWS:
        path = WORKFLOWS_DIR / filename
        workflow = load_json(path)
        nodes = workflow.get("nodes", [])
        node_names = {node["name"] for node in nodes}
        assert_true(nodes, f"{filename} has no nodes")
        assert_true(isinstance(workflow.get("connections"), dict), f"{filename} missing connections")

        for source, groups in workflow["connections"].items():
            assert_true(source in node_names, f"{filename} connection source missing: {source}")
            for output_group in groups.get("main", []):
                for target in output_group:
                    assert_true(target["node"] in node_names, f"{filename} connection target missing: {target['node']}")

        serialized = json.dumps(workflow, ensure_ascii=False)
        assert_true("FEISHU_APP_ID" in serialized, f"{filename} does not reference FEISHU_APP_ID")
        assert_true("FEISHU_BITABLE_BASE_TOKEN" in serialized, f"{filename} does not reference base token env")
        assert_true("credentials" not in workflow, f"{filename} should not bind credentials")
        assert_true("credentialId" not in serialized, f"{filename} contains a credential ID-like key")
        messages.append(f"{filename}: JSON readable, {len(nodes)} nodes, connections valid")
    return messages


def check_fixture_contracts() -> list[str]:
    messages = []
    for filename in REQUIRED_FIXTURES:
        load_json(FIXTURES_DIR / filename)
        messages.append(f"{filename}: JSON readable")

    horizon = load_json(FIXTURES_DIR / "horizon_item.json")
    for field in REQUIRED_FIELDS:
        assert_true(field in horizon, f"horizon_item missing field: {field}")
    assert_true(horizon["normalized_url"] == horizon["_duplicate_url_sample"]["normalized_url"], "duplicate URL sample must share normalized_url")
    invalid = horizon["_invalid_schema_sample"]
    assert_true("summary" not in invalid and "category" not in invalid, "invalid schema sample should miss required fields")

    feishu = load_json(FIXTURES_DIR / "feishu_message_event.json")
    assert_true(feishu["header"]["event_id"], "feishu event missing event_id")
    assert_true(feishu["event"]["message"]["message_type"] == "text", "feishu event must be text message")
    assert_true("_url_verification_sample" in feishu, "feishu fixture missing URL verification sample")

    pending = load_json(FIXTURES_DIR / "five_pending_records.json")
    records = pending["data"]["items"]
    assert_true(len(records) == 5, "five_pending_records must contain exactly 5 records")
    for record in records:
        fields = record["fields"]
        for field in REQUIRED_FIELDS:
            assert_true(field in fields, f"pending record missing field: {field}")
        assert_true(fields["reminder_status"] == "pending", "pending fixture record must be pending")
        assert_true(fields["reading_batch_id"] is None, "pending fixture record must have empty reading_batch_id")
    assert_true(len(pending["_four_pending_records_no_trigger"]["data"]["items"]) == 4, "four-record no-trigger sample must have 4 records")
    assert_true(pending["_push_failure_expected_rollback"]["expected_record_patch"]["reminder_status"] == "pending", "rollback sample must restore pending")
    messages.append("fixtures: required data contract, duplicate, invalid schema, 4/5 trigger, rollback samples valid")
    return messages


def check_branch_logic() -> list[str]:
    messages = []
    wf1 = load_json(WORKFLOWS_DIR / "01_horizon_auto_ingest.json")
    wf2 = load_json(WORKFLOWS_DIR / "02_feishu_manual_intake.json")
    wf3 = load_json(WORKFLOWS_DIR / "03_reading_batch_trigger.json")
    text1 = json.dumps(wf1, ensure_ascii=False)
    text2 = json.dumps(wf2, ensure_ascii=False)
    text3 = json.dumps(wf3, ensure_ascii=False)

    assert_true("X-Webhook-Secret" in text1 or "x-webhook-secret" in text1, "workflow 01 must validate shared secret")
    assert_true("normalized_url" in text1 and "source_item_id" in text1 and "request_id" in text1, "workflow 01 must check idempotency keys")
    assert_true("Execute Reading Batch Trigger" in text1, "workflow 01 must call shared batch workflow")

    assert_true("challenge" in text2, "workflow 02 must handle Feishu challenge")
    assert_true("event_id" in text2, "workflow 02 must use event_id")
    assert_true("IF Has URL" in text2 and "Use Manual Text Content" in text2, "workflow 02 must support URL and plain text branches")
    assert_true("content-analysis-v2" in text2, "workflow 02 must record content-analysis-v2")
    assert_true("Execute Reading Batch Trigger" in text2, "workflow 02 must call shared batch workflow")

    assert_true("IF Count >= 5" in text3, "workflow 03 must branch on count >= 5")
    assert_true("processing" in text3, "workflow 03 must mark processing before push")
    assert_true("Requery Selected Records Before Push" in text3, "workflow 03 must requery before push")
    assert_true("Rollback Selected Pending" in text3, "workflow 03 must include rollback branch")
    assert_true("reminded_at" in text3 and "reminded" in text3, "workflow 03 must mark reminded on success")
    messages.append("branch logic: duplicate, invalid schema, shared batch, 4/5 trigger, processing, rollback branches present")
    return messages


def check_env_example() -> list[str]:
    content = (N8N_DIR / "env.example").read_text(encoding="utf-8")
    for key in REQUIRED_ENV:
        assert_true(f"{key}=" in content, f"env.example missing {key}")
    return ["env.example: all required variables present"]


def main() -> None:
    messages = []
    messages.extend(check_workflow_json())
    messages.extend(check_fixture_contracts())
    messages.extend(check_branch_logic())
    messages.extend(check_env_example())
    for message in messages:
        print(f"OK {message}")
    print("OK Day 2 n8n artifact validation passed")


if __name__ == "__main__":
    main()
