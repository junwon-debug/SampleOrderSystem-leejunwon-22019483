"""Tests for ProductionLineService (SPEC.md §3.6, §3.4.1) — unit-by-unit
incremental production model + FIFO cascade confirmation (Phase 5 PLAN §5)."""

from datetime import datetime, timedelta, timezone

import pytest

from sample_order_system.models.order import OrderRepository, OrderStatus
from sample_order_system.models.production_line_service import ProductionLineService
from sample_order_system.models.production_queue import ProductionQueueRepository
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def order_repo(tmp_path):
    return OrderRepository(JsonFileStore(tmp_path / "orders.json"))


@pytest.fixture
def sample_repo(tmp_path):
    return SampleRepository(JsonFileStore(tmp_path / "samples.json"))


@pytest.fixture
def queue_repo(tmp_path):
    return ProductionQueueRepository(JsonFileStore(tmp_path / "production_queue.json"))


T0 = datetime(2026, 7, 15, 9, 0, 0, tzinfo=timezone.utc)


def _make_sample(sample_repo, sample_id="S-001", stock=0, yield_=1.0, avg_time=1.0):
    return sample_repo.create(
        name="SiC 파워기판-6인치",
        avg_production_time_min=avg_time,
        yield_=yield_,
        stock=stock,
        id=sample_id,
    )


def _make_service(order_repo, sample_repo, queue_repo, now):
    return ProductionLineService(queue_repo, order_repo, sample_repo, now_fn=lambda: now)


def test_process_starts_first_waiting_entry_when_line_idle(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, avg_time=1.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    service = _make_service(order_repo, sample_repo, queue_repo, T0)

    service.process()

    entry = queue_repo.get_by_order_id("ORD-1")
    assert entry.status == "IN_PROGRESS"
    assert entry.started_at == T0.isoformat()
    assert entry.total_production_minutes == 3.0
    assert entry.estimated_completion_at == (T0 + timedelta(minutes=3)).isoformat()


def test_process_does_nothing_when_next_unit_not_yet_due(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, avg_time=10.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    service = _make_service(order_repo, sample_repo, queue_repo, T0)
    service.process()

    service_later = _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=5))
    service_later.process()

    entry = queue_repo.get_by_order_id("ORD-1")
    assert entry.units_produced == 0
    assert sample_repo.get_by_id("S-001").stock == 0


def test_process_completes_one_unit_and_increases_stock_by_one_when_unit_due(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    assert sample_repo.get_by_id("S-001").stock == 1


def test_process_keeps_entry_in_queue_with_incremented_units_produced_when_not_fully_done(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    entry = queue_repo.get_by_order_id("ORD-1")
    assert entry is not None
    assert entry.units_produced == 1
    assert entry.status == "IN_PROGRESS"


def test_process_deletes_entry_when_last_unit_completes(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, avg_time=10.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    assert queue_repo.get_by_order_id("ORD-1") is None
    assert sample_repo.get_by_id("S-001").stock == 1


def test_process_starts_next_waiting_entry_immediately_after_previous_entry_fully_completes(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    queue_repo.create(order_id="ORD-2", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    entry2 = queue_repo.get_by_order_id("ORD-2")
    assert entry2.status == "IN_PROGRESS"
    assert entry2.started_at == (T0 + timedelta(minutes=10)).isoformat()


def test_process_handles_multiple_units_completing_in_a_single_call_when_now_far_in_future(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=25)).process()

    assert sample_repo.get_by_id("S-001").stock == 2
    entry = queue_repo.get_by_order_id("ORD-1")
    assert entry.units_produced == 2


def test_process_handles_multiple_entries_completing_in_a_single_call(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    queue_repo.create(order_id="ORD-2", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=25)).process()

    assert queue_repo.get_by_order_id("ORD-1") is None
    assert queue_repo.get_by_order_id("ORD-2") is None
    assert sample_repo.get_by_id("S-001").stock == 2


def test_process_is_noop_when_queue_empty(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo)
    service = _make_service(order_repo, sample_repo, queue_repo, T0)

    service.process()  # should not raise

    assert queue_repo.list_all() == []


def test_total_production_minutes_and_estimated_completion_at_computed_on_start(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=0.8)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=54, actual_production_qty=54)
    service = _make_service(order_repo, sample_repo, queue_repo, T0)

    service.process()

    entry = queue_repo.get_by_order_id("ORD-1")
    assert entry.total_production_minutes == pytest.approx(43.2)
    assert entry.estimated_completion_at == (T0 + timedelta(minutes=43.2)).isoformat()


def test_cascade_confirms_single_producing_order_when_stock_covers_it_after_one_unit(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-001", customer_name="ACME", quantity=1, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.PRODUCING)
    queue_repo.create(order_id="ORD-A", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    assert order_repo.get_by_id("ORD-A").status == OrderStatus.CONFIRMED.value


def test_cascade_confirms_multiple_producing_orders_in_approved_at_order_when_stock_covers_all(
    order_repo, sample_repo, queue_repo, mocker
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    mocker.patch(
        "sample_order_system.models.order.datetime",
        **{"now.return_value": T0 - timedelta(minutes=20)},
    )
    order_repo.create(sample_id="S-001", customer_name="A", quantity=1, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.PRODUCING)

    mocker.patch(
        "sample_order_system.models.order.datetime",
        **{"now.return_value": T0 - timedelta(minutes=10)},
    )
    order_repo.create(sample_id="S-001", customer_name="B", quantity=1, order_id="ORD-B")
    order_repo.transition_status("ORD-B", OrderStatus.PRODUCING)

    queue_repo.create(order_id="ORD-Q", sample_id="S-001", shortage_qty=2, actual_production_qty=2)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=20)).process()

    assert order_repo.get_by_id("ORD-A").status == OrderStatus.CONFIRMED.value
    assert order_repo.get_by_id("ORD-B").status == OrderStatus.CONFIRMED.value


def test_cascade_stops_at_first_producing_order_whose_demand_not_yet_covered_no_skip_ahead(
    order_repo, sample_repo, queue_repo, mocker
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    mocker.patch(
        "sample_order_system.models.order.datetime",
        **{"now.return_value": T0 - timedelta(minutes=20)},
    )
    order_repo.create(sample_id="S-001", customer_name="A", quantity=5, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.PRODUCING)

    mocker.patch(
        "sample_order_system.models.order.datetime",
        **{"now.return_value": T0 - timedelta(minutes=10)},
    )
    order_repo.create(sample_id="S-001", customer_name="B", quantity=1, order_id="ORD-B")
    order_repo.transition_status("ORD-B", OrderStatus.PRODUCING)

    queue_repo.create(order_id="ORD-Q", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    assert order_repo.get_by_id("ORD-A").status == OrderStatus.PRODUCING.value
    assert order_repo.get_by_id("ORD-B").status == OrderStatus.PRODUCING.value


def test_cascade_only_considers_same_sample_orders(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, sample_id="S-001", avg_time=10.0, stock=0)
    _make_sample(sample_repo, sample_id="S-002", avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-002", customer_name="A", quantity=1, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.PRODUCING)
    queue_repo.create(order_id="ORD-Q", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    assert order_repo.get_by_id("ORD-A").status == OrderStatus.PRODUCING.value
    assert sample_repo.get_by_id("S-001").stock == 1
    assert sample_repo.get_by_id("S-002").stock == 0


def test_cascade_runs_after_every_single_unit_not_only_after_entry_completion(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-001", customer_name="A", quantity=2, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.PRODUCING)
    queue_repo.create(order_id="ORD-Q", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    # after 2 of 3 units complete (20 min), ORD-A's demand (2) should already be covered
    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=20)).process()

    assert order_repo.get_by_id("ORD-A").status == OrderStatus.CONFIRMED.value
    entry = queue_repo.get_by_order_id("ORD-Q")
    assert entry is not None
    assert entry.units_produced == 2


def test_cascade_does_not_confirm_producing_order_when_stock_already_reserved_by_confirmed_order(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-001", customer_name="A", quantity=2, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.CONFIRMED)
    order_repo.create(sample_id="S-001", customer_name="B", quantity=2, order_id="ORD-B")
    order_repo.transition_status("ORD-B", OrderStatus.PRODUCING)
    queue_repo.create(order_id="ORD-B", sample_id="S-001", shortage_qty=2, actual_production_qty=2)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=20)).process()

    assert sample_repo.get_by_id("S-001").stock == 2
    assert order_repo.get_by_id("ORD-B").status == OrderStatus.PRODUCING.value


def test_cascade_confirms_producing_order_once_stock_covers_both_confirmed_reservation_and_it(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-001", customer_name="A", quantity=2, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.CONFIRMED)
    order_repo.create(sample_id="S-001", customer_name="B", quantity=2, order_id="ORD-B")
    order_repo.transition_status("ORD-B", OrderStatus.PRODUCING)
    queue_repo.create(order_id="ORD-B", sample_id="S-001", shortage_qty=4, actual_production_qty=4)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=40)).process()

    assert sample_repo.get_by_id("S-001").stock == 4
    assert order_repo.get_by_id("ORD-B").status == OrderStatus.CONFIRMED.value


def test_cascade_reserves_confirmed_orders_of_other_samples_are_ignored(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, sample_id="S-001", avg_time=10.0, stock=0)
    _make_sample(sample_repo, sample_id="S-002", avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-002", customer_name="A", quantity=2, order_id="ORD-A")
    order_repo.transition_status("ORD-A", OrderStatus.CONFIRMED)
    order_repo.create(sample_id="S-001", customer_name="B", quantity=1, order_id="ORD-B")
    order_repo.transition_status("ORD-B", OrderStatus.PRODUCING)
    queue_repo.create(order_id="ORD-B", sample_id="S-001", shortage_qty=1, actual_production_qty=1)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=10)).process()

    assert order_repo.get_by_id("ORD-B").status == OrderStatus.CONFIRMED.value


def test_current_job_view_returns_none_when_no_in_progress_entry(order_repo, sample_repo, queue_repo):
    service = _make_service(order_repo, sample_repo, queue_repo, T0)

    assert service.current_job_view() is None


def test_current_job_view_reports_time_based_progress_percentage_and_eta(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    order_repo.create(sample_id="S-001", customer_name="A", quantity=8, order_id="ORD-1")
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=5, actual_production_qty=5)
    _make_service(order_repo, sample_repo, queue_repo, T0).process()

    service = _make_service(order_repo, sample_repo, queue_repo, T0 + timedelta(minutes=25))
    view = service.current_job_view()

    assert view is not None
    assert view.order_id == "ORD-1"
    assert view.sample_id == "S-001"
    assert view.progress_pct == pytest.approx(50.0)
    assert view.estimated_completion_at == (T0 + timedelta(minutes=50)).isoformat()


def test_waiting_queue_view_returns_entries_in_fifo_order_with_expected_fields_and_cumulative_eta(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, avg_time=10.0, stock=0)
    queue_repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=2, actual_production_qty=2)
    queue_repo.create(order_id="ORD-2", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    service = _make_service(order_repo, sample_repo, queue_repo, T0)
    service.process()  # ORD-1 becomes IN_PROGRESS

    waiting = service.waiting_queue_view()

    assert len(waiting) == 1
    assert waiting[0].order_id == "ORD-2"
    assert waiting[0].actual_production_qty == 3
    # ORD-1 (in progress, started at T0, total 20 min) completes at T0+20min;
    # ORD-2 then takes 30 min more => ETA = T0 + 50min
    assert waiting[0].estimated_completion_at == (T0 + timedelta(minutes=50)).isoformat()
