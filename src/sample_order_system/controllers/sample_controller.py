"""Controller stub for [1] 시료 관리. Real flow implemented in Phase 2."""


class SampleController:
    def __init__(self, sample_repo, view):
        self.sample_repo = sample_repo
        self.view = view

    def run(self) -> None:
        self.view.show_message(">> 시료 관리 기능은 아직 구현되지 않았습니다.")
