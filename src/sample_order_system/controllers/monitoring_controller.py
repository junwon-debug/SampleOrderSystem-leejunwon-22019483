"""Controller for [4] 모니터링 (SPEC.md §3.5, SCREEN_SPEC.md §5)."""

from sample_order_system.models.monitoring_stats import order_counts_by_status, stock_report


class MonitoringController:
    PAGE_SIZE = 5

    def __init__(self, sample_repo, order_repo, view):
        self.sample_repo = sample_repo
        self.order_repo = order_repo
        self.view = view

    def run(self) -> None:
        while True:
            choice = self.view.show_submenu()
            if choice == "1":
                self._order_count_flow()
            elif choice == "2":
                self._stock_report_flow()
            elif choice == "0":
                break

    def _order_count_flow(self) -> None:
        orders = self.order_repo.list_all()
        counts = order_counts_by_status(orders)
        self.view.show_order_counts(counts)

    def _stock_report_flow(self) -> None:
        samples = self.sample_repo.list_all()
        orders = self.order_repo.list_all()
        report = stock_report(samples, orders)

        if not report:
            self.view.show_stock_report(report, 0, self.PAGE_SIZE)
            return

        page = 0
        while True:
            self.view.show_stock_report(report, page, self.PAGE_SIZE)
            has_next_page = (page + 1) * self.PAGE_SIZE < len(report)
            choice = self.view.prompt_list_navigation()
            if choice in ("n", "N") and has_next_page:
                page += 1
                continue
            break
