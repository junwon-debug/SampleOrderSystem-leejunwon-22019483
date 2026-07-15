"""Tests for the Order model + OrderStatus + OrderRepository."""

import pytest

from sample_order_system.models.order import OrderRepository, OrderStatus
from sample_order_system.storage.json_store import JsonFileStore


@pytest.fixture
def repo(tmp_path):
    store = JsonFileStore(tmp_path / "orders.json")
    return OrderRepository(store)


def test_create_order_defaults_to_reserved_status(repo):
    order = repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    assert order.status == OrderStatus.RESERVED.value


def test_create_rejects_duplicate_order_id(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    with pytest.raises(ValueError):
        repo.create(sample_id="S-002", customer_name="Beta", quantity=1, order_id="ORD-001")


def test_list_by_status_filters_correctly(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.create(sample_id="S-002", customer_name="Beta", quantity=1, order_id="ORD-002")
    repo.transition_status("ORD-002", OrderStatus.REJECTED)

    reserved = repo.list_by_status(OrderStatus.RESERVED)
    rejected = repo.list_by_status(OrderStatus.REJECTED)

    assert [o.order_id for o in reserved] == ["ORD-001"]
    assert [o.order_id for o in rejected] == ["ORD-002"]


def test_transition_reserved_to_confirmed_succeeds(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    updated = repo.transition_status("ORD-001", OrderStatus.CONFIRMED)

    assert updated.status == OrderStatus.CONFIRMED.value


def test_transition_reserved_to_producing_succeeds(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    updated = repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    assert updated.status == OrderStatus.PRODUCING.value


def test_transition_reserved_to_rejected_succeeds(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    updated = repo.transition_status("ORD-001", OrderStatus.REJECTED)

    assert updated.status == OrderStatus.REJECTED.value


def test_transition_producing_to_confirmed_succeeds(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    updated = repo.transition_status("ORD-001", OrderStatus.CONFIRMED)

    assert updated.status == OrderStatus.CONFIRMED.value


def test_transition_confirmed_to_release_succeeds(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.CONFIRMED)

    updated = repo.transition_status("ORD-001", OrderStatus.RELEASE)

    assert updated.status == OrderStatus.RELEASE.value


def test_transition_producing_to_rejected_raises(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    with pytest.raises(ValueError):
        repo.transition_status("ORD-001", OrderStatus.REJECTED)


def test_transition_release_to_anything_raises(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.CONFIRMED)
    repo.transition_status("ORD-001", OrderStatus.RELEASE)

    with pytest.raises(ValueError):
        repo.transition_status("ORD-001", OrderStatus.CONFIRMED)


def test_transition_rejected_to_anything_raises(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.REJECTED)

    with pytest.raises(ValueError):
        repo.transition_status("ORD-001", OrderStatus.PRODUCING)


def test_transition_unknown_order_id_raises(repo):
    with pytest.raises(KeyError):
        repo.transition_status("ORD-999", OrderStatus.CONFIRMED)


def test_create_defaults_approved_at_to_none(repo):
    order = repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    assert order.approved_at is None


def test_transition_status_stamps_approved_at_on_reserved_to_confirmed(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    updated = repo.transition_status("ORD-001", OrderStatus.CONFIRMED)

    assert updated.approved_at is not None


def test_transition_status_stamps_approved_at_on_reserved_to_producing(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    updated = repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    assert updated.approved_at is not None


def test_transition_status_does_not_stamp_approved_at_on_reserved_to_rejected(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    updated = repo.transition_status("ORD-001", OrderStatus.REJECTED)

    assert updated.approved_at is None


def test_transition_status_does_not_overwrite_approved_at_on_producing_to_confirmed(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    first = repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    second = repo.transition_status("ORD-001", OrderStatus.CONFIRMED)

    assert second.approved_at == first.approved_at


def test_create_defaults_released_at_to_none(repo):
    order = repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    assert order.released_at is None


def test_transition_status_stamps_released_at_on_confirmed_to_release(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.CONFIRMED)

    updated = repo.transition_status("ORD-001", OrderStatus.RELEASE)

    assert updated.released_at is not None


def test_transition_release_to_any_other_status_raises(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.CONFIRMED)
    repo.transition_status("ORD-001", OrderStatus.RELEASE)

    with pytest.raises(ValueError):
        repo.transition_status("ORD-001", OrderStatus.RELEASE)


def test_transition_reserved_to_release_directly_raises(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")

    with pytest.raises(ValueError):
        repo.transition_status("ORD-001", OrderStatus.RELEASE)


def test_transition_producing_to_release_directly_raises(repo):
    repo.create(sample_id="S-001", customer_name="ACME", quantity=5, order_id="ORD-001")
    repo.transition_status("ORD-001", OrderStatus.PRODUCING)

    with pytest.raises(ValueError):
        repo.transition_status("ORD-001", OrderStatus.RELEASE)


def test_from_dict_loads_legacy_record_without_released_at_key():
    legacy_record = {
        "order_id": "ORD-001",
        "sample_id": "S-001",
        "customer_name": "ACME",
        "quantity": 5,
        "status": OrderStatus.CONFIRMED.value,
        "created_at": "2026-01-01T00:00:00+00:00",
        "approved_at": "2026-01-01T00:00:01+00:00",
    }

    from sample_order_system.models.order import Order

    order = Order.from_dict(legacy_record)

    assert order.released_at is None
