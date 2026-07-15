"""End-to-end screen-flow integration tests (Phase8-PLAN §3-4, §6).

Wires real repositories/controllers together (only the console views are
replaced by fakes that feed pre-scripted input instead of reading stdin) and
walks the full sample -> order -> approval -> production -> release
lifecycle, exactly as a human operator would via the real menus.
"""

from datetime import datetime, timedelta, timezone

import pytest

from sample_order_system.controllers.approval_controller import ApprovalController
from sample_order_system.controllers.monitoring_controller import MonitoringController
from sample_order_system.controllers.order_controller import OrderController
from sample_order_system.controllers.release_controller import ReleaseController
from sample_order_system.models.order import OrderRepository, OrderStatus
from sample_order_system.models.production_line_service import ProductionLineService
from sample_order_system.models.production_queue import ProductionQueueRepository
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def sample_repo(tmp_path):
    return SampleRepository(JsonFileStore(tmp_path / "samples.json"))


@pytest.fixture
def order_repo(tmp_path):
    return OrderRepository(JsonFileStore(tmp_path / "orders.json"))


@pytest.fixture
def queue_repo(tmp_path):
    return ProductionQueueRepository(JsonFileStore(tmp_path / "production_queue.json"))


class FakeOrderView:
    def __init__(self, order_input, confirm="Y"):
        self.order_input = order_input
        self.confirm = confirm
        self.results = []
        self.errors = []
        self.cancelled_calls = 0

    def prompt_order_input(self):
        return self.order_input

    def show_order_confirmation(self, sample, customer_name, quantity):
        return self.confirm

    def show_order_result(self, order_id, status):
        self.results.append((order_id, status))

    def show_order_error(self, message):
        self.errors.append(message)

    def show_order_cancelled(self):
        self.cancelled_calls += 1


class FakeApprovalView:
    def __init__(self, selections, approval_choice="Y"):
        self.selections = list(selections)
        self.approval_choice = approval_choice
        self.no_reserved_calls = 0
        self.selection_errors = []
        self.approval_results = []
        self.rejection_results = []

    def show_reserved_list(self, entries, page, page_size):
        pass

    def show_no_reserved_orders_message(self):
        self.no_reserved_calls += 1

    def prompt_order_selection(self):
        return self.selections.pop(0)

    def show_selection_error(self, message):
        self.selection_errors.append(message)

    def show_allocation_check(self, sample_name, current_stock, order_quantity, result):
        pass

    def prompt_approval_or_rejection(self):
        return self.approval_choice

    def show_approval_result(self, order_id, old_status, new_status):
        self.approval_results.append((order_id, old_status, new_status))

    def show_rejection_result(self, order_id):
        self.rejection_results.append(order_id)


class FakeReleaseView:
    def __init__(self, selections):
        self.selections = list(selections)
        self.no_confirmed_calls = 0
        self.selection_errors = []
        self.release_results = []

    def show_confirmed_list(self, entries, page, page_size):
        pass

    def show_no_confirmed_orders_message(self):
        self.no_confirmed_calls += 1

    def prompt_order_selection(self):
        return self.selections.pop(0)

    def show_selection_error(self, message):
        self.selection_errors.append(message)

    def show_release_result(self, order_id, released_quantity, released_at, old_status, new_status):
        self.release_results.append(
            {
                "order_id": order_id,
                "released_quantity": released_quantity,
                "released_at": released_at,
                "old_status": old_status,
                "new_status": new_status,
            }
        )


class FakeMonitoringView:
    def __init__(self, submenu_choices):
        self.submenu_choices = list(submenu_choices)
        self.order_counts_calls = []

    def show_submenu(self):
        return self.submenu_choices.pop(0)

    def show_order_counts(self, counts):
        self.order_counts_calls.append(counts)

    def show_stock_report(self, report, page, page_size):
        pass

    def prompt_list_navigation(self):
        return "0"


def _make_sample(sample_repo, sample_id="S-001", stock=30, yield_=1.0, avg_time=1.0):
    return sample_repo.create(
        name="SiC 파워기판-6인치",
        avg_production_time_min=avg_time,
        yield_=yield_,
        stock=stock,
        id=sample_id,
    )


def _register_order(order_repo, sample_repo, sample_id, quantity):
    view = FakeOrderView(
        order_input={"sample_id": sample_id, "customer_name": "ACME", "quantity": str(quantity)}
    )
    OrderController(order_repo, sample_repo, view).run()
    assert len(view.results) == 1
    return view.results[0][0]  # order_id


def test_sufficient_stock_scenario_reaches_release_and_deducts_stock(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, sample_id="S-001", stock=30)

    order_id = _register_order(order_repo, sample_repo, "S-001", 10)
    assert order_repo.get_by_id(order_id).status == OrderStatus.RESERVED.value

    approval_view = FakeApprovalView(selections=["1"], approval_choice="Y")
    ApprovalController(order_repo, sample_repo, queue_repo, approval_view).run()
    assert order_repo.get_by_id(order_id).status == OrderStatus.CONFIRMED.value
    assert queue_repo.list_all() == []

    release_view = FakeReleaseView(selections=["1"])
    ReleaseController(order_repo, sample_repo, release_view).run()

    order = order_repo.get_by_id(order_id)
    assert order.status == OrderStatus.RELEASE.value
    sample = sample_repo.get_by_id("S-001")
    assert sample.stock == 20


def test_insufficient_stock_scenario_produces_then_releases(order_repo, sample_repo, queue_repo):
    _make_sample(sample_repo, sample_id="S-001", stock=0, yield_=1.0, avg_time=1.0)

    order_id = _register_order(order_repo, sample_repo, "S-001", 5)

    approval_view = FakeApprovalView(selections=["1"], approval_choice="Y")
    ApprovalController(order_repo, sample_repo, queue_repo, approval_view).run()
    assert order_repo.get_by_id(order_id).status == OrderStatus.PRODUCING.value
    assert len(queue_repo.list_all()) == 1

    T0 = datetime(2026, 7, 15, 9, 0, 0, tzinfo=timezone.utc)
    service = ProductionLineService(queue_repo, order_repo, sample_repo, now_fn=lambda: T0)
    service.process(now=T0)  # idle line starts the (only) waiting entry right now
    service.process(now=T0 + timedelta(minutes=30))  # far enough to finish all 5 units

    assert order_repo.get_by_id(order_id).status == OrderStatus.CONFIRMED.value
    assert queue_repo.list_all() == []
    assert sample_repo.get_by_id("S-001").stock == 5

    release_view = FakeReleaseView(selections=["1"])
    ReleaseController(order_repo, sample_repo, release_view).run()

    order = order_repo.get_by_id(order_id)
    assert order.status == OrderStatus.RELEASE.value
    assert sample_repo.get_by_id("S-001").stock == 0


def test_rejection_scenario_excludes_order_from_further_flow_and_monitoring(
    order_repo, sample_repo, queue_repo
):
    _make_sample(sample_repo, sample_id="S-001", stock=30)
    order_id = _register_order(order_repo, sample_repo, "S-001", 10)

    approval_view = FakeApprovalView(selections=["1"], approval_choice="N")
    ApprovalController(order_repo, sample_repo, queue_repo, approval_view).run()

    order = order_repo.get_by_id(order_id)
    assert order.status == OrderStatus.REJECTED.value

    # no longer offered for approval/rejection again
    second_approval_view = FakeApprovalView(selections=[])
    ApprovalController(order_repo, sample_repo, queue_repo, second_approval_view).run()
    assert second_approval_view.no_reserved_calls == 1

    # not offered for release either
    release_view = FakeReleaseView(selections=[])
    ReleaseController(order_repo, sample_repo, release_view).run()
    assert release_view.no_confirmed_calls == 1

    # excluded from monitoring order-count aggregation
    monitoring_view = FakeMonitoringView(submenu_choices=["1", "0"])
    MonitoringController(sample_repo, order_repo, monitoring_view).run()
    counts = monitoring_view.order_counts_calls[0]
    assert "REJECTED" not in counts
    assert sum(counts.values()) == 0
