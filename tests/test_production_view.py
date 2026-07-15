"""Tests for ProductionView console screens (SCREEN_SPEC.md §6)."""

from sample_order_system.models.production_line_service import CurrentJobView, WaitingJobView
from sample_order_system.views.production_view import ProductionView


def _make_current_job():
    return CurrentJobView(
        order_id="ORD-20260416-0038",
        sample_id="S-003",
        sample_name="SiC 파워기판-6인치",
        order_quantity=80,
        current_stock=30,
        shortage_qty=50,
        actual_production_qty=54,
        yield_=0.92,
        total_production_minutes=49.0,
        progress_pct=72.0,
        estimated_completion_at="2026-04-16T09:49:00+00:00",
    )


def _make_waiting_jobs():
    return [
        WaitingJobView(
            order=1,
            order_id="ORD-0040",
            sample_id="S-005",
            sample_name="산화막 웨이퍼-SiO2",
            order_quantity=150,
            shortage_qty=150,
            actual_production_qty=190,
            estimated_completion_at="2026-04-16T11:43:00+00:00",
        ),
        WaitingJobView(
            order=2,
            order_id="ORD-0043",
            sample_id="S-003",
            sample_name="SiC 파워기판-6인치",
            order_quantity=200,
            shortage_qty=170,
            actual_production_qty=206,
            estimated_completion_at="2026-04-16T14:28:00+00:00",
        ),
    ]


def test_show_current_job_prints_order_sample_progress_and_eta(capsys):
    view = ProductionView()

    view.show_current_job(_make_current_job())

    out = capsys.readouterr().out
    assert "ORD-20260416-0038" in out
    assert "SiC 파워기판-6인치" in out
    assert "80" in out
    assert "30" in out
    assert "50" in out
    assert "54" in out
    assert "72%" in out
    assert "09:49" in out


def test_show_current_job_prints_idle_message_when_none(capsys):
    view = ProductionView()

    view.show_current_job(None)

    out = capsys.readouterr().out
    assert "없" in out


def test_show_waiting_queue_prints_rows_in_fifo_order(capsys):
    view = ProductionView()

    view.show_waiting_queue(_make_waiting_jobs())

    out = capsys.readouterr().out
    assert out.index("ORD-0040") < out.index("ORD-0043")
    assert "산화막 웨이퍼-SiO2" in out
    assert "SiC 파워기판-6인치" in out
    assert "150" in out
    assert "170" in out
    assert "190" in out
    assert "206" in out


def test_show_waiting_queue_prints_empty_message_when_no_entries(capsys):
    view = ProductionView()

    view.show_waiting_queue([])

    out = capsys.readouterr().out
    assert "없" in out
