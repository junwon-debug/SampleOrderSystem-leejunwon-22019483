"""Top-level controller: reads main menu choice and dispatches to the
appropriate sub-controller. This is the single place that wires the
overall application flow together (composition happens in
``sample_order_system.main.build_main_controller``).
"""


class MainController:
    def __init__(
        self,
        sample_controller,
        order_controller,
        approval_controller,
        monitoring_controller,
        production_controller,
        release_controller,
        production_line_service,
        view,
    ):
        self.sample_controller = sample_controller
        self.order_controller = order_controller
        self.approval_controller = approval_controller
        self.monitoring_controller = monitoring_controller
        self.production_controller = production_controller
        self.release_controller = release_controller
        self.production_line_service = production_line_service
        self.view = view

    def run(self) -> None:
        while True:
            self.production_line_service.process()
            choice = self.view.show_main_menu()
            if choice == "1":
                self.sample_controller.run()
            elif choice == "2":
                self.order_controller.run()
            elif choice == "3":
                self.approval_controller.run()
            elif choice == "4":
                self.monitoring_controller.run()
            elif choice == "5":
                self.production_controller.run()
            elif choice == "6":
                self.release_controller.run()
            elif choice == "0":
                self.view.show_message(">> 시스템을 종료합니다.")
                return
            else:
                self.view.show_invalid()
