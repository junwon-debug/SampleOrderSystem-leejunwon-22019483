"""Tests for the dummydatagen CLI (Phase8-PLAN §6,
`.claude/skills/dummy-data-generator/SKILL.md`;
docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md §4.2)."""

import json

from sample_order_system.dummydata import cli as cli_module
from sample_order_system.dummydata.cli import main, parse_args
from sample_order_system.dummydata.generator import generate_orders as real_generate_orders
from sample_order_system.models.order import OrderRepository
from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


class TestParseArgs:
    def test_defaults(self):
        args = parse_args([])

        assert args.samples == 0
        assert args.orders == 0
        assert args.data_dir == "data"
        assert args.seed is None

    def test_custom_values(self):
        args = parse_args(
            ["--samples", "12", "--orders", "36", "--data-dir", "./somewhere", "--seed", "42"]
        )

        assert args.samples == 12
        assert args.orders == 36
        assert args.data_dir == "./somewhere"
        assert args.seed == 42


class TestMain:
    def test_creates_samples_orders_and_production_queue_files(self, tmp_path):
        data_dir = tmp_path / "data"

        main(["--samples", "3", "--orders", "5", "--data-dir", str(data_dir), "--seed", "1"])

        assert (data_dir / "samples.json").exists()
        assert (data_dir / "orders.json").exists()
        assert (data_dir / "production_queue.json").exists()

        samples = json.loads((data_dir / "samples.json").read_text(encoding="utf-8"))
        orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
        assert len(samples) == 3
        assert len(orders) == 5

    def test_running_twice_accumulates_records(self, tmp_path):
        data_dir = tmp_path / "data"

        main(["--samples", "2", "--orders", "2", "--data-dir", str(data_dir), "--seed", "1"])
        main(["--samples", "2", "--orders", "2", "--data-dir", str(data_dir), "--seed", "2"])

        samples = json.loads((data_dir / "samples.json").read_text(encoding="utf-8"))
        orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
        assert len(samples) == 4
        assert len(orders) == 4

    def test_zero_samples_with_orders_requested_produces_no_orders_without_error(self, tmp_path):
        data_dir = tmp_path / "data"

        main(["--samples", "0", "--orders", "5", "--data-dir", str(data_dir), "--seed", "1"])

        orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
        assert orders == []

    def test_producing_orders_get_matching_production_queue_entries(self, tmp_path):
        """Every queue entry must correspond to a PRODUCING order, but not
        every PRODUCING order necessarily gets a queue entry: if already
        queued production is sufficient (actual_production_qty == 0), no
        new entry is created (docs/BUGFIX-dummydata-status-ignores-stock-
        allocation-PLAN.md §3.4)."""
        data_dir = tmp_path / "data"

        main(["--samples", "5", "--orders", "40", "--data-dir", str(data_dir), "--seed", "1"])

        orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
        queue_entries = json.loads(
            (data_dir / "production_queue.json").read_text(encoding="utf-8")
        )
        producing_order_ids = {o["order_id"] for o in orders if o["status"] == "PRODUCING"}
        queue_order_ids = {e["order_id"] for e in queue_entries}
        assert queue_order_ids  # sanity: some PRODUCING orders do need a new entry
        assert queue_order_ids <= producing_order_ids

    def test_generated_orders_json_loads_via_real_order_repository_without_error(self, tmp_path):
        """Regression test: generated orders.json must be loadable by the real
        OrderRepository (used by every menu controller), not just valid JSON."""
        data_dir = tmp_path / "data"

        main(["--samples", "5", "--orders", "40", "--data-dir", str(data_dir), "--seed", "1"])

        order_repo = OrderRepository(JsonFileStore(data_dir / "orders.json"))
        orders = order_repo.list_all()

        assert len(orders) == 40
        assert all(o.created_at is not None for o in orders)

    def test_end_to_end_generated_data_satisfies_confirmed_stock_invariant(self, tmp_path):
        """docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md §4.2:
        loaded (via the real repositories) generated data must never contain
        an unreleased CONFIRMED quantity sum exceeding the sample's physical
        stock."""
        data_dir = tmp_path / "data"

        main(["--samples", "8", "--orders", "80", "--data-dir", str(data_dir), "--seed", "3"])

        sample_repo = SampleRepository(JsonFileStore(data_dir / "samples.json"))
        order_repo = OrderRepository(JsonFileStore(data_dir / "orders.json"))

        samples_by_id = {s.id: s for s in sample_repo.list_all()}
        orders = order_repo.list_all()

        confirmed_sum_by_sample: dict[str, int] = {}
        for order in orders:
            if order.status == "CONFIRMED":
                confirmed_sum_by_sample[order.sample_id] = (
                    confirmed_sum_by_sample.get(order.sample_id, 0) + order.quantity
                )

        for sample_id, confirmed_sum in confirmed_sum_by_sample.items():
            assert confirmed_sum <= samples_by_id[sample_id].stock

    def test_running_twice_reuses_existing_production_queue_entries_for_consistency(
        self, tmp_path, mocker
    ):
        """docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md §4.2:
        the second run's ``existing_queue_entries`` argument to
        ``generate_orders`` must be exactly what ``queue_store.load()``
        produced from the first run's output (cross-run consistency)."""
        data_dir = tmp_path / "data"
        spy = mocker.patch.object(cli_module, "generate_orders", wraps=real_generate_orders)

        main(["--samples", "5", "--orders", "40", "--data-dir", str(data_dir), "--seed", "1"])
        queue_after_first_run = json.loads(
            (data_dir / "production_queue.json").read_text(encoding="utf-8")
        )

        main(["--samples", "5", "--orders", "40", "--data-dir", str(data_dir), "--seed", "2"])

        assert spy.call_count == 2
        second_call = spy.call_args_list[1]
        args, kwargs = second_call
        passed_existing_queue_entries = (
            args[3] if len(args) > 3 else kwargs["existing_queue_entries"]
        )
        assert passed_existing_queue_entries == queue_after_first_run
