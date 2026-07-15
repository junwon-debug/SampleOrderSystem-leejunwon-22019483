"""Tests for ReleaseView console screens (SCREEN_SPEC.md §7)."""

from sample_order_system.models.order import Order, OrderStatus
from sample_order_system.views.release_view import ReleaseView


def _make_entries(n):
    entries = []
    for i in range(1, n + 1):
        order = Order(
            order_id=f"ORD-{i:04d}",
            sample_id=f"S-{i:03d}",
            customer_name=f"Customer {i}",
            quantity=10 + i,
            status=OrderStatus.CONFIRMED.value,
            created_at="2026-07-15T00:00:00+00:00",
        )
        entries.append({"order": order, "sample_name": f"Sample {i}"})
    return entries


def test_show_confirmed_list_prints_rows_with_columns(capsys):
    view = ReleaseView()
    entries = _make_entries(2)

    view.show_confirmed_list(entries, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "ORD-0001" in out
    assert "ORD-0002" in out
    assert "Customer 1" in out
    assert "Sample 1" in out
    assert "11" in out  # quantity of entry 1
    assert "[1]" in out
    assert "[2]" in out


def test_show_confirmed_list_prints_placeholder_when_empty(capsys):
    view = ReleaseView()

    view.show_confirmed_list([], page=0, page_size=5)

    out = capsys.readouterr().out
    assert "없" in out


def test_show_confirmed_list_shows_pagination_hint(capsys):
    view = ReleaseView()
    entries = _make_entries(7)

    view.show_confirmed_list(entries, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "외 2건" in out
    assert "[N] 다음페이지" in out


def test_show_confirmed_list_omits_pagination_hint_on_last_page(capsys):
    view = ReleaseView()
    entries = _make_entries(5)

    view.show_confirmed_list(entries, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "다음페이지" not in out


def test_show_no_confirmed_orders_message(capsys):
    view = ReleaseView()

    view.show_no_confirmed_orders_message()

    out = capsys.readouterr().out
    assert "없" in out


def test_prompt_order_selection_returns_raw_input(monkeypatch):
    view = ReleaseView()
    monkeypatch.setattr("builtins.input", lambda *_args: "1")

    assert view.prompt_order_selection() == "1"


def test_show_selection_error_prints_message(capsys):
    view = ReleaseView()

    view.show_selection_error("잘못된 번호입니다.")

    out = capsys.readouterr().out
    assert "잘못된 번호입니다." in out


def test_show_release_result_prints_formatted_datetime_and_transition(capsys):
    view = ReleaseView()

    view.show_release_result(
        order_id="ORD-20260416-0042",
        released_quantity=150,
        released_at="2026-04-16T09:34:02+00:00",
        old_status="CONFIRMED",
        new_status="RELEASE",
    )

    out = capsys.readouterr().out
    assert "ORD-20260416-0042" in out
    assert "150" in out
    assert "2026-04-16 09:34:02" in out
    assert "CONFIRMED → [RELEASE]" in out
