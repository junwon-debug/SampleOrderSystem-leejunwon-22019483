"""Tests for the Sample model + SampleRepository CRUD."""

import pytest

from sample_order_system.models.sample import SampleRepository
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def repo(tmp_path):
    store = JsonFileStore(tmp_path / "samples.json")
    return SampleRepository(store)


def test_create_assigns_and_persists_sample(repo):
    sample = repo.create(
        name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001"
    )

    assert sample.id == "S-001"
    all_samples = repo.list_all()
    assert any(s.id == "S-001" for s in all_samples)


def test_create_rejects_duplicate_id(repo):
    repo.create(name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001")

    with pytest.raises(ValueError):
        repo.create(name="Wafer B", avg_production_time_min=5, yield_=0.9, stock=1, id="S-001")


def test_get_by_id_returns_none_when_missing(repo):
    assert repo.get_by_id("S-999") is None


def test_search_by_name_returns_partial_matches(repo):
    repo.create(name="Wafer Alpha", avg_production_time_min=1, yield_=0.9, stock=1, id="S-001")
    repo.create(name="Wafer Beta", avg_production_time_min=1, yield_=0.9, stock=1, id="S-002")
    repo.create(name="Die Gamma", avg_production_time_min=1, yield_=0.9, stock=1, id="S-003")

    results = repo.search_by_name("wafer")

    ids = {s.id for s in results}
    assert ids == {"S-001", "S-002"}


def test_update_changes_fields_and_persists(repo):
    repo.create(name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001")

    updated = repo.update("S-001", name="Wafer A2", stock=20)

    assert updated.name == "Wafer A2"
    assert updated.stock == 20
    reloaded = repo.get_by_id("S-001")
    assert reloaded.name == "Wafer A2"
    assert reloaded.stock == 20


def test_adjust_stock_increases_and_decreases(repo):
    repo.create(name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001")

    increased = repo.adjust_stock("S-001", 5)
    assert increased.stock == 15

    decreased = repo.adjust_stock("S-001", -8)
    assert decreased.stock == 7


def test_adjust_stock_raises_when_result_negative(repo):
    repo.create(name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001")

    with pytest.raises(ValueError):
        repo.adjust_stock("S-001", -11)


def test_delete_removes_sample(repo):
    repo.create(name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001")

    result = repo.delete("S-001")

    assert result is True
    assert repo.get_by_id("S-001") is None


def test_repository_reads_previously_saved_records_after_restart(tmp_path):
    store_path = tmp_path / "samples.json"
    first_repo = SampleRepository(JsonFileStore(store_path))
    first_repo.create(name="Wafer A", avg_production_time_min=12.5, yield_=0.95, stock=10, id="S-001")

    second_repo = SampleRepository(JsonFileStore(store_path))
    reloaded = second_repo.get_by_id("S-001")

    assert reloaded is not None
    assert reloaded.name == "Wafer A"
