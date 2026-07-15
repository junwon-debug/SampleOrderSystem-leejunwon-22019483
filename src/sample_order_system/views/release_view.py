"""Console UI for [6] 출고 처리 (SCREEN_SPEC.md §7)."""

from datetime import datetime


class ReleaseView:
    def show_message(self, msg: str) -> None:
        print(msg)

    def show_confirmed_list(self, entries: list, page: int, page_size: int) -> None:
        if not entries:
            print(" 출고 가능한 주문이 없습니다.")
            return

        print(f" 출고 대기 중인 주문 목록 (CONFIRMED)  (총 {len(entries)}건)")
        print()
        start = page * page_size
        end = start + page_size
        page_entries = entries[start:end]

        print(" 번호  주문번호        고객            시료            수량")
        for i, entry in enumerate(page_entries, start=1):
            order = entry["order"]
            sample_name = entry["sample_name"]
            print(
                f" [{i}]   {order.order_id:<15} {order.customer_name:<15} "
                f"{sample_name:<15} {order.quantity} ea"
            )

        remaining = len(entries) - end
        if remaining > 0:
            print()
            print(f" ...외 {remaining}건   [N] 다음페이지")

    def show_no_confirmed_orders_message(self) -> None:
        print(" 출고 가능한 주문이 없습니다.")

    def prompt_order_selection(self) -> str:
        return input(" 출고할 번호 > ")

    def show_selection_error(self, message: str) -> None:
        print(f" {message}")

    def show_release_result(
        self,
        order_id: str,
        released_quantity: int,
        released_at: str,
        old_status: str,
        new_status: str,
    ) -> None:
        formatted_at = datetime.fromisoformat(released_at).strftime("%Y-%m-%d %H:%M:%S")
        print(" 출고 처리 완료.")
        print()
        print(f" 주문번호   {order_id}")
        print(f" 출고수량   {released_quantity} ea")
        print(f" 처리일시   {formatted_at}")
        print(f" 상태       {old_status} → [{new_status}]")
