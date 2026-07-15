"""Tests for MonitoringView screens (SCREEN_SPEC.md §5)."""

from sample_order_system.models.sample import Sample
from sample_order_system.views.monitoring_view import MonitoringView


def _sample(sample_id="S-001", name="Sample", stock=0):
    return Sample(
        id=sample_id,
        name=name,
        avg_production_time_min=1.0,
        yield_=0.9,
        stock=stock,
    )


def _entry(sample_id="S-001", name="Sample", stock=0, status="여유", pct=0.0):
    return {
        "sample": _sample(sample_id, name, stock),
        "stock": stock,
        "status": status,
        "remaining_pct": pct,
    }


class TestShowOrderCounts:
    def test_prints_all_four_status_lines(self, capsys):
        view = MonitoringView()
        counts = {"RESERVED": 3, "CONFIRMED": 8, "PRODUCING": 3, "RELEASE": 18}

        view.show_order_counts(counts)

        out = capsys.readouterr().out
        assert "RESERVED" in out and "3" in out
        assert "CONFIRMED" in out and "8" in out
        assert "PRODUCING" in out
        assert "RELEASE" in out and "18" in out

    def test_producing_row_shows_production_line_annotation(self, capsys):
        view = MonitoringView()
        counts = {"RESERVED": 0, "CONFIRMED": 0, "PRODUCING": 5, "RELEASE": 0}

        view.show_order_counts(counts)

        out = capsys.readouterr().out
        producing_line = next(line for line in out.splitlines() if "PRODUCING" in line)
        assert "생산라인 대기" in producing_line


class TestShowStockReport:
    def test_shows_status_labels(self, capsys):
        view = MonitoringView()
        report = [
            _entry(sample_id="S-001", name="여유시료", stock=480, status="여유", pct=96.0),
            _entry(sample_id="S-002", name="부족시료", stock=30, status="부족", pct=6.0),
            _entry(sample_id="S-003", name="고갈시료", stock=0, status="고갈", pct=0.0),
        ]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "[여유]" in out
        assert "[부족]" in out
        assert "[고갈]" in out
        assert "여유시료" in out
        assert "부족시료" in out
        assert "고갈시료" in out

    def test_shows_only_current_page_slice(self, capsys):
        view = MonitoringView()
        report = [_entry(sample_id=f"S-{i:03d}", name=f"시료{i}", stock=i) for i in range(1, 8)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        for i in range(1, 6):
            assert f"시료{i}" in out
        for i in range(6, 8):
            assert f"시료{i}" not in out

    def test_shows_next_page_hint_when_more_remain(self, capsys):
        view = MonitoringView()
        report = [_entry(sample_id=f"S-{i:03d}", name=f"시료{i}", stock=i) for i in range(1, 8)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "외 2종" in out
        assert "다음페이지" in out

    def test_no_next_page_hint_when_all_shown(self, capsys):
        view = MonitoringView()
        report = [_entry(sample_id=f"S-{i:03d}", name=f"시료{i}", stock=i) for i in range(1, 4)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "다음페이지" not in out

    def test_empty_report_shows_no_samples_message(self, capsys):
        view = MonitoringView()

        view.show_stock_report([], page=0, page_size=5)

        out = capsys.readouterr().out
        assert "등록된 시료가 없습니다" in out

    def test_bar_graph_zero_percent_is_all_empty_blocks(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=0.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "░" * 10 in out
        assert "█" not in out

    def test_bar_graph_fifty_percent_is_five_filled_blocks(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=50.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "█" * 5 + "░" * 5 in out

    def test_bar_graph_eighty_percent_is_eight_filled_blocks(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=80.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "█" * 8 + "░" * 2 in out

    def test_bar_graph_rounds_forty_four_percent_to_four_filled_blocks(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=44.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "█" * 4 + "░" * 6 in out
        assert "44%" in out

    def test_bar_graph_rounds_six_percent_to_one_filled_block(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=6.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "█" * 1 + "░" * 9 in out
        assert "6%" in out

    def test_bar_graph_hundred_percent_is_ten_filled_blocks(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=100.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "█" * 10 in out

    def test_bar_graph_over_hundred_percent_clamps_bar_but_shows_real_percent(self, capsys):
        view = MonitoringView()
        report = [_entry(pct=182.0)]

        view.show_stock_report(report, page=0, page_size=5)

        out = capsys.readouterr().out
        assert "█" * 10 in out
        assert "182%" in out
