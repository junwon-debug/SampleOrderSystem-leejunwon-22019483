"""Controller stub for [4] 모니터링. Real flow implemented in Phase 7."""


class MonitoringController:
    def __init__(self, sample_repo, order_repo, view):
        self.sample_repo = sample_repo
        self.order_repo = order_repo
        self.view = view

    def run(self) -> None:
        self.view.show_message(">> 모니터링 기능은 아직 구현되지 않았습니다.")
