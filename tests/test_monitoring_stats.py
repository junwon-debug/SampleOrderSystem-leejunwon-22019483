"""Tests for monitoring_stats pure functions (SPEC.md §3.5)."""

from sample_order_system.models.monitoring_stats import (
    order_counts_by_status,
    order_total_for_sample,
    remaining_pct,
    stock_report,
    stock_status,
)
from sample_order_system.models.order import Order
from sample_order_system.models.sample import Sample


def _order(sample_id="S-001", status="RESERVED", quantity=10, order_id="O-1"):
    return Order(
        order_id=order_id,
        sample_id=sample_id,
        customer_name="cust",
        quantity=quantity,
        status=status,
        created_at="2026-07-15T00:00:00+00:00",
    )


def _sample(sample_id="S-001", name="Sample", stock=0):
    return Sample(
        id=sample_id,
        name=name,
        avg_production_time_min=1.0,
        yield_=0.9,
        stock=stock,
    )


class TestOrderCountsByStatus:
    def test_counts_each_tracked_status_accurately(self):
        orders = [
            _order(status="RESERVED", order_id="O-1"),
            _order(status="RESERVED", order_id="O-2"),
            _order(status="CONFIRMED", order_id="O-3"),
            _order(status="PRODUCING", order_id="O-4"),
            _order(status="RELEASE", order_id="O-5"),
            _order(status="RELEASE", order_id="O-6"),
        ]

        counts = order_counts_by_status(orders)

        assert counts == {"RESERVED": 2, "CONFIRMED": 1, "PRODUCING": 1, "RELEASE": 2}

    def test_excludes_rejected_orders_from_counts(self):
        orders = [
            _order(status="RESERVED", order_id="O-1"),
            _order(status="REJECTED", order_id="O-2"),
        ]

        counts = order_counts_by_status(orders)

        assert counts["RESERVED"] == 1
        assert "REJECTED" not in counts

    def test_zero_count_status_still_present_as_zero(self):
        orders = [_order(status="RESERVED", order_id="O-1")]

        counts = order_counts_by_status(orders)

        assert counts["CONFIRMED"] == 0
        assert counts["PRODUCING"] == 0
        assert counts["RELEASE"] == 0

    def test_empty_orders_gives_all_zero_counts(self):
        counts = order_counts_by_status([])

        assert counts == {"RESERVED": 0, "CONFIRMED": 0, "PRODUCING": 0, "RELEASE": 0}


class TestOrderTotalForSample:
    def test_sums_reserved_producing_confirmed_quantities_for_sample(self):
        orders = [
            _order(sample_id="S-001", status="RESERVED", quantity=10, order_id="O-1"),
            _order(sample_id="S-001", status="PRODUCING", quantity=20, order_id="O-2"),
            _order(sample_id="S-001", status="CONFIRMED", quantity=30, order_id="O-3"),
        ]

        total = order_total_for_sample("S-001", orders)

        assert total == 60

    def test_excludes_release_and_rejected_orders(self):
        orders = [
            _order(sample_id="S-001", status="RESERVED", quantity=10, order_id="O-1"),
            _order(sample_id="S-001", status="RELEASE", quantity=100, order_id="O-2"),
            _order(sample_id="S-001", status="REJECTED", quantity=100, order_id="O-3"),
        ]

        total = order_total_for_sample("S-001", orders)

        assert total == 10

    def test_excludes_orders_for_other_samples(self):
        orders = [
            _order(sample_id="S-001", status="RESERVED", quantity=10, order_id="O-1"),
            _order(sample_id="S-002", status="RESERVED", quantity=999, order_id="O-2"),
        ]

        total = order_total_for_sample("S-001", orders)

        assert total == 10

    def test_returns_zero_when_no_valid_orders_for_sample(self):
        orders = [_order(sample_id="S-002", status="RESERVED", quantity=10, order_id="O-1")]

        total = order_total_for_sample("S-001", orders)

        assert total == 0


class TestStockStatus:
    def test_zero_stock_and_zero_order_total_is_depleted(self):
        assert stock_status(0, 0) == "고갈"

    def test_zero_stock_and_positive_order_total_is_depleted(self):
        assert stock_status(0, 50) == "고갈"

    def test_positive_stock_and_zero_order_total_is_sufficient(self):
        assert stock_status(1, 0) == "여유"

    def test_stock_equal_to_order_total_is_sufficient(self):
        assert stock_status(50, 50) == "여유"

    def test_stock_one_less_than_order_total_is_low(self):
        assert stock_status(49, 50) == "부족"

    def test_stock_greater_than_order_total_is_sufficient(self):
        assert stock_status(100, 50) == "여유"


class TestRemainingPct:
    def test_order_total_below_500_uses_500_as_denominator(self):
        assert remaining_pct(480, 200) == 96.0

    def test_order_total_at_or_above_500_uses_order_total_as_denominator(self):
        assert remaining_pct(250, 1000) == 25.0

    def test_zero_stock_is_zero_percent(self):
        assert remaining_pct(0, 200) == 0.0

    def test_can_exceed_100_percent_without_clamping(self):
        assert remaining_pct(910, 200) == 182.0


class TestStockReport:
    def test_produces_entry_per_sample_preserving_input_order(self):
        samples = [
            _sample(sample_id="S-002", name="Second", stock=220),
            _sample(sample_id="S-001", name="First", stock=480),
        ]
        orders = [
            _order(sample_id="S-001", status="RESERVED", quantity=200, order_id="O-1"),
            _order(sample_id="S-002", status="CONFIRMED", quantity=500, order_id="O-2"),
        ]

        report = stock_report(samples, orders)

        assert [entry["sample"].id for entry in report] == ["S-002", "S-001"]

        second = report[0]
        assert second["stock"] == 220
        assert second["status"] == "부족"
        assert second["remaining_pct"] == 44.0

        first = report[1]
        assert first["stock"] == 480
        assert first["status"] == "여유"
        assert first["remaining_pct"] == 96.0
