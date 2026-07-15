"""Sample dataclass + SampleRepository (CRUD on top of JsonFileStore)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sample_order_system.storage.json_store import JsonFileStore


@dataclass
class Sample:
    id: str
    name: str
    avg_production_time_min: float
    yield_: float  # 'yield' is a Python builtin name, stored as "yield" in JSON
    stock: int

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "avg_production_time_min": self.avg_production_time_min,
            "yield": self.yield_,
            "stock": self.stock,
        }

    @staticmethod
    def from_dict(d: dict) -> "Sample":
        return Sample(
            id=d["id"],
            name=d["name"],
            avg_production_time_min=d["avg_production_time_min"],
            yield_=d["yield"],
            stock=d["stock"],
        )


class SampleRepository:
    def __init__(self, store: JsonFileStore) -> None:
        self._store = store

    # ---- Create ----
    def create(
        self,
        name: str,
        avg_production_time_min: float,
        yield_: float,
        stock: int = 0,
        id: str | None = None,
    ) -> Sample:
        records = self._store.load()
        sample_id = id or str(uuid.uuid4())
        if any(r["id"] == sample_id for r in records):
            raise ValueError(f"Sample id already exists: {sample_id}")
        sample = Sample(
            id=sample_id,
            name=name,
            avg_production_time_min=avg_production_time_min,
            yield_=yield_,
            stock=stock,
        )
        records.append(sample.to_dict())
        self._store.save(records)
        return sample

    # ---- Read ----
    def list_all(self) -> list[Sample]:
        return [Sample.from_dict(r) for r in self._store.load()]

    def get_by_id(self, sample_id: str) -> Sample | None:
        for r in self._store.load():
            if r["id"] == sample_id:
                return Sample.from_dict(r)
        return None

    def search_by_name(self, keyword: str) -> list[Sample]:
        keyword_lower = keyword.lower()
        return [
            Sample.from_dict(r)
            for r in self._store.load()
            if keyword_lower in r["name"].lower()
        ]

    # ---- Update ----
    def update(self, sample_id: str, **fields) -> Sample:
        records = self._store.load()
        for r in records:
            if r["id"] == sample_id:
                if "yield_" in fields:
                    fields["yield"] = fields.pop("yield_")
                for key, value in fields.items():
                    if key not in ("id", "name", "avg_production_time_min", "yield", "stock"):
                        raise ValueError(f"Unknown field: {key}")
                    r[key] = value
                self._store.save(records)
                return Sample.from_dict(r)
        raise KeyError(f"Sample not found: {sample_id}")

    def adjust_stock(self, sample_id: str, delta: int) -> Sample:
        """Increase (delta > 0) or decrease (delta < 0) stock quantity."""
        records = self._store.load()
        for r in records:
            if r["id"] == sample_id:
                new_stock = r["stock"] + delta
                if new_stock < 0:
                    raise ValueError("Stock cannot go below zero")
                r["stock"] = new_stock
                self._store.save(records)
                return Sample.from_dict(r)
        raise KeyError(f"Sample not found: {sample_id}")

    # ---- Delete ----
    def delete(self, sample_id: str) -> bool:
        records = self._store.load()
        new_records = [r for r in records if r["id"] != sample_id]
        if len(new_records) == len(records):
            return False
        self._store.save(new_records)
        return True
