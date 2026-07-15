"""Tests for OrderController reservation flow (SPEC.md §3.3)."""

import re

import pytest

from sample_order_system.controllers.order_controller import OrderController
from sample_order_system.models.order import OrderRepository, OrderStatus
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def order_repo(tmp_path):
    return OrderRepository(JsonFileStore(tmp_path / "orders.json"))


@pytest.fixture
def sample_repo(tmp_path):
    repo = SampleRepository(JsonFileStore(tmp_path / "samples.json"))
    repo.create(
        name="SiC 파워기판-6인치",
        avg_production_time_min=0.8,
        yield_=0.92,
        stock=30,
        id="S-003",
    )
    return repo


class FakeOrderView:
    def __init__(self, order_input=None, confirm="Y"):
        self.order_input = order_input
        self.confirm = confirm
        self.confirmation_calls = []
        self.results = []
        self.errors = []
        self.cancelled_calls = 0

    def prompt_order_input(self):
        return self.order_input

    def show_order_confirmation(self, sample, customer_name, quantity):
        self.confirmation_calls.append((sample, customer_name, quantity))
        return self.confirm

    def show_order_result(self, order_id, status):
        self.results.append((order_id, status))

    def show_order_error(self, message):
        self.errors.append(message)

    def show_order_cancelled(self):
        self.cancelled_calls += 1


def test_register_flow_creates_reserved_order_on_confirmation(order_repo, sample_repo):
    view = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "삼성전자 파운드리", "quantity": "200"}
    )
    controller = OrderController(order_repo, sample_repo, view)

    controller.run()

    orders = order_repo.list_all()
    assert len(orders) == 1
    assert orders[0].status == OrderStatus.RESERVED.value
    assert orders[0].sample_id == "S-003"
    assert orders[0].customer_name == "삼성전자 파운드리"
    assert orders[0].quantity == 200
    assert len(view.results) == 1
    assert view.results[0][0] == orders[0].order_id
    assert view.results[0][1] == "RESERVED"


def test_register_flow_uses_next_order_id_format(order_repo, sample_repo):
    view1 = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "고객1", "quantity": "10"}
    )
    OrderController(order_repo, sample_repo, view1).run()

    view2 = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "고객2", "quantity": "20"}
    )
    OrderController(order_repo, sample_repo, view2).run()

    orders = order_repo.list_all()
    assert len(orders) == 2
    for order in orders:
        assert re.fullmatch(r"ORD-\d{8}-\d{4}", order.order_id)
    seqs = sorted(int(o.order_id.split("-")[-1]) for o in orders)
    assert seqs[1] == seqs[0] + 1


def test_register_flow_shows_error_and_skips_creation_when_sample_not_found(order_repo, sample_repo):
    view = FakeOrderView(
        order_input={"sample_id": "S-999", "customer_name": "고객", "quantity": "10"}
    )
    controller = OrderController(order_repo, sample_repo, view)

    controller.run()

    assert order_repo.list_all() == []
    assert len(view.errors) == 1
    assert len(view.results) == 0


def test_register_flow_shows_error_and_skips_creation_when_customer_name_is_empty(order_repo, sample_repo):
    view = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "", "quantity": "10"}
    )
    controller = OrderController(order_repo, sample_repo, view)

    controller.run()

    assert order_repo.list_all() == []
    assert len(view.errors) == 1


def test_register_flow_shows_error_and_skips_creation_when_customer_name_is_whitespace_only(order_repo, sample_repo):
    view = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "   ", "quantity": "10"}
    )
    controller = OrderController(order_repo, sample_repo, view)

    controller.run()

    assert order_repo.list_all() == []
    assert len(view.errors) == 1


@pytest.mark.parametrize("quantity", ["0", "-5", "abc"])
def test_register_flow_shows_error_and_skips_creation_on_invalid_quantity(order_repo, sample_repo, quantity):
    view = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "고객", "quantity": quantity}
    )
    controller = OrderController(order_repo, sample_repo, view)

    controller.run()

    assert order_repo.list_all() == []
    assert len(view.errors) == 1


def test_register_flow_skips_creation_on_cancel(order_repo, sample_repo):
    view = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "고객", "quantity": "10"},
        confirm="N",
    )
    controller = OrderController(order_repo, sample_repo, view)

    controller.run()

    assert order_repo.list_all() == []
    assert view.cancelled_calls == 1
    assert len(view.results) == 0


def test_run_loop_dispatches_to_register_flow(order_repo, sample_repo, monkeypatch):
    view = FakeOrderView(
        order_input={"sample_id": "S-003", "customer_name": "고객", "quantity": "10"}
    )
    controller = OrderController(order_repo, sample_repo, view)
    calls = []
    monkeypatch.setattr(controller, "_register_flow", lambda: calls.append("register"))

    controller.run()

    assert calls == ["register"]
