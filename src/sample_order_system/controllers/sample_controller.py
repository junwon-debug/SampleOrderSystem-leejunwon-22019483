"""Controller for [1] 시료 관리 (SPEC.md §3.2, SCREEN_SPEC.md §2)."""


class SampleController:
    PAGE_SIZE = 5

    def __init__(self, sample_repo, view):
        self.sample_repo = sample_repo
        self.view = view

    def run(self) -> None:
        while True:
            choice = self.view.show_submenu()
            if choice == "1":
                self._register_flow()
            elif choice == "2":
                self._list_flow()
            elif choice == "3":
                self._search_flow()
            elif choice == "0":
                break

    def _register_flow(self) -> None:
        data = self.view.prompt_registration_input()
        try:
            sample = self.sample_repo.create(
                name=data["name"],
                avg_production_time_min=float(data["avg_production_time_min"]),
                yield_=float(data["yield_"]),
                id=data["id"],
            )
        except (ValueError, KeyError) as exc:
            self.view.show_registration_error(str(exc))
            return
        self.view.show_registration_result(sample)

    def _paginate(self, samples: list, show_page) -> None:
        if not samples:
            show_page(samples, 0, self.PAGE_SIZE)
            return

        page = 0
        while True:
            show_page(samples, page, self.PAGE_SIZE)
            has_next_page = (page + 1) * self.PAGE_SIZE < len(samples)
            choice = self.view.prompt_list_navigation()
            if choice in ("n", "N") and has_next_page:
                page += 1
                continue
            break

    def _list_flow(self) -> None:
        samples = self.sample_repo.list_all()
        self._paginate(samples, self.view.show_sample_list)

    def _search_flow(self) -> None:
        keyword = self.view.prompt_search_keyword()
        samples = self.sample_repo.search_by_name(keyword)
        self._paginate(samples, self.view.show_search_results)
