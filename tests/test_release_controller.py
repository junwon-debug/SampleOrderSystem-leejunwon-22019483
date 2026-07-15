"""Tests for ReleaseController release flow (SPEC.md §3.7, SCREEN_SPEC.md §7)."""

import pytest

from sample_order_system.controllers.release_controller import ReleaseController
from sample_order_system.models.order import OrderRepository, OrderStatus
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def order_repo(tmp_path):
    return OrderRepository(JsonFileStore(tmp_path / "orders.json"))


@pytest.fixture
def sample_repo(tmp_path):
    return SampleRepository(JsonFileStore(tmp_path / "samples.json"))


class FakeReleaseView:
    def __init__(self, selections=None):
        self.selections = list(selections or [])

        self.list_calls = []  # (entries, page, page_size)
        self.no_confirmed_calls = 0
        self.selection_errors = []
        self.release_results = []  # dicts of kwargs

    def show_confirmed_list(self, entries, page, page_size):
        self.list_calls.append((entries, page, page_size))

    def show_no_confirmed_orders_message(self):
        self.no_confirmed_calls += 1

    def prompt_order_selection(self):
        return self.selections.pop(0)

    def show_selection_error(self, message):
        self.selection_errors.append(message)

    def show_release_result(
        self, order_id, released_quantity, released_at, old_status, new_status
    ):
        self.release_results.append(
            {
                "order_id": order_id,
                "released_quantity": released_quantity,
                "released_at": released_at,
                "old_status": old_status,
                "new_status": new_status,
            }
        )


def _make_sample(sample_repo, sample_id="S-001", stock=30):
    return sample_repo.create(
        name="SiC 파워기판-6인치",
        avg_production_time_min=1.0,
        yield_=1.0,
        stock=stock,
        id=sample_id,
    )


def _make_confirmed_order(order_repo, order_id, sample_id="S-001", quantity=10):
    order_repo.create(
        sample_id=sample_id, customer_name="ACME", quantity=quantity, order_id=order_id
    )
    return order_repo.transition_status(order_id, OrderStatus.CONFIRMED)


def test_run_shows_message_and_returns_when_no_confirmed_orders(order_repo, sample_repo):
    view = FakeReleaseView()
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    assert view.no_confirmed_calls == 1
    assert len(view.list_calls) == 0


def test_release_flow_transitions_to_release_and_reports_result(order_repo, sample_repo):
    _make_sample(sample_repo, stock=30)
    _make_confirmed_order(order_repo, "ORD-0001", quantity=10)
    view = FakeReleaseView(selections=["1"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    order = order_repo.get_by_id("ORD-0001")
    assert order.status == OrderStatus.RELEASE.value
    assert len(view.release_results) == 1
    result = view.release_results[0]
    assert result["order_id"] == "ORD-0001"
    assert result["released_quantity"] == 10
    assert result["released_at"] is not None
    assert result["old_status"] == "CONFIRMED"
    assert result["new_status"] == "RELEASE"


def test_release_flow_shows_error_and_returns_on_invalid_selection(order_repo, sample_repo):
    _make_sample(sample_repo)
    _make_confirmed_order(order_repo, "ORD-0001")
    view = FakeReleaseView(selections=["abc"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    assert len(view.selection_errors) == 1
    assert len(view.release_results) == 0
    order = order_repo.get_by_id("ORD-0001")
    assert order.status == OrderStatus.CONFIRMED.value


def test_run_advances_page_when_navigation_input_is_n_and_next_page_exists(
    order_repo, sample_repo
):
    _make_sample(sample_repo, stock=1000)
    for i in range(1, 8):
        _make_confirmed_order(order_repo, f"ORD-{i:04d}")
    view = FakeReleaseView(selections=["n", ""])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    assert len(view.list_calls) == 2
    assert view.list_calls[0][1] == 0
    assert view.list_calls[1][1] == 1


def test_run_selects_correct_order_using_page_relative_index(order_repo, sample_repo):
    _make_sample(sample_repo, stock=1000)
    for i in range(1, 8):
        _make_confirmed_order(order_repo, f"ORD-{i:04d}")
    view = FakeReleaseView(selections=["n", "1"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    assert len(view.release_results) == 1
    # page=1 (0-based), relative index "1" -> 6th order overall (index 5) => ORD-0006
    assert view.release_results[0]["order_id"] == "ORD-0006"


def test_non_confirmed_orders_do_not_appear_in_list(order_repo, sample_repo):
    _make_sample(sample_repo, stock=1000)
    order_repo.create(
        sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-RESERVED"
    )
    order_repo.create(
        sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-PRODUCING"
    )
    order_repo.transition_status("ORD-PRODUCING", OrderStatus.PRODUCING)
    _make_confirmed_order(order_repo, "ORD-CONFIRMED")
    view = FakeReleaseView(selections=["0"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    entries, page, page_size = view.list_calls[0]
    order_ids = [e["order"].order_id for e in entries]
    assert order_ids == ["ORD-CONFIRMED"]


def test_released_order_no_longer_appears_in_confirmed_list_afterward(order_repo, sample_repo):
    _make_sample(sample_repo, stock=30)
    _make_confirmed_order(order_repo, "ORD-0001", quantity=10)
    view = FakeReleaseView(selections=["1"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    remaining = order_repo.list_by_status(OrderStatus.CONFIRMED)
    assert remaining == []


def test_release_flow_decreases_stock_by_order_quantity(order_repo, sample_repo):
    _make_sample(sample_repo, stock=30)
    _make_confirmed_order(order_repo, "ORD-0001", quantity=10)
    view = FakeReleaseView(selections=["1"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    sample = sample_repo.get_by_id("S-001")
    assert sample.stock == 20


def test_release_flow_does_not_affect_other_confirmed_orders_of_same_sample(
    order_repo, sample_repo
):
    _make_sample(sample_repo, stock=30)
    _make_confirmed_order(order_repo, "ORD-0001", quantity=10)
    _make_confirmed_order(order_repo, "ORD-0002", quantity=8)
    view = FakeReleaseView(selections=["1"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    other_order = order_repo.get_by_id("ORD-0002")
    assert other_order.status == OrderStatus.CONFIRMED.value
    assert other_order.quantity == 8
    sample = sample_repo.get_by_id("S-001")
    assert sample.stock == 20


def test_release_flow_reduces_stock_to_exactly_zero_when_stock_equals_quantity(
    order_repo, sample_repo
):
    _make_sample(sample_repo, stock=10)
    _make_confirmed_order(order_repo, "ORD-0001", quantity=10)
    view = FakeReleaseView(selections=["1"])
    controller = ReleaseController(order_repo, sample_repo, view)

    controller.run()

    sample = sample_repo.get_by_id("S-001")
    assert sample.stock == 0
