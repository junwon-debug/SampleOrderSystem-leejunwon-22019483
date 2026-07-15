"""Tests for SampleView console screen output/input (SCREEN_SPEC.md §2)."""

from sample_order_system.models.sample import Sample
from sample_order_system.views.sample_view import SampleView


def _make_samples(n):
    return [
        Sample(
            id=f"S-{i:03d}",
            name=f"Sample {i}",
            avg_production_time_min=0.5,
            yield_=0.9,
            stock=100 + i,
        )
        for i in range(1, n + 1)
    ]


def test_show_sample_list_prints_header_and_rows(capsys):
    view = SampleView()
    samples = _make_samples(2)

    view.show_sample_list(samples, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "총 2종" in out
    assert "S-001" in out
    assert "Sample 1" in out
    assert "S-002" in out
    assert "Sample 2" in out


def test_show_sample_list_prints_placeholder_when_empty(capsys):
    view = SampleView()

    view.show_sample_list([], page=0, page_size=5)

    out = capsys.readouterr().out
    assert "없" in out


def test_show_sample_list_shows_only_page_size_rows_and_next_page_hint(capsys):
    view = SampleView()
    samples = _make_samples(12)

    view.show_sample_list(samples, page=0, page_size=5)

    out = capsys.readouterr().out
    for i in range(1, 6):
        assert f"S-{i:03d}" in out
    for i in range(6, 13):
        assert f"S-{i:03d}" not in out
    assert "외 7종" in out
    assert "[N] 다음페이지" in out


def test_show_sample_list_omits_next_page_hint_on_last_page(capsys):
    view = SampleView()
    samples = _make_samples(5)

    view.show_sample_list(samples, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "다음페이지" not in out


def test_show_sample_list_shows_second_page_rows_when_page_index_1(capsys):
    view = SampleView()
    samples = _make_samples(10)

    view.show_sample_list(samples, page=1, page_size=5)

    out = capsys.readouterr().out
    for i in range(1, 6):
        assert f"S-{i:03d}" not in out
    for i in range(6, 11):
        assert f"S-{i:03d}" in out


def test_show_registration_result_prints_confirmation(capsys):
    view = SampleView()

    view.show_registration_result(
        Sample(id="S-006", name="New Sample", avg_production_time_min=0.4, yield_=0.9, stock=0)
    )

    out = capsys.readouterr().out
    assert "등록 완료" in out
    assert "S-006" in out


def test_show_registration_error_prints_message(capsys):
    view = SampleView()

    view.show_registration_error("이미 존재하는 시료 ID입니다")

    out = capsys.readouterr().out
    assert "이미 존재하는 시료 ID입니다" in out


def test_show_search_results_prints_matches(capsys):
    view = SampleView()
    samples = _make_samples(2)

    view.show_search_results(samples, page=0, page_size=5)

    out = capsys.readouterr().out
    assert "S-001" in out
    assert "S-002" in out


def test_show_search_results_prints_no_match_message(capsys):
    view = SampleView()

    view.show_search_results([], page=0, page_size=5)

    out = capsys.readouterr().out
    assert "없" in out


def test_prompt_registration_input_collects_fields(monkeypatch):
    view = SampleView()
    inputs = iter(["S-006", "New Sample", "0.4", "0.9"])
    monkeypatch.setattr("builtins.input", lambda *_args: next(inputs))

    result = view.prompt_registration_input()

    assert result == {
        "id": "S-006",
        "name": "New Sample",
        "avg_production_time_min": "0.4",
        "yield_": "0.9",
    }


def test_prompt_search_keyword_returns_keyword(monkeypatch):
    view = SampleView()
    monkeypatch.setattr("builtins.input", lambda *_args: "wafer")

    result = view.prompt_search_keyword()

    assert result == "wafer"


def test_prompt_list_navigation_returns_raw_choice(monkeypatch):
    view = SampleView()

    for raw in ("n", "N", "", "0", "x"):
        monkeypatch.setattr("builtins.input", lambda *_args, _raw=raw: _raw)
        assert view.prompt_list_navigation() == raw


def test_show_submenu_returns_choice(monkeypatch):
    view = SampleView()
    monkeypatch.setattr("builtins.input", lambda *_args: "2")

    result = view.show_submenu()

    assert result == "2"


def test_show_submenu_prints_section_header(monkeypatch, capsys):
    view = SampleView()
    monkeypatch.setattr("builtins.input", lambda *_args: "2")

    view.show_submenu()

    out = capsys.readouterr().out
    assert "=" * 69 in out
    assert "[1] 시료 관리" in out
