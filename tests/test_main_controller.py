"""Verifies MainController dispatches to the correct sub-controller per menu
choice, and that stub sub-controllers run without error (MVC scaffold
smoke test — no real business logic in this Phase)."""

import pytest

from sample_order_system.controllers.main_controller import MainController


class FakeMainView:
    def __init__(self, choices):
        self._choices = list(choices)
        self.messages = []
        self.invalid_count = 0

    def show_main_menu(self):
        return self._choices.pop(0)

    def show_message(self, msg):
        self.messages.append(msg)

    def show_invalid(self):
        self.invalid_count += 1


class RecordingSubController:
    def __init__(self):
        self.calls = 0

    def run(self):
        self.calls += 1


class RecordingProductionLineService:
    def __init__(self):
        self.calls = 0

    def process(self):
        self.calls += 1


def _build_controller(choices):
    subs = {
        "sample": RecordingSubController(),
        "order": RecordingSubController(),
        "approval": RecordingSubController(),
        "monitoring": RecordingSubController(),
        "production": RecordingSubController(),
        "release": RecordingSubController(),
    }
    view = FakeMainView(choices)
    production_line_service = RecordingProductionLineService()
    controller = MainController(
        sample_controller=subs["sample"],
        order_controller=subs["order"],
        approval_controller=subs["approval"],
        monitoring_controller=subs["monitoring"],
        production_controller=subs["production"],
        release_controller=subs["release"],
        production_line_service=production_line_service,
        view=view,
    )
    subs["view"] = view
    subs["production_line_service"] = production_line_service
    return controller, subs


def test_menu_choice_1_dispatches_to_sample_controller():
    controller, subs = _build_controller(["1", "0"])

    controller.run()

    assert subs["sample"].calls == 1


def test_menu_choice_0_exits_loop():
    controller, subs = _build_controller(["0"])

    controller.run()

    assert subs["sample"].calls == 0
    assert subs["order"].calls == 0


@pytest.mark.parametrize(
    "choice, key",
    [
        ("2", "order"),
        ("3", "approval"),
        ("4", "monitoring"),
        ("5", "production"),
        ("6", "release"),
    ],
)
def test_each_submenu_choice_dispatches_to_correct_controller(choice, key):
    controller, subs = _build_controller([choice, "0"])

    controller.run()

    assert subs[key].calls == 1


class FakeSubView:
    def __init__(self):
        self.messages = []

    def show_message(self, msg):
        self.messages.append(msg)


def test_run_calls_production_line_service_process_on_every_loop_iteration():
    controller, subs = _build_controller(["1", "2", "0"])

    controller.run()

    # once per loop iteration: "1", "2", "0" => 3 iterations
    assert subs["production_line_service"].calls == 3
