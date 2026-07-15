"""Console UI for [2] 시료 주문 (SCREEN_SPEC.md §3)."""


class OrderView:
    def show_message(self, msg: str) -> None:
        print(msg)

    def prompt_order_input(self) -> dict:
        sample_id = input(" 시료 ID   > ")
        customer_name = input(" 고객명    > ")
        quantity = input(" 주문 수량 > ")
        return {
            "sample_id": sample_id,
            "customer_name": customer_name,
            "quantity": quantity,
        }

    def show_order_confirmation(self, sample, customer_name: str, quantity: int) -> str:
        print(" 입력 내용 확인")
        print(f" 시료    {sample.name} ({sample.id})")
        print(f" 고객    {customer_name}")
        print(f" 수량    {quantity} ea")
        print()
        print(" [Y] 예약 접수   [N] 취소")
        return input(" 선택 > ")

    def show_order_result(self, order_id: str, status: str) -> None:
        print(" 예약 접수 완료.")
        print()
        print(f" 주문번호   {order_id}")
        print(f" 현재 상태  [{status}]")
        print()
        print(" ※ 재고 확인은 [3] 승인 메뉴에서 직접 진행하세요.")

    def show_order_error(self, message: str) -> None:
        print(f" {message}")

    def show_order_cancelled(self) -> None:
        print(" 취소되었습니다.")
