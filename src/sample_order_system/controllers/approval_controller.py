"""Controller stub for [3] 주문 승인/거절. Real flow implemented in Phase 4."""


class ApprovalController:
    def __init__(self, order_repo, view):
        self.order_repo = order_repo
        self.view = view

    def run(self) -> None:
        self.view.show_message(">> 주문 승인/거절 기능은 아직 구현되지 않았습니다.")
