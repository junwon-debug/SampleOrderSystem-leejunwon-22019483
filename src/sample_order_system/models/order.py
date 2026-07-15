"""Order dataclass + OrderStatus Enum + OrderRepository."""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum

from sample_order_system.storage.json_store import JsonFileStore


class OrderStatus(str, Enum):
    RESERVED = "RESERVED"
    REJECTED = "REJECTED"
    PRODUCING = "PRODUCING"
    CONFIRMED = "CONFIRMED"
    RELEASE = "RELEASE"


TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.RESERVED: {OrderStatus.CONFIRMED, OrderStatus.PRODUCING, OrderStatus.REJECTED},
    OrderStatus.PRODUCING: {OrderStatus.CONFIRMED},
    OrderStatus.CONFIRMED: {OrderStatus.RELEASE},
    OrderStatus.REJECTED: set(),
    OrderStatus.RELEASE: set(),
}


@dataclass
class Order:
    order_id: str
    sample_id: str
    customer_name: str
    quantity: int
    status: str
    created_at: str
    approved_at: str | None = None
    released_at: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Order":
        return Order(**d)


class OrderRepository:
    def __init__(self, store: JsonFileStore) -> None:
        self._store = store

    # ---- Create ----
    def create(
        self,
        sample_id: str,
        customer_name: str,
        quantity: int,
        order_id: str | None = None,
        status: OrderStatus = OrderStatus.RESERVED,
        created_at: str | None = None,
    ) -> Order:
        records = self._store.load()
        oid = order_id or str(uuid.uuid4())
        if any(r["order_id"] == oid for r in records):
            raise ValueError(f"Order id already exists: {oid}")
        order = Order(
            order_id=oid,
            sample_id=sample_id,
            customer_name=customer_name,
            quantity=quantity,
            status=OrderStatus(status).value,
            created_at=created_at or datetime.now(timezone.utc).isoformat(),
        )
        records.append(order.to_dict())
        self._store.save(records)
        return order

    # ---- Read ----
    def list_all(self) -> list[Order]:
        return [Order.from_dict(r) for r in self._store.load()]

    def get_by_id(self, order_id: str) -> Order | None:
        for r in self._store.load():
            if r["order_id"] == order_id:
                return Order.from_dict(r)
        return None

    def list_by_status(self, status: OrderStatus) -> list[Order]:
        status_value = OrderStatus(status).value
        return [Order.from_dict(r) for r in self._store.load() if r["status"] == status_value]

    # ---- Update ----
    def transition_status(self, order_id: str, new_status: OrderStatus) -> Order:
        new_status = OrderStatus(new_status)
        records = self._store.load()
        for r in records:
            if r["order_id"] == order_id:
                current = OrderStatus(r["status"])
                allowed = TRANSITIONS.get(current, set())
                if new_status not in allowed:
                    raise ValueError(
                        f"Invalid status transition: {current.value} -> {new_status.value}"
                    )
                r["status"] = new_status.value
                if (
                    current == OrderStatus.RESERVED
                    and new_status != OrderStatus.REJECTED
                    and r.get("approved_at") is None
                ):
                    r["approved_at"] = datetime.now(timezone.utc).isoformat()
                if (
                    current == OrderStatus.CONFIRMED
                    and new_status == OrderStatus.RELEASE
                    and r.get("released_at") is None
                ):
                    r["released_at"] = datetime.now(timezone.utc).isoformat()
                self._store.save(records)
                return Order.from_dict(r)
        raise KeyError(f"Order not found: {order_id}")

    # ---- Delete ----
    def delete(self, order_id: str) -> bool:
        records = self._store.load()
        new_records = [r for r in records if r["order_id"] != order_id]
        if len(new_records) == len(records):
            return False
        self._store.save(new_records)
        return True
