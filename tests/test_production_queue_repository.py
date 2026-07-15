"""Tests for ProductionQueueEntry model + ProductionQueueRepository (SPEC.md §4.3)."""

import pytest

from sample_order_system.models.production_queue import ProductionQueueRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def repo(tmp_path):
    store = JsonFileStore(tmp_path / "production_queue.json")
    return ProductionQueueRepository(store)


def test_create_persists_entry_and_appears_in_list_all(repo):
    entry = repo.create(
        order_id="ORD-20260415-0001",
        sample_id="S-001",
        shortage_qty=10,
        actual_production_qty=11,
    )

    assert entry.order_id == "ORD-20260415-0001"
    all_entries = repo.list_all()
    assert len(all_entries) == 1
    assert all_entries[0].order_id == "ORD-20260415-0001"
    assert all_entries[0].sample_id == "S-001"
    assert all_entries[0].shortage_qty == 10
    assert all_entries[0].actual_production_qty == 11
    assert all_entries[0].enqueued_at


def test_list_all_preserves_append_order_as_fifo_order(repo):
    repo.create(order_id="ORD-1", sample_id="S-002", shortage_qty=5, actual_production_qty=5)
    repo.create(order_id="ORD-2", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    repo.create(order_id="ORD-3", sample_id="S-002", shortage_qty=1, actual_production_qty=1)

    entries = repo.list_all()

    assert [e.order_id for e in entries] == ["ORD-1", "ORD-2", "ORD-3"]


def test_list_by_sample_filters_correctly(repo):
    repo.create(order_id="ORD-1", sample_id="S-002", shortage_qty=5, actual_production_qty=5)
    repo.create(order_id="ORD-2", sample_id="S-001", shortage_qty=3, actual_production_qty=3)
    repo.create(order_id="ORD-3", sample_id="S-002", shortage_qty=1, actual_production_qty=1)

    entries = repo.list_by_sample("S-002")

    assert [e.order_id for e in entries] == ["ORD-1", "ORD-3"]


def test_get_by_order_id_returns_entry_or_none(repo):
    repo.create(order_id="ORD-1", sample_id="S-002", shortage_qty=5, actual_production_qty=5)

    found = repo.get_by_order_id("ORD-1")
    missing = repo.get_by_order_id("ORD-999")

    assert found is not None
    assert found.sample_id == "S-002"
    assert missing is None


def test_create_defaults_to_waiting_status_zero_units_produced_and_none_timing_fields(repo):
    entry = repo.create(
        order_id="ORD-1", sample_id="S-001", shortage_qty=8, actual_production_qty=8
    )

    assert entry.status == "WAITING"
    assert entry.units_produced == 0
    assert entry.started_at is None
    assert entry.total_production_minutes is None
    assert entry.estimated_completion_at is None


def test_mark_in_progress_sets_status_and_timing_fields_without_touching_units_produced(repo):
    repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=8, actual_production_qty=8)

    updated = repo.mark_in_progress(
        "ORD-1",
        started_at="2026-07-15T00:00:00+00:00",
        total_production_minutes=49.0,
        estimated_completion_at="2026-07-15T00:49:00+00:00",
    )

    assert updated.status == "IN_PROGRESS"
    assert updated.started_at == "2026-07-15T00:00:00+00:00"
    assert updated.total_production_minutes == 49.0
    assert updated.estimated_completion_at == "2026-07-15T00:49:00+00:00"
    assert updated.units_produced == 0


def test_increment_units_produced_updates_counter_only(repo):
    repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=8, actual_production_qty=8)
    repo.mark_in_progress(
        "ORD-1",
        started_at="2026-07-15T00:00:00+00:00",
        total_production_minutes=49.0,
        estimated_completion_at="2026-07-15T00:49:00+00:00",
    )

    updated = repo.increment_units_produced("ORD-1", 1)

    assert updated.units_produced == 1
    assert updated.status == "IN_PROGRESS"
    assert updated.actual_production_qty == 8


def test_delete_by_order_id_removes_entry_and_list_all_no_longer_returns_it(repo):
    repo.create(order_id="ORD-1", sample_id="S-001", shortage_qty=8, actual_production_qty=8)

    result = repo.delete_by_order_id("ORD-1")

    assert result is True
    assert repo.list_all() == []


def test_delete_by_order_id_returns_false_when_order_not_found(repo):
    result = repo.delete_by_order_id("ORD-999")

    assert result is False


def test_repository_reads_previously_saved_records_after_restart(tmp_path):
    store_path = tmp_path / "production_queue.json"
    first_repo = ProductionQueueRepository(JsonFileStore(store_path))
    first_repo.create(order_id="ORD-1", sample_id="S-002", shortage_qty=5, actual_production_qty=5)

    second_repo = ProductionQueueRepository(JsonFileStore(store_path))
    reloaded = second_repo.get_by_order_id("ORD-1")

    assert reloaded is not None
    assert reloaded.sample_id == "S-002"
