"""Controller stub for [6] 출고 처리. Real flow implemented in Phase 6."""


class ReleaseController:
    def __init__(self, order_repo, sample_repo, view):
        self.order_repo = order_repo
        self.sample_repo = sample_repo
        self.view = view

    def run(self) -> None:
        self.view.show_message(">> 출고 처리 기능은 아직 구현되지 않았습니다.")
