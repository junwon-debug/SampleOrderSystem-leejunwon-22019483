"""Controller for [6] 출고 처리 (SPEC.md §3.7, SCREEN_SPEC.md §7)."""

from sample_order_system.models.order import OrderStatus


class ReleaseController:
    PAGE_SIZE = 5

    def __init__(self, order_repo, sample_repo, view):
        self.order_repo = order_repo
        self.sample_repo = sample_repo
        self.view = view

    def run(self) -> None:
        orders = self.order_repo.list_by_status(OrderStatus.CONFIRMED)
        if not orders:
            self.view.show_no_confirmed_orders_message()
            return

        entries = [
            {"order": order, "sample_name": self._sample_name(order.sample_id)}
            for order in orders
        ]

        page = 0
        while True:
            self.view.show_confirmed_list(entries, page, self.PAGE_SIZE)
            has_next_page = (page + 1) * self.PAGE_SIZE < len(entries)
            choice = self.view.prompt_order_selection()

            if choice in ("n", "N") and has_next_page:
                page += 1
                continue

            selected = self._resolve_selection(choice, entries, page)
            if selected is None:
                self.view.show_selection_error("잘못된 번호입니다.")
                return

            self._process_order(selected["order"])
            return

    def _sample_name(self, sample_id: str) -> str:
        sample = self.sample_repo.get_by_id(sample_id)
        return sample.name if sample is not None else sample_id

    def _resolve_selection(self, choice: str, entries: list, page: int):
        try:
            relative_index = int(choice)
        except (TypeError, ValueError):
            return None
        if relative_index < 1:
            return None

        start = page * self.PAGE_SIZE
        end = start + self.PAGE_SIZE
        page_entries = entries[start:end]
        if relative_index > len(page_entries):
            return None
        return page_entries[relative_index - 1]

    def _process_order(self, order) -> None:
        updated = self.order_repo.transition_status(order.order_id, OrderStatus.RELEASE)
        self.sample_repo.adjust_stock(order.sample_id, -order.quantity)

        self.view.show_release_result(
            order_id=updated.order_id,
            released_quantity=updated.quantity,
            released_at=updated.released_at,
            old_status=OrderStatus.CONFIRMED.value,
            new_status=updated.status,
        )
