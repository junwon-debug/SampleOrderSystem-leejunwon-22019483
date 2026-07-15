"""Tests for evaluate_allocation() pure FIFO stock allocation function (SPEC.md §3.4.1)."""

import pytest

from sample_order_system.models.fifo_allocation import evaluate_allocation
from sample_order_system.models.order import OrderStatus


def test_confirms_when_current_stock_alone_covers_order():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=20,
        queued_production_qty=0,
        preceding_unfulfilled_qty=0,
        yield_=0.9,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.CONFIRMED
    assert result.shortage_qty == 0
    assert result.actual_production_qty == 0
    assert result.estimated_production_minutes == 0.0


def test_producing_with_no_new_queue_entry_when_stock_plus_queued_production_covers_order_but_physical_stock_alone_is_insufficient():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=5,
        queued_production_qty=5,
        preceding_unfulfilled_qty=0,
        yield_=0.9,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.PRODUCING
    assert result.shortage_qty == 0
    assert result.actual_production_qty == 0


def test_confirms_at_exact_boundary_available_equals_required():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=10,
        queued_production_qty=0,
        preceding_unfulfilled_qty=0,
        yield_=0.9,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.CONFIRMED
    assert result.shortage_qty == 0


def test_confirms_only_when_physical_stock_alone_minus_preceding_demand_covers_order():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=10,
        queued_production_qty=0,
        preceding_unfulfilled_qty=0,
        yield_=0.9,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.CONFIRMED
    assert result.shortage_qty == 0
    assert result.actual_production_qty == 0


def test_does_not_confirm_immediately_when_only_queued_production_not_yet_physical_stock_would_cover_order():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=0,
        queued_production_qty=10,
        preceding_unfulfilled_qty=0,
        yield_=0.9,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.PRODUCING
    assert result.shortage_qty == 0
    assert result.actual_production_qty == 0


def test_producing_when_shortage_remains_after_stock_and_queue():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=2,
        queued_production_qty=3,
        preceding_unfulfilled_qty=0,
        yield_=1.0,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.PRODUCING
    assert result.shortage_qty == 5
    assert result.actual_production_qty == 5


def test_shortage_increases_with_preceding_unfulfilled_demand():
    # current stock alone (10) would look sufficient for the new order (10),
    # but preceding CONFIRMED/PRODUCING demand (8) consumes it first.
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=10,
        queued_production_qty=0,
        preceding_unfulfilled_qty=8,
        yield_=1.0,
        avg_production_time_min=1.0,
    )

    assert result.new_status == OrderStatus.PRODUCING
    assert result.shortage_qty == 8
    assert result.actual_production_qty == 8


def test_actual_production_qty_uses_ceil_division_with_fractional_yield():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=0,
        queued_production_qty=0,
        preceding_unfulfilled_qty=0,
        yield_=0.4,
        avg_production_time_min=1.0,
    )

    assert result.shortage_qty == 10
    # ceil(10 / 0.4) = ceil(25.0) = 25
    assert result.actual_production_qty == 25


def test_actual_production_qty_no_rounding_needed_when_yield_is_one():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=0,
        queued_production_qty=0,
        preceding_unfulfilled_qty=0,
        yield_=1.0,
        avg_production_time_min=1.0,
    )

    assert result.actual_production_qty == 10


def test_estimated_minutes_equals_avg_time_times_actual_production_qty():
    result = evaluate_allocation(
        order_quantity=10,
        current_stock=0,
        queued_production_qty=0,
        preceding_unfulfilled_qty=0,
        yield_=0.5,
        avg_production_time_min=2.5,
    )

    assert result.actual_production_qty == 20
    assert result.estimated_production_minutes == 50.0


def test_raises_value_error_when_yield_is_zero_or_negative():
    with pytest.raises(ValueError):
        evaluate_allocation(
            order_quantity=10,
            current_stock=0,
            queued_production_qty=0,
            preceding_unfulfilled_qty=0,
            yield_=0,
            avg_production_time_min=1.0,
        )

    with pytest.raises(ValueError):
        evaluate_allocation(
            order_quantity=10,
            current_stock=0,
            queued_production_qty=0,
            preceding_unfulfilled_qty=0,
            yield_=-0.1,
            avg_production_time_min=1.0,
        )
