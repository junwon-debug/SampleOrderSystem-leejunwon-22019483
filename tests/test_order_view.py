"""Tests for OrderView console screens (SCREEN_SPEC.md §3)."""

from sample_order_system.models.sample import Sample
from sample_order_system.views.order_view import OrderView


def test_prompt_order_input_collects_fields(monkeypatch):
    view = OrderView()
    inputs = iter(["S-003", "삼성전자 파운드리", "200"])
    monkeypatch.setattr("builtins.input", lambda *_args: next(inputs))

    result = view.prompt_order_input()

    assert result == {
        "sample_id": "S-003",
        "customer_name": "삼성전자 파운드리",
        "quantity": "200",
    }


def test_show_order_confirmation_prints_summary_and_prompts(monkeypatch, capsys):
    view = OrderView()
    monkeypatch.setattr("builtins.input", lambda *_args: "Y")
    sample = Sample(
        id="S-003", name="SiC 파워기판-6인치", avg_production_time_min=0.8, yield_=0.92, stock=30
    )

    result = view.show_order_confirmation(sample, "삼성전자 파운드리", 200)

    out = capsys.readouterr().out
    assert "SiC 파워기판-6인치" in out
    assert "S-003" in out
    assert "삼성전자 파운드리" in out
    assert "200" in out
    assert result == "Y"


def test_show_order_result_prints_order_number_and_status(capsys):
    view = OrderView()

    view.show_order_result("ORD-20260416-0043", "RESERVED")

    out = capsys.readouterr().out
    assert "ORD-20260416-0043" in out
    assert "RESERVED" in out
    assert "※ 재고 확인은 [3] 승인 메뉴에서 직접 진행하세요." in out


def test_show_order_error_prints_message(capsys):
    view = OrderView()

    view.show_order_error("등록되지 않은 시료 ID입니다")

    out = capsys.readouterr().out
    assert "등록되지 않은 시료 ID입니다" in out


def test_show_cancel_message_on_no_confirmation(capsys):
    view = OrderView()

    view.show_order_cancelled()

    out = capsys.readouterr().out
    assert "취소" in out
