"""Console UI for the top-level main menu (SCREEN_SPEC.md §1).

Summary figures that can be computed from the repositories in this Phase
(sample count / total stock / total order count) are shown; the
"생산라인 대기 건수" figure is temporarily approximated as the count of
PRODUCING-status orders until a dedicated production-queue model exists
(see Phase 1 plan §8 / Open Question 4).
"""

from sample_order_system.models.order import OrderStatus


class MainView:
    MENU_CHOICES_TEXT = """ [1] 시료 관리 (등록/목록/검색)
 [2] 시료 주문 (예약 접수)
 [3] 주문 승인/거절
 [4] 모니터링 (주문량/재고량 확인)
 [5] 생산라인 조회
 [6] 출고 처리
 [0] 종료
----------------------------------------------
"""

    def __init__(self, sample_repo=None, order_repo=None):
        self.sample_repo = sample_repo
        self.order_repo = order_repo

    def build_summary(self) -> dict:
        samples = self.sample_repo.list_all() if self.sample_repo else []
        orders = self.order_repo.list_all() if self.order_repo else []
        producing_count = sum(1 for o in orders if o.status == OrderStatus.PRODUCING.value)
        return {
            "sample_count": len(samples),
            "total_stock": sum(s.stock for s in samples),
            "order_count": len(orders),
            "producing_count": producing_count,
        }

    def show_main_menu(self) -> str:
        summary = self.build_summary()
        print(
            "\n"
            "==============================================\n"
            " S-Semi 반도체 시료 생산주문관리 시스템\n"
            "==============================================\n"
            f" 등록 시료 {summary['sample_count']}종     "
            f"총 재고 {summary['total_stock']} ea\n"
            f" 전체 주문 {summary['order_count']}건     "
            f"생산라인 {summary['producing_count']}건 대기\n"
            "----------------------------------------------\n"
            f"{self.MENU_CHOICES_TEXT}"
        )
        return input("메뉴를 선택하세요: ").strip()

    def show_message(self, msg: str) -> None:
        print(msg)

    def show_invalid(self) -> None:
        print(">> 잘못된 입력입니다. 다시 선택해주세요.")
