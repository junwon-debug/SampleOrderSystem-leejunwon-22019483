"""Tests for ApprovalController approve/reject flow (SPEC.md §3.4, §3.4.1)."""

import pytest

from sample_order_system.controllers.approval_controller import ApprovalController
from sample_order_system.models.order import OrderRepository, OrderStatus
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


class FakeApprovalView:
    def __init__(self, selections=None, approval_choice="Y"):
        self.selections = list(selections or [])
        self.approval_choice = approval_choice

        self.list_calls = []  # (entries, page, page_size)
        self.no_reserved_calls = 0
        self.selection_errors = []
        self.allocation_checks = []  # (sample_name, current_stock, order_quantity, result)
        self.approval_results = []
        self.rejection_results = []

    def show_reserved_list(self, entries, page, page_size):
        self.list_calls.append((entries, page, page_size))

    def show_no_reserved_orders_message(self):
        self.no_reserved_calls += 1

    def prompt_order_selection(self):
        return self.selections.pop(0)

    def show_selection_error(self, message):
        self.selection_errors.append(message)

    def show_allocation_check(self, sample_name, current_stock, order_quantity, result):
        self.allocation_checks.append((sample_name, current_stock, order_quantity, result))

    def prompt_approval_or_rejection(self):
        return self.approval_choice

    def show_approval_result(self, order_id, old_status, new_status):
        self.approval_results.append((order_id, old_status, new_status))

    def show_rejection_result(self, order_id):
        self.rejection_results.append(order_id)


def _make_sample(sample_repo, sample_id="S-001", stock=30, yield_=1.0, avg_time=1.0):
    return sample_repo.create(
        name="SiC 파워기판-6인치",
        avg_production_time_min=avg_time,
        yield_=yield_,
        stock=stock,
        id=sample_id,
    )


def _make_reserved_order(order_repo, order_id, sample_id="S-001", quantity=10):
    return order_repo.create(
        sample_id=sample_id, customer_name="ACME", quantity=quantity, order_id=order_id
    )


def test_run_shows_message_and_returns_when_no_reserved_orders(order_repo, sample_repo, queue_repo):
    view = FakeApprovalView()
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    assert view.no_reserved_calls == 1
    assert len(view.list_calls) == 0


def test_run_shows_error_and_returns_on_invalid_selection(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo)
    _make_reserved_order(order_repo, "ORD-0001")
    view = FakeApprovalView(selections=["abc"])
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    assert len(view.selection_errors) == 1
    assert len(view.approval_results) == 0


def test_run_advances_page_when_navigation_input_is_n_and_next_page_exists(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo)
    for i in range(1, 8):
        _make_reserved_order(order_repo, f"ORD-{i:04d}")
    view = FakeApprovalView(selections=["n", ""])
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    assert len(view.list_calls) == 2
    assert view.list_calls[0][1] == 0
    assert view.list_calls[1][1] == 1


def test_run_returns_to_main_menu_on_non_numeric_non_n_selection(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo)
    _make_reserved_order(order_repo, "ORD-0001")
    view = FakeApprovalView(selections=[""])
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    assert len(view.selection_errors) == 1
    assert len(view.approval_results) == 0
    assert len(view.rejection_results) == 0


def test_run_returns_to_main_menu_when_n_pressed_on_last_page(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo)
    for i in range(1, 6):
        _make_reserved_order(order_repo, f"ORD-{i:04d}")
    view = FakeApprovalView(selections=["n"])
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    assert len(view.list_calls) == 1
    assert len(view.selection_errors) == 1


def test_run_selects_correct_order_using_page_relative_index(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, stock=1000)
    for i in range(1, 8):
        _make_reserved_order(order_repo, f"ORD-{i:04d}")
    view = FakeApprovalView(selections=["n", "1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    assert len(view.approval_results) == 1
    # page=1 (0-based), relative index "1" -> 6th order overall (index 5) => ORD-0006
    assert view.approval_results[0][0] == "ORD-0006"


def test_approve_flow_transitions_to_confirmed_when_stock_sufficient(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, stock=30)
    _make_reserved_order(order_repo, "ORD-0001", quantity=10)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    assert order.status == OrderStatus.CONFIRMED.value
    assert view.approval_results == [("ORD-0001", "RESERVED", "CONFIRMED")]
    assert queue_repo.list_all() == []


def test_approve_flow_transitions_to_producing_and_registers_queue_entry_when_shortage(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, stock=2, yield_=1.0)
    _make_reserved_order(order_repo, "ORD-0001", quantity=10)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    assert order.status == OrderStatus.PRODUCING.value
    assert view.approval_results == [("ORD-0001", "RESERVED", "PRODUCING")]

    queue_entries = queue_repo.list_all()
    assert len(queue_entries) == 1
    assert queue_entries[0].order_id == "ORD-0001"
    assert queue_entries[0].shortage_qty == 8
    assert queue_entries[0].actual_production_qty == 8


def test_approve_flow_accounts_for_preceding_confirmed_and_producing_orders_of_same_sample(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, stock=10, yield_=1.0)
    _make_reserved_order(order_repo, "ORD-0001", quantity=8)
    order_repo.transition_status("ORD-0001", OrderStatus.CONFIRMED)
    _make_reserved_order(order_repo, "ORD-0002", quantity=5)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0002")
    assert order.status == OrderStatus.PRODUCING.value
    queue_entries = queue_repo.list_all()
    assert len(queue_entries) == 1
    assert queue_entries[0].order_id == "ORD-0002"
    assert queue_entries[0].shortage_qty == 3


def test_approve_flow_defers_to_producing_without_new_queue_entry_when_only_queued_production_covers_order(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, stock=2, yield_=1.0)
    queue_repo.create(
        order_id="ORD-OLD", sample_id="S-001", shortage_qty=8, actual_production_qty=8
    )
    _make_reserved_order(order_repo, "ORD-0001", quantity=10)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    # Physical stock (2) alone cannot immediately cover the order (10), even
    # though stock + already-queued production (2 + 8 = 10) would. The order
    # defers to PRODUCING and waits for the existing queue to cascade-confirm
    # it; no new queue entry is created for it.
    assert order.status == OrderStatus.PRODUCING.value
    assert len(queue_repo.list_all()) == 1  # unchanged, no new entry added


def test_approve_flow_queued_production_qty_uses_remaining_units_not_full_actual_production_qty(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, stock=2, yield_=1.0)
    entry = queue_repo.create(
        order_id="ORD-OLD", sample_id="S-001", shortage_qty=8, actual_production_qty=8
    )
    # 6 of the 8 units already produced and reflected in stock; only 2 remain queued.
    queue_repo.increment_units_produced(entry.order_id, 6)
    _make_reserved_order(order_repo, "ORD-0001", quantity=5)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    # Correct (remaining-based) available = stock(2) + remaining_queued(2) = 4 < required(5)
    # => PRODUCING. The old (buggy) full-qty calc would wrongly yield
    # available = stock(2) + actual_production_qty(8) = 10 >= 5 => CONFIRMED.
    assert order.status == OrderStatus.PRODUCING.value
    queue_entries = queue_repo.list_all()
    assert len(queue_entries) == 2
    new_entry = next(e for e in queue_entries if e.order_id == "ORD-0001")
    assert new_entry.shortage_qty == 1
    assert new_entry.actual_production_qty == 1


def test_approve_flow_confirms_immediately_only_when_physical_stock_minus_preceding_demand_covers_order(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, stock=10, yield_=1.0)
    _make_reserved_order(order_repo, "ORD-0000", quantity=8)
    order_repo.transition_status("ORD-0000", OrderStatus.CONFIRMED)
    queue_repo.create(
        order_id="ORD-OLD", sample_id="S-001", shortage_qty=5, actual_production_qty=5
    )
    _make_reserved_order(order_repo, "ORD-0001", quantity=2)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    # Physical stock (10) minus preceding unfulfilled demand (8, from
    # ORD-0000) = 2 >= order_quantity (2) => immediate CONFIRMED, regardless
    # of any pending queued production for other orders.
    assert order.status == OrderStatus.CONFIRMED.value
    assert len(queue_repo.list_all()) == 1  # unchanged, no new entry added


def test_reject_flow_transitions_reserved_order_to_rejected_without_queue_entry(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, stock=30)
    _make_reserved_order(order_repo, "ORD-0001", quantity=10)
    view = FakeApprovalView(selections=["1"], approval_choice="N")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    assert order.status == OrderStatus.REJECTED.value
    assert view.rejection_results == ["ORD-0001"]
    assert queue_repo.list_all() == []


def test_reject_flow_never_offered_for_non_reserved_orders(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, stock=30)
    _make_reserved_order(order_repo, "ORD-0001", quantity=10)
    order_repo.transition_status("ORD-0001", OrderStatus.CONFIRMED)
    _make_reserved_order(order_repo, "ORD-0002", quantity=5)
    view = FakeApprovalView(selections=["0"])
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    entries, page, page_size = view.list_calls[0]
    order_ids = [e["order"].order_id for e in entries]
    assert order_ids == ["ORD-0002"]


def test_producing_order_cannot_be_rejected_via_repository_guard(order_repo):
    order_repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-0001")
    order_repo.transition_status("ORD-0001", OrderStatus.PRODUCING)

    with pytest.raises(ValueError):
        order_repo.transition_status("ORD-0001", OrderStatus.REJECTED)


def test_approve_flow_shows_selection_error_when_yield_is_zero(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, stock=0, yield_=0)
    _make_reserved_order(order_repo, "ORD-0001", quantity=10)
    view = FakeApprovalView(selections=["1"], approval_choice="Y")
    controller = ApprovalController(order_repo, sample_repo, queue_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    assert order.status == OrderStatus.RESERVED.value
    assert len(view.selection_errors) == 1
    assert len(view.approval_results) == 0
