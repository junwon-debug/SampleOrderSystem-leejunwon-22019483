"""Controller for [2] 시료 주문 (SPEC.md §3.3, SCREEN_SPEC.md §3)."""
from datetime import date

from sample_order_system.models.order_id import next_order_id


class OrderController:
    def __init__(self, order_repo, sample_repo, view):
        self.order_repo = order_repo
        self.sample_repo = sample_repo
        self.view = view

    def run(self) -> None:
        self._register_flow()

    def _register_flow(self) -> None:
        data = self.view.prompt_order_input()

        sample = self.sample_repo.get_by_id(data["sample_id"])
        if sample is None:
            self.view.show_order_error("등록되지 않은 시료 ID입니다.")
            return

        customer_name = data["customer_name"].strip()
        if not customer_name:
            self.view.show_order_error("고객명을 입력해야 합니다.")
            return

        try:
            quantity = int(data["quantity"])
        except (TypeError, ValueError):
            self.view.show_order_error("주문 수량은 숫자로 입력해야 합니다.")
            return
        if quantity <= 0:
            self.view.show_order_error("주문 수량은 1 이상이어야 합니다.")
            return

        choice = self.view.show_order_confirmation(sample, customer_name, quantity)
        if choice != "Y":
            self.view.show_order_cancelled()
            return

        order_id = next_order_id(
            [order.order_id for order in self.order_repo.list_all()], date.today()
        )
        order = self.order_repo.create(
            sample_id=sample.id,
            customer_name=customer_name,
            quantity=quantity,
            order_id=order_id,
        )
        self.view.show_order_result(order.order_id, order.status)
