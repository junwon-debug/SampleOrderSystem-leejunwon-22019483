"""Tests for MainView's summary figures (SCREEN_SPEC.md §1, Phase 1 plan §8 /
Open Question 4): sample count, total stock, order count, and PRODUCING-status
order count (temporary stand-in for "생산라인 대기 건수") must be computed
from the real repositories and shown on the main menu screen.
"""

from sample_order_system.models.order import OrderRepository, OrderStatus
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore
from sample_order_system.views.main_view import MainView


def _build_repos(tmp_path):
    sample_repo = SampleRepository(JsonFileStore(tmp_path / "samples.json"))
    order_repo = OrderRepository(JsonFileStore(tmp_path / "orders.json"))
    return sample_repo, order_repo


def test_build_summary_computes_expected_counts(tmp_path):
    sample_repo, order_repo = _build_repos(tmp_path)
    sample_repo.create(name="Wafer A", avg_production_time_min=10, yield_=0.9, stock=100, id="S-001")
    sample_repo.create(name="Wafer B", avg_production_time_min=5, yield_=0.8, stock=50, id="S-002")

    order_repo.create(sample_id="S-001", customer_name="ACME", quantity=3, order_id="ORD-001")
    order_repo.create(sample_id="S-002", customer_name="Beta", quantity=2, order_id="ORD-002")
    order_repo.transition_status("ORD-002", OrderStatus.PRODUCING)

    view = MainView(sample_repo=sample_repo, order_repo=order_repo)
    summary = view.build_summary()

    assert summary["sample_count"] == 2
    assert summary["total_stock"] == 150
    assert summary["order_count"] == 2
    assert summary["producing_count"] == 1


def test_build_summary_with_no_repos_defaults_to_zero():
    view = MainView()

    summary = view.build_summary()

    assert summary == {
        "sample_count": 0,
        "total_stock": 0,
        "order_count": 0,
        "producing_count": 0,
    }


def test_show_main_menu_prints_summary_numbers(tmp_path, monkeypatch, capsys):
    sample_repo, order_repo = _build_repos(tmp_path)
    sample_repo.create(name="Wafer A", avg_production_time_min=10, yield_=0.9, stock=100, id="S-001")
    order_repo.create(sample_id="S-001", customer_name="ACME", quantity=3, order_id="ORD-001")
    order_repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    view = MainView(sample_repo=sample_repo, order_repo=order_repo)
    monkeypatch.setattr("builtins.input", lambda prompt="": "0")

    view.show_main_menu()

    out = capsys.readouterr().out
    assert "등록 시료 1종" in out
    assert "총 재고 100" in out
    assert "전체 주문 1건" in out
    assert "생산라인 1건 대기" in out
