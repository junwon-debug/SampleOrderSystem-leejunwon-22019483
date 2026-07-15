"""Tests for pure dummy-data generator functions (Phase8-PLAN §6,
`.claude/skills/dummy-data-generator/SKILL.md`;
docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md §4.1)."""

import math
import random
import re
from datetime import date

import pytest

from sample_order_system.dummydata.generator import (
    generate_orders,
    generate_samples,
    next_sample_id,
)
from sample_order_system.models.order import Order

TODAY = date(2026, 7, 15)


class ScriptedRng:
    """Deterministic stand-in for ``random.Random`` used to fully control
    which branch of ``generate_orders``'s 3-stage simulation is exercised,
    without depending on real distribution odds."""

    def __init__(self, choice_values=None, randint_values=None, choices_values=None):
        self._choice = list(choice_values or [])
        self._randint = list(randint_values or [])
        self._choices = list(choices_values or [])

    def choice(self, seq):
        return self._choice.pop(0)

    def randint(self, a, b):
        return self._randint.pop(0)

    def choices(self, population, weights=None, k=1):
        return [self._choices.pop(0)]


class TestNextSampleId:
    def test_no_existing_samples_gives_s_001(self):
        assert next_sample_id([]) == "S-001"

    def test_continues_from_max_existing_numeric_suffix(self):
        existing = [{"id": "S-001"}, {"id": "S-007"}, {"id": "S-003"}]

        assert next_sample_id(existing) == "S-008"

    def test_ignores_ids_not_matching_expected_format(self):
        existing = [{"id": "S-001"}, {"id": "weird-id"}, {"id": "S-002"}]

        assert next_sample_id(existing) == "S-003"


class TestGenerateSamples:
    def test_generates_requested_count(self):
        rng = random.Random(1)

        samples = generate_samples(5, [], rng)

        assert len(samples) == 5

    def test_field_types_and_ranges(self):
        rng = random.Random(1)

        samples = generate_samples(20, [], rng)

        for s in samples:
            assert 0.1 <= s["avg_production_time_min"] <= 1.0
            assert round(s["avg_production_time_min"], 2) == s["avg_production_time_min"]
            assert 0.7 <= s["yield"] <= 0.99
            assert round(s["yield"], 3) == s["yield"]
            assert isinstance(s["stock"], int)
            assert 0 <= s["stock"] <= 1000

    def test_ids_do_not_collide_with_existing_and_are_continuous(self):
        rng = random.Random(1)
        existing = [{"id": "S-001"}, {"id": "S-002"}]

        samples = generate_samples(3, existing, rng)

        assert [s["id"] for s in samples] == ["S-003", "S-004", "S-005"]


def _sample(sample_id="S-001", stock=1000, yield_=0.9, avg_time=0.5):
    return {
        "id": sample_id,
        "name": "SiC 파워기판-6인치",
        "avg_production_time_min": avg_time,
        "yield": yield_,
        "stock": stock,
    }


class TestGenerateOrders:
    def test_generate_orders_returns_tuple_of_orders_and_queue_entries(self):
        rng = random.Random(1)
        samples_pool = [_sample()]

        result = generate_orders(4, samples_pool, [], [], rng, TODAY)

        assert isinstance(result, tuple)
        orders, queue_entries = result
        assert isinstance(orders, list)
        assert isinstance(queue_entries, list)

    def test_generates_requested_count(self):
        rng = random.Random(1)
        samples_pool = [_sample()]

        orders, _queue_entries = generate_orders(4, samples_pool, [], [], rng, TODAY)

        assert len(orders) == 4

    def test_quantity_in_range_and_status_is_one_of_five_values(self):
        rng = random.Random(1)
        samples_pool = [_sample()]

        orders, _queue_entries = generate_orders(30, samples_pool, [], [], rng, TODAY)

        for o in orders:
            assert 1 <= o["quantity"] <= 500
            assert o["status"] in {
                "RESERVED",
                "REJECTED",
                "PRODUCING",
                "CONFIRMED",
                "RELEASE",
            }

    def test_sample_id_chosen_only_from_samples_pool(self):
        rng = random.Random(1)
        samples_pool = [_sample("S-001"), _sample("S-002")]

        orders, _queue_entries = generate_orders(20, samples_pool, [], [], rng, TODAY)

        assert all(o["sample_id"] in {"S-001", "S-002"} for o in orders)

    def test_order_id_format_and_continuation(self):
        rng = random.Random(1)
        samples_pool = [_sample()]
        existing_orders = [{"order_id": "ORD-20260715-0003"}]

        orders, _queue_entries = generate_orders(
            3, samples_pool, existing_orders, [], rng, TODAY
        )

        for o in orders:
            assert re.fullmatch(r"ORD-\d{8}-\d{4}", o["order_id"])
        seqs = [int(o["order_id"].split("-")[-1]) for o in orders]
        assert seqs == [4, 5, 6]

    def test_empty_samples_pool_returns_empty_list(self):
        rng = random.Random(1)

        orders, queue_entries = generate_orders(5, [], [], [], rng, TODAY)

        assert orders == []
        assert queue_entries == []

    def test_generated_order_dict_deserializes_via_order_from_dict(self):
        """Regression test: every dict produced by ``generate_orders`` must be
        loadable by the real ``Order`` dataclass, since ``OrderRepository``
        deserializes every record via ``Order.from_dict`` on every read
        (list_all/list_by_status), and those are called from the approval,
        monitoring, order and release controllers alike."""
        rng = random.Random(1)
        samples_pool = [_sample()]

        orders, _queue_entries = generate_orders(30, samples_pool, [], [], rng, TODAY)

        for o in orders:
            order = Order.from_dict(o)
            assert order.created_at is not None

    def test_confirmed_order_has_approved_at_set(self):
        rng = random.Random(1)
        samples_pool = [_sample(stock=100000)]

        orders, _queue_entries = generate_orders(50, samples_pool, [], [], rng, TODAY)

        confirmed = [o for o in orders if o["status"] == "CONFIRMED"]
        assert confirmed  # sanity: weighted distribution should yield at least one
        assert all(o["approved_at"] is not None for o in confirmed)

    def test_release_order_has_approved_at_and_released_at_set(self):
        rng = random.Random(1)
        samples_pool = [_sample(stock=100000)]

        orders, _queue_entries = generate_orders(50, samples_pool, [], [], rng, TODAY)

        released = [o for o in orders if o["status"] == "RELEASE"]
        assert released  # sanity
        assert all(o["approved_at"] is not None for o in released)
        assert all(o["released_at"] is not None for o in released)

    def test_confirmed_orders_quantity_sum_never_exceeds_sample_physical_stock(self):
        rng = random.Random(3)
        samples_pool = [_sample("S-001", stock=500), _sample("S-002", stock=50)]

        orders, _queue_entries = generate_orders(50, samples_pool, [], [], rng, TODAY)

        by_sample: dict[str, dict] = {s["id"]: s for s in samples_pool}
        for sample_id, sample in by_sample.items():
            unreleased_confirmed_sum = sum(
                o["quantity"]
                for o in orders
                if o["sample_id"] == sample_id and o["status"] == "CONFIRMED"
            )
            assert unreleased_confirmed_sum <= sample["stock"]

    def test_producing_order_shortage_reflects_actual_shortfall_not_raw_quantity(self):
        rng = random.Random(5)
        samples_pool = [_sample("S-001", stock=20, yield_=0.8, avg_time=0.3)]

        orders, queue_entries = generate_orders(60, samples_pool, [], [], rng, TODAY)

        assert queue_entries  # sanity: low stock should force some PRODUCING w/ shortage
        orders_by_id = {o["order_id"]: o for o in orders}
        for entry in queue_entries:
            order = orders_by_id[entry["order_id"]]
            assert entry["shortage_qty"] < order["quantity"]
            assert entry["actual_production_qty"] == math.ceil(
                entry["shortage_qty"] / samples_pool[0]["yield"]
            )

    def test_zero_stock_new_sample_never_produces_immediately_confirmed_order(self):
        rng = random.Random(7)
        samples_pool = [_sample("S-001", stock=0)]

        orders, _queue_entries = generate_orders(50, samples_pool, [], [], rng, TODAY)

        assert not any(
            o["sample_id"] == "S-001" and o["status"] == "CONFIRMED" for o in orders
        )

    def test_release_order_quantity_is_deducted_from_final_sample_stock(self):
        sample = _sample("S-001", stock=1000)
        samples_pool = [sample]
        initial_stock = sample["stock"]

        # Scripted so every APPROVE-intent order resolves CONFIRMED (ample
        # stock, no PRODUCING branch reached) and every CONFIRMED order is
        # promoted to RELEASE deterministically.
        choice_values = []
        randint_values = []
        choices_values = []
        quantities = [10, 20, 30]
        for qty in quantities:
            choice_values.extend([sample, "테스트 고객사"])
            randint_values.append(qty)
            choices_values.extend(["APPROVE", True])

        rng = ScriptedRng(
            choice_values=choice_values,
            randint_values=randint_values,
            choices_values=choices_values,
        )

        orders, _queue_entries = generate_orders(
            len(quantities), samples_pool, [], [], rng, TODAY
        )

        released = [o for o in orders if o["status"] == "RELEASE"]
        assert len(released) == len(quantities)
        released_sum = sum(o["quantity"] for o in released)
        assert sample["stock"] == initial_stock - released_sum

    def test_queue_entry_not_created_when_actual_production_qty_is_zero(self):
        sample = _sample("S-001", stock=0, yield_=0.9, avg_time=0.5)
        samples_pool = [sample]

        # Existing queue entries already cover far more than this single new
        # order needs, so evaluate_allocation should resolve PRODUCING with
        # actual_production_qty == 0 (already-queued production suffices).
        existing_queue_entries = [
            {"order_id": "ORD-EXISTING", "sample_id": "S-001", "actual_production_qty": 10000}
        ]

        rng = ScriptedRng(
            choice_values=[sample, "테스트 고객사"],
            randint_values=[50],
            choices_values=["APPROVE"],
        )

        orders, queue_entries = generate_orders(
            1, samples_pool, [], existing_queue_entries, rng, TODAY
        )

        assert orders[0]["status"] == "PRODUCING"
        assert queue_entries == []

    def test_generate_orders_folds_in_existing_confirmed_and_producing_orders_of_same_sample(
        self,
    ):
        sample_a = _sample("S-001", stock=100)
        sample_b = _sample("S-002", stock=100)

        existing_orders = [
            {
                "order_id": "ORD-EXISTING",
                "sample_id": "S-001",
                "quantity": 100,
                "status": "CONFIRMED",
            }
        ]

        rng_a = ScriptedRng(
            choice_values=[sample_a, "테스트 고객사"],
            randint_values=[10],
            choices_values=["APPROVE"],
        )
        orders_a, _ = generate_orders(1, [sample_a], existing_orders, [], rng_a, TODAY)

        rng_b = ScriptedRng(
            choice_values=[sample_b, "테스트 고객사"],
            randint_values=[10],
            choices_values=["APPROVE", False],
        )
        orders_b, _ = generate_orders(1, [sample_b], [], [], rng_b, TODAY)

        # Same stock/quantity, but S-001 already has 100 units of preceding
        # unfulfilled demand (fully consuming its stock) => new order cannot
        # be immediately confirmed, unlike S-002 which has no such history.
        assert orders_a[0]["status"] == "PRODUCING"
        assert orders_b[0]["status"] == "CONFIRMED"

    def test_generate_orders_folds_in_existing_queue_entries_available_stock_of_same_sample(
        self,
    ):
        sample_with_queue = _sample("S-001", stock=0, yield_=0.9, avg_time=0.5)
        sample_without_queue = _sample("S-002", stock=0, yield_=0.9, avg_time=0.5)

        existing_queue_entries = [
            {"order_id": "ORD-EXISTING", "sample_id": "S-001", "actual_production_qty": 10000}
        ]

        rng_with = ScriptedRng(
            choice_values=[sample_with_queue, "테스트 고객사"],
            randint_values=[50],
            choices_values=["APPROVE"],
        )
        orders_with, queue_entries_with = generate_orders(
            1, [sample_with_queue], [], existing_queue_entries, rng_with, TODAY
        )

        rng_without = ScriptedRng(
            choice_values=[sample_without_queue, "테스트 고객사"],
            randint_values=[50],
            choices_values=["APPROVE"],
        )
        orders_without, queue_entries_without = generate_orders(
            1, [sample_without_queue], [], [], rng_without, TODAY
        )

        assert orders_with[0]["status"] == "PRODUCING"
        assert queue_entries_with == []  # already-queued production covers it

        assert orders_without[0]["status"] == "PRODUCING"
        assert len(queue_entries_without) == 1
        assert queue_entries_without[0]["actual_production_qty"] > 0

    def test_generate_orders_does_not_mutate_stock_of_unrelated_samples(self):
        rng = random.Random(9)
        untouched = _sample("S-999", stock=777)
        referenced = _sample("S-001", stock=500)
        samples_pool = [referenced]

        orders, _queue_entries = generate_orders(10, samples_pool, [], [], rng, TODAY)

        assert any(o["sample_id"] == "S-001" for o in orders)
        assert untouched["stock"] == 777

    def test_same_seed_produces_identical_orders_and_queue_entries(self):
        rng1 = random.Random(42)
        rng2 = random.Random(42)
        samples1 = [_sample("S-001", stock=200)]
        samples2 = [_sample("S-001", stock=200)]

        orders1, queue_entries1 = generate_orders(30, samples1, [], [], rng1, TODAY)
        orders2, queue_entries2 = generate_orders(30, samples2, [], [], rng2, TODAY)

        assert orders1 == orders2
        assert queue_entries1 == queue_entries2

    def test_different_seeds_can_produce_different_results(self):
        rng1 = random.Random(1)
        rng2 = random.Random(2)

        samples1 = generate_samples(10, [], rng1)
        samples2 = generate_samples(10, [], rng2)

        assert samples1 != samples2


class TestQueueEntriesFromGenerateOrders:
    """Migrated from the removed ``TestGenerateProductionQueueEntries`` class
    (docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md §4.1-11):
    the queue-entry generation logic now lives inside ``generate_orders``."""

    def test_queue_entries_have_waiting_status(self):
        rng = random.Random(11)
        samples_pool = [_sample("S-001", stock=10, yield_=0.8)]

        _orders, queue_entries = generate_orders(60, samples_pool, [], [], rng, TODAY)

        assert queue_entries  # sanity
        assert all(e["status"] == "WAITING" for e in queue_entries)

    def test_non_producing_orders_do_not_get_queue_entries(self):
        rng = random.Random(11)
        samples_pool = [_sample("S-001", stock=10, yield_=0.8)]

        orders, queue_entries = generate_orders(60, samples_pool, [], [], rng, TODAY)

        producing_ids = {o["order_id"] for o in orders if o["status"] == "PRODUCING"}
        queue_ids = {e["order_id"] for e in queue_entries}
        assert queue_ids <= producing_ids
        non_producing_ids = {o["order_id"] for o in orders if o["status"] != "PRODUCING"}
        assert not (queue_ids & non_producing_ids)

    def test_entry_order_id_and_sample_id_match_source_order(self):
        rng = random.Random(11)
        samples_pool = [_sample("S-001", stock=10, yield_=0.8)]

        orders, queue_entries = generate_orders(60, samples_pool, [], [], rng, TODAY)

        orders_by_id = {o["order_id"]: o for o in orders}
        assert queue_entries  # sanity
        for entry in queue_entries:
            assert entry["sample_id"] == orders_by_id[entry["order_id"]]["sample_id"]
