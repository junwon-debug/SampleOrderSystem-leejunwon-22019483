"""ProductionQueueEntry dataclass + ProductionQueueRepository (SPEC.md §4.3).

Phase 4 defines only the minimal fields needed to register a queue entry at
approval time. Progress/status/estimated-completion fields are left for
Phase 5 to add once the production line actually starts consuming the queue.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from sample_order_system.storage.json_store import JsonFileStore


@dataclass
class ProductionQueueEntry:
    order_id: str
    sample_id: str
    shortage_qty: int
    actual_production_qty: int
    enqueued_at: str
    status: str = "WAITING"
    units_produced: int = 0
    started_at: str | None = None
    total_production_minutes: float | None = None
    estimated_completion_at: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "ProductionQueueEntry":
        return ProductionQueueEntry(**d)


class ProductionQueueRepository:
    def __init__(self, store: JsonFileStore) -> None:
        self._store = store

    # ---- Create ----
    def create(
        self,
        order_id: str,
        sample_id: str,
        shortage_qty: int,
        actual_production_qty: int,
        enqueued_at: str | None = None,
    ) -> ProductionQueueEntry:
        records = self._store.load()
        entry = ProductionQueueEntry(
            order_id=order_id,
            sample_id=sample_id,
            shortage_qty=shortage_qty,
            actual_production_qty=actual_production_qty,
            enqueued_at=enqueued_at or datetime.now(timezone.utc).isoformat(),
        )
        records.append(entry.to_dict())
        self._store.save(records)
        return entry

    # ---- Read ----
    def list_all(self) -> list[ProductionQueueEntry]:
        return [ProductionQueueEntry.from_dict(r) for r in self._store.load()]

    def list_by_sample(self, sample_id: str) -> list[ProductionQueueEntry]:
        return [
            ProductionQueueEntry.from_dict(r)
            for r in self._store.load()
            if r["sample_id"] == sample_id
        ]

    def get_by_order_id(self, order_id: str) -> ProductionQueueEntry | None:
        for r in self._store.load():
            if r["order_id"] == order_id:
                return ProductionQueueEntry.from_dict(r)
        return None

    # ---- Update ----
    def mark_in_progress(
        self,
        order_id: str,
        started_at: str,
        total_production_minutes: float,
        estimated_completion_at: str,
    ) -> ProductionQueueEntry:
        records = self._store.load()
        for r in records:
            if r["order_id"] == order_id:
                r["status"] = "IN_PROGRESS"
                r["started_at"] = started_at
                r["total_production_minutes"] = total_production_minutes
                r["estimated_completion_at"] = estimated_completion_at
                self._store.save(records)
                return ProductionQueueEntry.from_dict(r)
        raise KeyError(f"Production queue entry not found: {order_id}")

    def increment_units_produced(self, order_id: str, units_produced: int) -> ProductionQueueEntry:
        records = self._store.load()
        for r in records:
            if r["order_id"] == order_id:
                r["units_produced"] = units_produced
                self._store.save(records)
                return ProductionQueueEntry.from_dict(r)
        raise KeyError(f"Production queue entry not found: {order_id}")

    # ---- Delete ----
    def delete_by_order_id(self, order_id: str) -> bool:
        records = self._store.load()
        new_records = [r for r in records if r["order_id"] != order_id]
        if len(new_records) == len(records):
            return False
        self._store.save(new_records)
        return True
