"""Cost schema serialization tests."""

from datetime import UTC, datetime

from src.schemas.cost import CostGroupItem, CostReport


class TestCostGroupItem:
    """CostGroupItem serialization tests."""

    def test_serialize_deserialize(self) -> None:
        item = CostGroupItem(
            name="translate",
            calls=42,
            prompt_tokens=10000,
            completion_tokens=2000,
            total_tokens=12000,
            total_cost=5.25,
            cost_percentage=60.0,
        )
        data = item.model_dump()
        assert data["name"] == "translate"
        assert data["calls"] == 42
        assert data["prompt_tokens"] == 10000
        assert data["completion_tokens"] == 2000
        assert data["total_tokens"] == 12000
        assert data["total_cost"] == 5.25
        assert data["cost_percentage"] == 60.0

        restored = CostGroupItem.model_validate(data)
        assert restored == item


class TestCostReport:
    """CostReport serialization tests."""

    def test_full_structure(self) -> None:
        report = CostReport(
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
        data = report.model_dump()
        assert data["total_calls"] == 100
        assert data["group_by"] == "call_type"
        assert len(data["groups"]) == 2

    def test_empty_groups(self) -> None:
        report = CostReport(
            date_from=datetime(2026, 3, 1, tzinfo=UTC),
            date_to=datetime(2026, 3, 12, tzinfo=UTC),
            total_calls=10,
            total_prompt_tokens=5000,
            total_completion_tokens=1000,
            total_cost=3.0,
            group_by=None,
            groups=[],
        )
        data = report.model_dump()
        assert data["groups"] == []
        assert data["group_by"] is None

    def test_group_by_none(self) -> None:
        report = CostReport(
            date_from=datetime(2026, 3, 1, tzinfo=UTC),
            date_to=datetime(2026, 3, 12, tzinfo=UTC),
            total_calls=0,
            total_prompt_tokens=0,
            total_completion_tokens=0,
            total_cost=0.0,
            group_by=None,
            groups=[],
        )
        data = report.model_dump()
        assert data["group_by"] is None
