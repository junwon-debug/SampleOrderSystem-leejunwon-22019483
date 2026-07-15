"""Console UI for [1] 시료 관리 (SCREEN_SPEC.md §2)."""


class SampleView:
    def show_message(self, msg: str) -> None:
        print(msg)

    def show_submenu(self) -> str:
        print("=" * 69)
        print(" [1] 시료 관리")
        print("-" * 69)
        print(" [1] 시료 등록   [2] 시료 목록   [3] 시료 검색   [0] 뒤로")
        return input(" 선택 > ")

    def _print_sample_table(self, samples: list, page: int, page_size: int) -> None:
        start = page * page_size
        end = start + page_size
        page_samples = samples[start:end]

        print(" ID      시료명                평균 생산시간   수율    현재 재고")
        for s in page_samples:
            print(
                f" {s.id:<7} {s.name:<20}  {s.avg_production_time_min} min/ea    "
                f"{s.yield_}    {s.stock} ea"
            )

        remaining = len(samples) - end
        if remaining > 0:
            print()
            print(f" ...외 {remaining}종   [N] 다음페이지")

    def show_sample_list(self, samples: list, page: int, page_size: int) -> None:
        if not samples:
            print(" 등록된 시료가 없습니다.")
            return

        print(f" 등록 시료 목록  (총 {len(samples)}종)")
        print()
        self._print_sample_table(samples, page, page_size)

    def show_search_results(self, samples: list, page: int, page_size: int) -> None:
        if not samples:
            print(" 검색 결과가 없습니다.")
            return

        print(f" 검색 결과  (총 {len(samples)}종)")
        print()
        self._print_sample_table(samples, page, page_size)

    def prompt_list_navigation(self) -> str:
        return input(" 선택 > ")

    def show_registration_result(self, sample) -> None:
        print(" 등록 완료.")
        print(f" 시료 ID   {sample.id}")
        print(f" 시료명    {sample.name}")

    def show_registration_error(self, message: str) -> None:
        print(f" {message}")

    def prompt_registration_input(self) -> dict:
        sample_id = input(" 시료 ID   > ")
        name = input(" 시료명    > ")
        avg_production_time_min = input(" 평균 생산시간(min/ea) > ")
        yield_ = input(" 수율(0~1) > ")
        return {
            "id": sample_id,
            "name": name,
            "avg_production_time_min": avg_production_time_min,
            "yield_": yield_,
        }

    def prompt_search_keyword(self) -> str:
        return input(" 검색 키워드 > ")
