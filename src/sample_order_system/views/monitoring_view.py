"""Console UI for [4] 모니터링 (SCREEN_SPEC.md §5)."""


class MonitoringView:
    def show_message(self, msg: str) -> None:
        print(msg)

    def show_submenu(self) -> str:
        print("=" * 69)
        print(" [4] 모니터링")
        print("-" * 69)
        print(" [1] 주문량 확인   [2] 재고량 확인   [0] 뒤로")
        return input(" 선택 > ")

    def show_order_counts(self, counts: dict) -> None:
        print(" 상태별 주문 현황")
        for status in ("RESERVED", "CONFIRMED", "PRODUCING", "RELEASE"):
            line = f" [{status}]  {counts.get(status, 0)}건"
            if status == "PRODUCING":
                line += "  ← 생산라인 대기"
            print(line)

    def _render_bar(self, pct: float) -> str:
        filled = min(10, round(pct / 10))
        empty = 10 - filled
        return "█" * filled + "░" * empty

    def _print_stock_table(self, report: list, page: int, page_size: int) -> None:
        start = page * page_size
        end = start + page_size
        page_entries = report[start:end]

        print(" 시료명              재고     상태    잔여율")
        for entry in page_entries:
            sample = entry["sample"]
            pct = entry["remaining_pct"]
            bar = self._render_bar(pct)
            print(
                f" {sample.name:<18}  {entry['stock']:>4} ea  [{entry['status']}]  "
                f"{bar} {round(pct)}%"
            )

        remaining = len(report) - end
        if remaining > 0:
            print()
            print(f" ...외 {remaining}종   [N] 다음페이지")

    def show_stock_report(self, report: list, page: int, page_size: int) -> None:
        if not report:
            print(" 등록된 시료가 없습니다.")
            return

        print(" 재고 현황")
        self._print_stock_table(report, page, page_size)

    def prompt_list_navigation(self) -> str:
        return input(" 선택 > ")
