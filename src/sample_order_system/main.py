"""Composition root: wires Model (repositories) / View / Controller objects
together and starts the main menu loop. All persistence goes to JSON files
under ./data.
"""

from pathlib import Path

from sample_order_system.controllers.approval_controller import ApprovalController
from sample_order_system.controllers.main_controller import MainController
from sample_order_system.controllers.monitoring_controller import MonitoringController
from sample_order_system.controllers.order_controller import OrderController
from sample_order_system.controllers.production_controller import ProductionController
from sample_order_system.controllers.release_controller import ReleaseController
from sample_order_system.controllers.sample_controller import SampleController
from sample_order_system.models.order import OrderRepository
from sample_order_system.models.production_line_service import ProductionLineService
from sample_order_system.models.production_queue import ProductionQueueRepository
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore
from sample_order_system.views.approval_view import ApprovalView
from sample_order_system.views.main_view import MainView
from sample_order_system.views.monitoring_view import MonitoringView
from sample_order_system.views.order_view import OrderView
from sample_order_system.views.production_view import ProductionView
from sample_order_system.views.release_view import ReleaseView
from sample_order_system.views.sample_view import SampleView

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


def build_main_controller() -> MainController:
    sample_repo = SampleRepository(JsonFileStore(DATA_DIR / "samples.json"))
    order_repo = OrderRepository(JsonFileStore(DATA_DIR / "orders.json"))
    production_queue_repo = ProductionQueueRepository(JsonFileStore(DATA_DIR / "production_queue.json"))

    sample_controller = SampleController(sample_repo, SampleView())
    order_controller = OrderController(order_repo, sample_repo, OrderView())
    approval_controller = ApprovalController(order_repo, sample_repo, production_queue_repo, ApprovalView())
    monitoring_controller = MonitoringController(sample_repo, order_repo, MonitoringView())
    production_line_service = ProductionLineService(production_queue_repo, order_repo, sample_repo)
    production_controller = ProductionController(production_line_service, ProductionView())
    release_controller = ReleaseController(order_repo, sample_repo, ReleaseView())

    return MainController(
        sample_controller=sample_controller,
        order_controller=order_controller,
        approval_controller=approval_controller,
        monitoring_controller=monitoring_controller,
        production_controller=production_controller,
        release_controller=release_controller,
        production_line_service=production_line_service,
        view=MainView(sample_repo=sample_repo, order_repo=order_repo),
    )


def main() -> None:
    build_main_controller().run()
