"""Tests for MonitoringController submenu/order-count/stock-report flows (SPEC.md §3.5)."""

import pytest

from sample_order_system.controllers.monitoring_controller import MonitoringController
from sample_order_system.models.order import OrderRepository
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def sample_repo(tmp_path):
    store = JsonFileStore(tmp_path / "samples.json")
    return SampleRepository(store)


@pytest.fixture
def order_repo(tmp_path):
    store = JsonFileStore(tmp_path / "orders.json")
    return OrderRepository(store)


class FakeMonitoringView:
    def __init__(self, submenu_choices=None, list_navigation=None):
        self.submenu_choices = list(submenu_choices or [])
        self.list_navigation = list(list_navigation or [])
        self.order_counts_calls = []
        self.stock_report_calls = []  # (report, page, page_size)
        self.messages = []

    def show_message(self, msg):
        self.messages.append(msg)

    def show_submenu(self):
        return self.submenu_choices.pop(0)

    def show_order_counts(self, counts):
        self.order_counts_calls.append(counts)

    def show_stock_report(self, report, page, page_size):
        self.stock_report_calls.append((report, page, page_size))

    def prompt_list_navigation(self):
        return self.list_navigation.pop(0)


def _make_samples(sample_repo, n):
    for i in range(1, n + 1):
        sample_repo.create(
            name=f"Sample {i}",
            avg_production_time_min=0.5,
            yield_=0.9,
            stock=100 + i,
            id=f"S-{i:03d}",
        )


def test_order_count_flow_computes_counts_and_shows_view(sample_repo, order_repo):
    order_repo.create(sample_id="S-001", customer_name="A", quantity=10, order_id="O-1")
    order_repo.create(sample_id="S-001", customer_name="A", quantity=10, order_id="O-2")
    order_repo.transition_status("O-2", "CONFIRMED")
    view = FakeMonitoringView()
    controller = MonitoringController(sample_repo, order_repo, view)

    controller._order_count_flow()

    assert len(view.order_counts_calls) == 1
    counts = view.order_counts_calls[0]
    assert counts["RESERVED"] == 1
    assert counts["CONFIRMED"] == 1
    assert counts["PRODUCING"] == 0
    assert counts["RELEASE"] == 0


def test_stock_report_flow_shows_first_page(sample_repo, order_repo):
    _make_samples(sample_repo, 3)
    view = FakeMonitoringView(list_navigation=["0"])
    controller = MonitoringController(sample_repo, order_repo, view)

    controller._stock_report_flow()

    assert len(view.stock_report_calls) == 1
    report, page, page_size = view.stock_report_calls[0]
    assert len(report) == 3
    assert page == 0
    assert page_size == MonitoringController.PAGE_SIZE


def test_stock_report_flow_returns_to_submenu_when_samples_fit_one_page(sample_repo, order_repo):
    _make_samples(sample_repo, 5)
    view = FakeMonitoringView(list_navigation=["n"])
    controller = MonitoringController(sample_repo, order_repo, view)

    controller._stock_report_flow()

    assert len(view.stock_report_calls) == 1


def test_stock_report_flow_advances_page_on_n_when_next_page_exists(sample_repo, order_repo):
    _make_samples(sample_repo, 7)
    view = FakeMonitoringView(list_navigation=["n", "0"])
    controller = MonitoringController(sample_repo, order_repo, view)

    controller._stock_report_flow()

    assert len(view.stock_report_calls) == 2
    assert view.stock_report_calls[0][1] == 0
    assert view.stock_report_calls[1][1] == 1


def test_stock_report_flow_returns_to_submenu_on_non_n_navigation_input(sample_repo, order_repo):
    _make_samples(sample_repo, 7)
    view = FakeMonitoringView(list_navigation=["x"])
    controller = MonitoringController(sample_repo, order_repo, view)

    controller._stock_report_flow()

    assert len(view.stock_report_calls) == 1


def test_stock_report_flow_does_not_advance_past_last_page(sample_repo, order_repo):
    _make_samples(sample_repo, 7)
    view = FakeMonitoringView(list_navigation=["n", "n"])
    controller = MonitoringController(sample_repo, order_repo, view)

    controller._stock_report_flow()

    assert len(view.stock_report_calls) == 2
    assert view.stock_report_calls[1][1] == 1


def test_run_loop_dispatches_submenu_choices_and_returns_on_0(sample_repo, order_repo, monkeypatch):
    calls = []
    view = FakeMonitoringView(submenu_choices=["1", "2", "0"])
    controller = MonitoringController(sample_repo, order_repo, view)
    monkeypatch.setattr(controller, "_order_count_flow", lambda: calls.append("order_count"))
    monkeypatch.setattr(controller, "_stock_report_flow", lambda: calls.append("stock_report"))

    controller.run()

    assert calls == ["order_count", "stock_report"]


def test_run_loop_ignores_invalid_choice_and_keeps_looping(sample_repo, order_repo, monkeypatch):
    calls = []
    view = FakeMonitoringView(submenu_choices=["x", "1", "0"])
    controller = MonitoringController(sample_repo, order_repo, view)
    monkeypatch.setattr(controller, "_order_count_flow", lambda: calls.append("order_count"))
    monkeypatch.setattr(controller, "_stock_report_flow", lambda: calls.append("stock_report"))

    controller.run()

    assert calls == ["order_count"]
