"""Tests for SampleController register/list/search flow (SPEC.md §3.2)."""

import pytest

from sample_order_system.controllers.sample_controller import SampleController
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def repo(tmp_path):
    store = JsonFileStore(tmp_path / "samples.json")
    return SampleRepository(store)


class FakeSampleView:
    def __init__(self, submenu_choices=None, registration_input=None,
                 list_navigation=None, search_keyword=None):
        self.submenu_choices = list(submenu_choices or [])
        self.registration_input = registration_input
        self.list_navigation = list(list_navigation or [])
        self.search_keyword = search_keyword

        self.registration_results = []
        self.registration_errors = []
        self.list_calls = []  # (samples, page, page_size)
        self.search_calls = []
        self.messages = []

    def show_message(self, msg):
        self.messages.append(msg)

    def show_submenu(self):
        return self.submenu_choices.pop(0)

    def prompt_registration_input(self):
        return self.registration_input

    def show_registration_result(self, sample):
        self.registration_results.append(sample)

    def show_registration_error(self, message):
        self.registration_errors.append(message)

    def show_sample_list(self, samples, page, page_size):
        self.list_calls.append((samples, page, page_size))

    def show_search_results(self, samples, page, page_size):
        self.search_calls.append((samples, page, page_size))

    def prompt_list_navigation(self):
        return self.list_navigation.pop(0)

    def prompt_search_keyword(self):
        return self.search_keyword


def _make_samples(repo, n):
    for i in range(1, n + 1):
        repo.create(
            name=f"Sample {i}",
            avg_production_time_min=0.5,
            yield_=0.9,
            stock=100 + i,
            id=f"S-{i:03d}",
        )


def test_register_flow_creates_sample_and_shows_result(repo):
    view = FakeSampleView(
        registration_input={
            "id": "S-006",
            "name": "New Sample",
            "avg_production_time_min": "0.4",
            "yield_": "0.9",
        }
    )
    controller = SampleController(repo, view)

    controller._register_flow()

    stored = repo.get_by_id("S-006")
    assert stored is not None
    assert stored.name == "New Sample"
    assert len(view.registration_results) == 1
    assert view.registration_results[0].id == "S-006"
    assert len(view.registration_errors) == 0


def test_register_flow_shows_error_on_duplicate_id(repo):
    repo.create(name="Existing", avg_production_time_min=1, yield_=0.9, stock=0, id="S-001")
    view = FakeSampleView(
        registration_input={
            "id": "S-001",
            "name": "Dup",
            "avg_production_time_min": "0.4",
            "yield_": "0.9",
        }
    )
    controller = SampleController(repo, view)

    controller._register_flow()

    assert len(view.registration_errors) == 1
    assert len(view.registration_results) == 0


def test_list_flow_passes_all_samples_and_page_0_to_view_initially(repo):
    _make_samples(repo, 3)
    view = FakeSampleView(list_navigation=["0"])
    controller = SampleController(repo, view)

    controller._list_flow()

    assert len(view.list_calls) == 1
    samples, page, page_size = view.list_calls[0]
    assert {s.id for s in samples} == {"S-001", "S-002", "S-003"}
    assert page == 0
    assert page_size == SampleController.PAGE_SIZE


def test_list_flow_advances_page_when_navigation_input_is_n_and_next_page_exists(repo):
    _make_samples(repo, 7)
    view = FakeSampleView(list_navigation=["n", "0"])
    controller = SampleController(repo, view)

    controller._list_flow()

    assert len(view.list_calls) == 2
    assert view.list_calls[0][1] == 0
    assert view.list_calls[1][1] == 1


def test_list_flow_returns_to_submenu_on_non_n_navigation_input(repo):
    _make_samples(repo, 7)
    view = FakeSampleView(list_navigation=["x"])
    controller = SampleController(repo, view)

    controller._list_flow()

    assert len(view.list_calls) == 1


def test_list_flow_returns_to_submenu_when_n_pressed_on_last_page(repo):
    _make_samples(repo, 5)
    view = FakeSampleView(list_navigation=["n"])
    controller = SampleController(repo, view)

    controller._list_flow()

    assert len(view.list_calls) == 1


def test_search_flow_passes_matching_samples_and_page_0_to_view(repo):
    _make_samples(repo, 3)
    view = FakeSampleView(search_keyword="Sample", list_navigation=["0"])
    controller = SampleController(repo, view)

    controller._search_flow()

    assert len(view.search_calls) == 1
    samples, page, page_size = view.search_calls[0]
    assert {s.id for s in samples} == {"S-001", "S-002", "S-003"}
    assert page == 0


def test_search_flow_passes_empty_list_when_no_match(repo):
    _make_samples(repo, 3)
    view = FakeSampleView(search_keyword="nonexistent")
    controller = SampleController(repo, view)

    controller._search_flow()

    assert len(view.search_calls) == 1
    samples, page, page_size = view.search_calls[0]
    assert samples == []


def test_search_flow_paginates_like_list_flow(repo):
    _make_samples(repo, 7)
    view = FakeSampleView(search_keyword="Sample", list_navigation=["n", "0"])
    controller = SampleController(repo, view)

    controller._search_flow()

    assert len(view.search_calls) == 2
    assert view.search_calls[0][1] == 0
    assert view.search_calls[1][1] == 1


def test_run_loop_dispatches_submenu_choices_and_returns_on_0(repo, monkeypatch):
    calls = []
    controller = SampleController(repo, FakeSampleView(submenu_choices=["1", "2", "3", "0"]))
    monkeypatch.setattr(controller, "_register_flow", lambda: calls.append("register"))
    monkeypatch.setattr(controller, "_list_flow", lambda: calls.append("list"))
    monkeypatch.setattr(controller, "_search_flow", lambda: calls.append("search"))

    controller.run()

    assert calls == ["register", "list", "search"]
