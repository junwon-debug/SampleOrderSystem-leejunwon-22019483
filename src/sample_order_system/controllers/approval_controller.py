"""Controller for [3] 주문 승인/거절 (SPEC.md §3.4, §3.4.1, SCREEN_SPEC.md §4)."""

from sample_order_system.models.fifo_allocation import evaluate_allocation
from sample_order_system.models.order import OrderStatus


class ApprovalController:
    PAGE_SIZE = 5

    def __init__(self, order_repo, sample_repo, queue_repo, view):
        self.order_repo = order_repo
        self.sample_repo = sample_repo
        self.queue_repo = queue_repo
        self.view = view

    def run(self) -> None:
        orders = self.order_repo.list_by_status(OrderStatus.RESERVED)
        if not orders:
            self.view.show_no_reserved_orders_message()
            return

        entries = [
            {"order": order, "sample_name": self._sample_name(order.sample_id)}
            for order in orders
        ]

        page = 0
        while True:
            self.view.show_reserved_list(entries, page, self.PAGE_SIZE)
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
        sample = self.sample_repo.get_by_id(order.sample_id)

        queued_production_qty = sum(
            e.actual_production_qty - e.units_produced
            for e in self.queue_repo.list_by_sample(order.sample_id)
        )
        preceding_unfulfilled_qty = sum(
            o.quantity
            for o in self.order_repo.list_all()
            if o.sample_id == order.sample_id
            and o.status in (OrderStatus.CONFIRMED.value, OrderStatus.PRODUCING.value)
        )

        try:
            result = evaluate_allocation(
                order_quantity=order.quantity,
                current_stock=sample.stock,
                queued_production_qty=queued_production_qty,
                preceding_unfulfilled_qty=preceding_unfulfilled_qty,
                yield_=sample.yield_,
                avg_production_time_min=sample.avg_production_time_min,
            )
        except ValueError as exc:
            self.view.show_selection_error(str(exc))
            return

        self.view.show_allocation_check(
            sample_name=sample.name,
            current_stock=sample.stock,
            order_quantity=order.quantity,
            result=result,
        )
        choice = self.view.prompt_approval_or_rejection()

        if choice == "Y":
            updated = self.order_repo.transition_status(order.order_id, result.new_status)
            if result.new_status == OrderStatus.PRODUCING:
                self.queue_repo.create(
                    order_id=order.order_id,
                    sample_id=order.sample_id,
                    shortage_qty=result.shortage_qty,
                    actual_production_qty=result.actual_production_qty,
                )
            self.view.show_approval_result(
                updated.order_id, OrderStatus.RESERVED.value, updated.status
            )
        else:
            updated = self.order_repo.transition_status(order.order_id, OrderStatus.REJECTED)
            self.view.show_rejection_result(updated.order_id)
