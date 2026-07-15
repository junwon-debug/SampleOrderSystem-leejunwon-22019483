"""Tests for pure dummy-data generator functions (Phase8-PLAN §6,
`.claude/skills/dummy-data-generator/SKILL.md`)."""

import random
import re
from datetime import date

import pytest

from sample_order_system.dummydata.generator import (
    generate_orders,
    generate_production_queue_entries,
    generate_samples,
    next_sample_id,
)
from sample_order_system.models.order import Order

TODAY = date(2026, 7, 15)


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


class TestGenerateOrders:
    def test_generates_requested_count(self):
        rng = random.Random(1)
        samples_pool = [{"id": "S-001"}]

        orders = generate_orders(4, samples_pool, [], rng, TODAY)

        assert len(orders) == 4

    def test_quantity_in_range_and_status_is_one_of_five_values(self):
        rng = random.Random(1)
        samples_pool = [{"id": "S-001"}]

        orders = generate_orders(30, samples_pool, [], rng, TODAY)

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
        samples_pool = [{"id": "S-001"}, {"id": "S-002"}]

        orders = generate_orders(20, samples_pool, [], rng, TODAY)

        assert all(o["sample_id"] in {"S-001", "S-002"} for o in orders)

    def test_order_id_format_and_continuation(self):
        rng = random.Random(1)
        samples_pool = [{"id": "S-001"}]
        existing_orders = [{"order_id": "ORD-20260715-0003"}]

        orders = generate_orders(3, samples_pool, existing_orders, rng, TODAY)

        for o in orders:
            assert re.fullmatch(r"ORD-\d{8}-\d{4}", o["order_id"])
        seqs = [int(o["order_id"].split("-")[-1]) for o in orders]
        assert seqs == [4, 5, 6]

    def test_empty_samples_pool_returns_empty_list(self):
        rng = random.Random(1)

        orders = generate_orders(5, [], [], rng, TODAY)

        assert orders == []

    def test_generated_order_dict_deserializes_via_order_from_dict(self):
        """Regression test: every dict produced by ``generate_orders`` must be
        loadable by the real ``Order`` dataclass, since ``OrderRepository``
        deserializes every record via ``Order.from_dict`` on every read
        (list_all/list_by_status), and those are called from the approval,
        monitoring, order and release controllers alike."""
        rng = random.Random(1)
        samples_pool = [{"id": "S-001"}]

        orders = generate_orders(30, samples_pool, [], rng, TODAY)

        for o in orders:
            order = Order.from_dict(o)
            assert order.created_at is not None

    def test_confirmed_order_has_approved_at_set(self):
        rng = random.Random(1)
        samples_pool = [{"id": "S-001"}]

        orders = generate_orders(50, samples_pool, [], rng, TODAY)

        confirmed = [o for o in orders if o["status"] == "CONFIRMED"]
        assert confirmed  # sanity: weighted distribution should yield at least one
        assert all(o["approved_at"] is not None for o in confirmed)

    def test_release_order_has_approved_at_and_released_at_set(self):
        rng = random.Random(1)
        samples_pool = [{"id": "S-001"}]

        orders = generate_orders(50, samples_pool, [], rng, TODAY)

        released = [o for o in orders if o["status"] == "RELEASE"]
        assert released  # sanity
        assert all(o["approved_at"] is not None for o in released)
        assert all(o["released_at"] is not None for o in released)


class TestGenerateProductionQueueEntries:
    def _samples_by_id(self):
        return {
            "S-001": {"id": "S-001", "yield": 0.9},
        }

    def test_creates_one_waiting_entry_per_producing_order(self):
        rng = random.Random(1)
        orders = [
            {"order_id": "ORD-1", "sample_id": "S-001", "quantity": 10, "status": "PRODUCING"},
            {"order_id": "ORD-2", "sample_id": "S-001", "quantity": 20, "status": "PRODUCING"},
        ]

        entries = generate_production_queue_entries(orders, self._samples_by_id(), rng)

        assert len(entries) == 2
        assert all(e["status"] == "WAITING" for e in entries)

    def test_non_producing_orders_do_not_get_queue_entries(self):
        rng = random.Random(1)
        orders = [
            {"order_id": "ORD-1", "sample_id": "S-001", "quantity": 10, "status": "RESERVED"},
            {"order_id": "ORD-2", "sample_id": "S-001", "quantity": 10, "status": "REJECTED"},
            {"order_id": "ORD-3", "sample_id": "S-001", "quantity": 10, "status": "CONFIRMED"},
            {"order_id": "ORD-4", "sample_id": "S-001", "quantity": 10, "status": "RELEASE"},
        ]

        entries = generate_production_queue_entries(orders, self._samples_by_id(), rng)

        assert entries == []

    def test_entry_order_id_and_sample_id_match_source_order(self):
        rng = random.Random(1)
        orders = [
            {"order_id": "ORD-1", "sample_id": "S-001", "quantity": 10, "status": "PRODUCING"},
        ]

        entries = generate_production_queue_entries(orders, self._samples_by_id(), rng)

        assert entries[0]["order_id"] == "ORD-1"
        assert entries[0]["sample_id"] == "S-001"


class TestSeedReproducibility:
    def test_same_seed_produces_identical_samples_and_orders(self):
        rng1 = random.Random(42)
        rng2 = random.Random(42)

        samples1 = generate_samples(10, [], rng1)
        samples2 = generate_samples(10, [], rng2)

        assert samples1 == samples2

        orders1 = generate_orders(10, samples1, [], rng1, TODAY)
        orders2 = generate_orders(10, samples2, [], rng2, TODAY)

        assert orders1 == orders2

    def test_different_seeds_can_produce_different_results(self):
        rng1 = random.Random(1)
        rng2 = random.Random(2)

        samples1 = generate_samples(10, [], rng1)
        samples2 = generate_samples(10, [], rng2)

        assert samples1 != samples2
