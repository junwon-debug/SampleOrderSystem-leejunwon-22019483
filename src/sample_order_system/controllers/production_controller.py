"""Controller stub for [5] 생산라인 조회. Real flow implemented in Phase 5."""


class ProductionController:
    def __init__(self, order_repo, view):
        self.order_repo = order_repo
        self.view = view

    def run(self) -> None:
        self.view.show_message(">> 생산라인 조회 기능은 아직 구현되지 않았습니다.")
