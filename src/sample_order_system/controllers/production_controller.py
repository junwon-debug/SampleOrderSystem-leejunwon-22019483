"""Controller for [5] 생산라인 조회 (SCREEN_SPEC.md §6, Phase 5 PLAN §6-1)."""


class ProductionController:
    def __init__(self, production_line_service, view):
        self.production_line_service = production_line_service
        self.view = view

    def run(self) -> None:
        self.production_line_service.process()
        current = self.production_line_service.current_job_view()
        waiting = self.production_line_service.waiting_queue_view()
        self.view.show_current_job(current)
        self.view.show_waiting_queue(waiting)
