"""Tests for next_order_id() ORD-YYYYMMDD-XXXX generation (Phase3-PLAN §3-1)."""

from datetime import date

from sample_order_system.models.order_id import next_order_id


def test_next_order_id_starts_at_0001_when_no_existing_orders_for_date():
    today = date(2026, 4, 16)

    result = next_order_id([], today)

    assert result == "ORD-20260416-0001"


def test_next_order_id_increments_seq_for_same_date():
    today = date(2026, 4, 16)
    existing = ["ORD-20260416-0001", "ORD-20260416-0002"]

    result = next_order_id(existing, today)

    assert result == "ORD-20260416-0003"


def test_next_order_id_ignores_other_dates():
    today = date(2026, 4, 16)
    existing = ["ORD-20260415-0009", "ORD-20260417-0005"]

    result = next_order_id(existing, today)

    assert result == "ORD-20260416-0001"


def test_next_order_id_handles_gaps_by_using_max_plus_one():
    today = date(2026, 4, 16)
    existing = ["ORD-20260416-0001", "ORD-20260416-0003"]

    result = next_order_id(existing, today)

    assert result == "ORD-20260416-0004"


def test_next_order_id_pads_seq_to_four_digits():
    today = date(2026, 4, 16)
    existing = [f"ORD-20260416-{i:04d}" for i in range(1, 10)]

    result = next_order_id(existing, today)

    assert result == "ORD-20260416-0010"
