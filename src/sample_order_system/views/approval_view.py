"""Console UI for [3] 주문 승인/거절 (SCREEN_SPEC.md §4)."""

from sample_order_system.models.order import OrderStatus


class ApprovalView:
    PAGE_SIZE = 5

    def show_message(self, msg: str) -> None:
        print(msg)

    def show_reserved_list(self, entries: list, page: int, page_size: int) -> None:
        if not entries:
            print(" 승인 대기 중인 예약 목록이 없습니다.")
            return

        print(f" 승인 대기 중인 예약 목록 (RESERVED)  (총 {len(entries)}건)")
        print()
        start = page * page_size
        end = start + page_size
        page_entries = entries[start:end]

        print(" 번호  주문번호        고객            시료            수량  상태")
        for i, entry in enumerate(page_entries, start=1):
            order = entry["order"]
            sample_name = entry["sample_name"]
            print(
                f" [{i}]   {order.order_id:<15} {order.customer_name:<15} "
                f"{sample_name:<15} {order.quantity} ea  {order.status}"
            )

        remaining = len(entries) - end
        if remaining > 0:
            print()
            print(f" ...외 {remaining}건   [N] 다음페이지")

    def show_no_reserved_orders_message(self) -> None:
        print(" 승인 대기 중인 예약 목록이 없습니다.")

    def prompt_order_selection(self) -> str:
        return input(" 승인할 번호 > ")

    def show_selection_error(self, message: str) -> None:
        print(f" {message}")

    def show_allocation_check(self, sample_name: str, current_stock: int, order_quantity: int, result) -> None:
        print(" 재고 확인 중...")
        print(f" 시료  {sample_name}   현재 재고  {current_stock} ea")
        if result.shortage_qty > 0:
            print(
                f" 주문 수량 {order_quantity} ea    부족분  {result.shortage_qty} ea  ← 이 수량만 생산"
            )
            print()
            print(
                f" 재고 부족. 부족분 {result.shortage_qty} ea 승인하시겠습니까? "
                f"(실생산량 {result.actual_production_qty} ea / {result.estimated_production_minutes} min)"
            )
        else:
            print(f" 주문 수량 {order_quantity} ea")
            print()
            print(" 재고 충분. 승인하시겠습니까?")
        print()
        print(" [Y] 승인   [N] 주문 거절")

    def prompt_approval_or_rejection(self) -> str:
        return input(" 선택 > ")

    def show_approval_result(self, order_id: str, old_status: str, new_status: str) -> None:
        print(" 승인 완료.")
        print()
        print(f" 주문번호   {order_id}")
        print(f" 상태 변경  {old_status} → [{new_status}]")

    def show_rejection_result(
        self,
        order_id: str,
        old_status: str = OrderStatus.RESERVED.value,
        new_status: str = OrderStatus.REJECTED.value,
    ) -> None:
        print(" 거절 완료.")
        print()
        print(f" 주문번호   {order_id}")
        print(f" 상태 변경  {old_status} → [{new_status}]")
