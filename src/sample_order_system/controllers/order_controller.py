"""Controller stub for [2] 시료 주문. Real flow implemented in Phase 3."""


class OrderController:
    def __init__(self, order_repo, view):
        self.order_repo = order_repo
        self.view = view

    def run(self) -> None:
        self.view.show_message(">> 시료 주문 기능은 아직 구현되지 않았습니다.")
