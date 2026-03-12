"""Cost API endpoint integration tests."""

from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.cost import CostGroupItem, CostReport

client = TestClient(app)

MOCK_REPORT = CostReport(
    date_from=datetime(2026, 3, 1, tzinfo=UTC),
    date_to=datetime(2026, 3, 12, tzinfo=UTC),
    total_calls=100,
    total_prompt_tokens=50000,
    total_completion_tokens=10000,
    total_cost=25.0,
    group_by="call_type",
    groups=[
        CostGroupItem(
            name="translate",
            calls=60,
            prompt_tokens=30000,
            completion_tokens=6000,
            total_tokens=36000,
            total_cost=15.0,
            cost_percentage=60.0,
        ),
        CostGroupItem(
            name="summarize",
            calls=40,
            prompt_tokens=20000,
            completion_tokens=4000,
            total_tokens=24000,
            total_cost=10.0,
            cost_percentage=40.0,
        ),
    ],
)

MOCK_EMPTY_REPORT = CostReport(
    date_from=datetime(2026, 3, 1, tzinfo=UTC),
    date_to=datetime(2026, 3, 12, tzinfo=UTC),
    total_calls=0,
    total_prompt_tokens=0,
    total_completion_tokens=0,
    total_cost=0.0,
    group_by=None,
    groups=[],
)

MOCK_PROVIDER_REPORT = CostReport(
    date_from=datetime(2026, 3, 1, tzinfo=UTC),
    date_to=datetime(2026, 3, 12, tzinfo=UTC),
    total_calls=50,
    total_prompt_tokens=25000,
    total_completion_tokens=5000,
    total_cost=12.0,
    group_by="provider",
    groups=[
        CostGroupItem(
            name="minimax",
            calls=30,
            prompt_tokens=15000,
            completion_tokens=3000,
            total_tokens=18000,
            total_cost=7.0,
            cost_percentage=58.3,
        ),
        CostGroupItem(
            name="openai",
            calls=20,
            prompt_tokens=10000,
            completion_tokens=2000,
            total_tokens=12000,
            total_cost=5.0,
            cost_percentage=41.7,
        ),
    ],
)


def test_get_report_returns_200() -> None:
    with patch("src.api.routers.costs.get_cost_report", return_value=MOCK_EMPTY_REPORT):
        response = client.get("/api/v1/costs/report")
    assert response.status_code == 200


def test_get_report_json_structure() -> None:
    with patch("src.api.routers.costs.get_cost_report", return_value=MOCK_REPORT):
        response = client.get("/api/v1/costs/report?group_by=call_type")
    data = response.json()
    assert data["total_calls"] == 100
    assert data["group_by"] == "call_type"
    assert len(data["groups"]) == 2


def test_get_report_with_date_params() -> None:
    with patch("src.api.routers.costs.get_cost_report", return_value=MOCK_REPORT) as mock_fn:
        response = client.get(
            "/api/v1/costs/report?date_from=2026-03-01T00:00:00Z&date_to=2026-03-12T00:00:00Z&group_by=call_type"
        )
    assert response.status_code == 200
    mock_fn.assert_called_once()


def test_get_report_provider_group() -> None:
    with patch("src.api.routers.costs.get_cost_report", return_value=MOCK_PROVIDER_REPORT):
        response = client.get("/api/v1/costs/report?group_by=provider")
    data = response.json()
    assert data["group_by"] == "provider"
    assert len(data["groups"]) == 2
    assert data["groups"][0]["name"] == "minimax"


def test_get_report_snake_case_fields() -> None:
    with patch("src.api.routers.costs.get_cost_report", return_value=MOCK_REPORT):
        response = client.get("/api/v1/costs/report?group_by=call_type")
    data = response.json()
    assert "total_calls" in data
    assert "total_prompt_tokens" in data
    assert "total_completion_tokens" in data
    assert "total_cost" in data
    assert "group_by" in data
    assert "date_from" in data
    assert "date_to" in data
    group = data["groups"][0]
    assert "prompt_tokens" in group
    assert "completion_tokens" in group
    assert "total_tokens" in group
    assert "total_cost" in group
    assert "cost_percentage" in group


def test_get_report_empty_database() -> None:
    with patch("src.api.routers.costs.get_cost_report", return_value=MOCK_EMPTY_REPORT):
        response = client.get("/api/v1/costs/report")
    data = response.json()
    assert data["total_calls"] == 0
    assert data["total_cost"] == 0.0
    assert data["groups"] == []
