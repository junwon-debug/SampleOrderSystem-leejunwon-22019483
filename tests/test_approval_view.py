"""Tests for ApprovalView console screens (SCREEN_SPEC.md §4)."""

from sample_order_system.models.fifo_allocation import AllocationResult
from sample_order_system.models.order import Order, OrderStatus
from sample_order_system.views.approval_view import ApprovalView


def _make_entries(n):
    entries = []
    for i in range(1, n + 1):
        order = Order(
            order_id=f"ORD-{i:04d}",
            sample_id=f"S-{i:03d}",
            customer_name=f"Customer {i}",
            quantity=10 + i,
            status=OrderStatus.RESERVED.value,
            created_at="2026-07-15T00:00:00+00:00",
        )
        entries.append({"order": order, "sample_name": f"Sample {i}"})
    return entries


def test_show_reserved_list_prints_rows_with_index_and_status(capsys):
    view = ApprovalView()
    entries = _make_entries(2)

    view.show_reserved_list(entries, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "ORD-0001" in out
    assert "ORD-0002" in out
    assert "Customer 1" in out
    assert "Sample 1" in out
    assert "RESERVED" in out
    assert "[1]" in out
    assert "[2]" in out


def test_show_reserved_list_prints_placeholder_when_empty(capsys):
    view = ApprovalView()

    view.show_reserved_list([], page=0, page_size=5)

    out = capsys.readouterr().out
    assert "없" in out


def test_show_reserved_list_shows_only_page_size_rows_and_next_page_hint(capsys):
    view = ApprovalView()
    entries = _make_entries(7)

    view.show_reserved_list(entries, page=0, page_size=5)

    out = capsys.readouterr().out
    for i in range(1, 6):
        assert f"ORD-{i:04d}" in out
    for i in range(6, 8):
        assert f"ORD-{i:04d}" not in out
    assert "외 2건" in out
    assert "[N] 다음페이지" in out


def test_show_reserved_list_omits_next_page_hint_on_last_page():
    view = ApprovalView()
    entries = _make_entries(5)
    import io
    import contextlib

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        view.show_reserved_list(entries, page=0, page_size=5)

    assert "다음페이지" not in buf.getvalue()


def test_show_reserved_list_shows_second_page_rows_when_page_index_1(capsys):
    view = ApprovalView()
    entries = _make_entries(10)

    view.show_reserved_list(entries, page=1, page_size=5)

    out = capsys.readouterr().out
    for i in range(1, 6):
        assert f"ORD-{i:04d}" not in out
    for i in range(6, 11):
        assert f"ORD-{i:04d}" in out
    # relative numbering restarts at 1 on the second page
    assert "[1]" in out


def test_show_no_reserved_orders_message(capsys):
    view = ApprovalView()

    view.show_no_reserved_orders_message()

    out = capsys.readouterr().out
    assert "없" in out


def test_prompt_order_selection_returns_raw_input(monkeypatch):
    view = ApprovalView()

    for raw in ("n", "N", "", "3", "x"):
        monkeypatch.setattr("builtins.input", lambda *_args, _raw=raw: _raw)
        assert view.prompt_order_selection() == raw


def test_show_selection_error_prints_message(capsys):
    view = ApprovalView()

    view.show_selection_error("잘못된 번호입니다.")

    out = capsys.readouterr().out
    assert "잘못된 번호입니다." in out


def test_show_allocation_check_prints_confirmed_case_without_shortage_line(capsys):
    view = ApprovalView()
    result = AllocationResult(
        new_status=OrderStatus.CONFIRMED,
        shortage_qty=0,
        actual_production_qty=0,
        estimated_production_minutes=0.0,
    )

    view.show_allocation_check(
        sample_name="SiC 파워기판-6인치", current_stock=30, order_quantity=10, result=result
    )

    out = capsys.readouterr().out
    assert "SiC 파워기판-6인치" in out
    assert "30" in out
    assert "10" in out
    assert "부족분" not in out


def test_show_allocation_check_prints_producing_case_with_shortage_and_estimate(capsys):
    view = ApprovalView()
    result = AllocationResult(
        new_status=OrderStatus.PRODUCING,
        shortage_qty=5,
        actual_production_qty=6,
        estimated_production_minutes=4.8,
    )

    view.show_allocation_check(
        sample_name="SiC 파워기판-6인치", current_stock=5, order_quantity=10, result=result
    )

    out = capsys.readouterr().out
    assert "부족분" in out
    assert "5" in out
    assert "6" in out
    assert "4.8" in out


def test_prompt_approval_or_rejection_returns_choice(monkeypatch):
    view = ApprovalView()
    monkeypatch.setattr("builtins.input", lambda *_args: "Y")

    assert view.prompt_approval_or_rejection() == "Y"


def test_show_approval_result_prints_status_transition_to_confirmed(capsys):
    view = ApprovalView()

    view.show_approval_result("ORD-0001", "RESERVED", "CONFIRMED")

    out = capsys.readouterr().out
    assert "ORD-0001" in out
    assert "RESERVED" in out
    assert "CONFIRMED" in out
    assert "상태 변경  RESERVED → [CONFIRMED]" in out


def test_show_approval_result_prints_status_transition_to_producing(capsys):
    view = ApprovalView()

    view.show_approval_result("ORD-0001", "RESERVED", "PRODUCING")

    out = capsys.readouterr().out
    assert "PRODUCING" in out
    assert "상태 변경  RESERVED → [PRODUCING]" in out


def test_show_rejection_result_prints_status_transition_to_rejected(capsys):
    view = ApprovalView()

    view.show_rejection_result("ORD-0001")

    out = capsys.readouterr().out
    assert "상태 변경  RESERVED → [REJECTED]" in out
    assert "ORD-0001" in out
    assert "RESERVED" in out
    assert "REJECTED" in out
