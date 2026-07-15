"""Tests for the atomic JSON file store (storage layer)."""

import json

import pytest

from sample_order_system.storage.json_store import JsonFileStore


def test_missing_file_bootstraps_empty_list(tmp_path):
    path = tmp_path / "data" / "records.json"
    store = JsonFileStore(path)

    assert store.load() == []
    assert path.exists()


def test_save_then_load_round_trip(tmp_path):
    path = tmp_path / "records.json"
    store = JsonFileStore(path)

    records = [{"id": "S-001", "name": "Sample A"}]
    store.save(records)

    assert store.load() == records


def test_no_leftover_tmp_file_after_save(tmp_path):
    path = tmp_path / "records.json"
    store = JsonFileStore(path)

    store.save([{"id": "S-001"}])

    tmp_path_candidate = path.with_suffix(path.suffix + ".tmp")
    assert not tmp_path_candidate.exists()


def test_load_raises_on_corrupted_json(tmp_path):
    path = tmp_path / "records.json"
    path.write_text("{not valid json", encoding="utf-8")
    store = JsonFileStore(path)

    with pytest.raises(ValueError):
        store.load()


def test_empty_file_loads_as_empty_list(tmp_path):
    path = tmp_path / "records.json"
    path.write_text("", encoding="utf-8")
    store = JsonFileStore(path)

    assert store.load() == []
