"""Tests for ProductionController flow (SCREEN_SPEC.md §6, Phase 5 PLAN §6-1)."""

from sample_order_system.controllers.production_controller import ProductionController


class FakeProductionLineService:
    def __init__(self, current_job=None, waiting_queue=None):
        self.process_calls = 0
        self.current_job_view_calls = 0
        self.waiting_queue_view_calls = 0
        self._current_job = current_job
        self._waiting_queue = waiting_queue or []
        self._call_order = []

    def process(self):
        self.process_calls += 1
        self._call_order.append("process")

    def current_job_view(self):
        self.current_job_view_calls += 1
        self._call_order.append("current_job_view")
        return self._current_job

    def waiting_queue_view(self):
        self.waiting_queue_view_calls += 1
        self._call_order.append("waiting_queue_view")
        return self._waiting_queue


class FakeProductionView:
    def __init__(self):
        self.current_jobs_shown = []
        self.waiting_queues_shown = []

    def show_current_job(self, job):
        self.current_jobs_shown.append(job)

    def show_waiting_queue(self, jobs):
        self.waiting_queues_shown.append(jobs)


def test_run_calls_process_before_rendering_screens():
    service = FakeProductionLineService(current_job="JOB", waiting_queue=["Q1"])
    view = FakeProductionView()
    controller = ProductionController(service, view)

    controller.run()

    assert service._call_order[0] == "process"
    assert service.process_calls == 1


def test_run_shows_current_job_and_waiting_queue_from_service():
    service = FakeProductionLineService(current_job="JOB", waiting_queue=["Q1", "Q2"])
    view = FakeProductionView()
    controller = ProductionController(service, view)

    controller.run()

    assert view.current_jobs_shown == ["JOB"]
    assert view.waiting_queues_shown == [["Q1", "Q2"]]
