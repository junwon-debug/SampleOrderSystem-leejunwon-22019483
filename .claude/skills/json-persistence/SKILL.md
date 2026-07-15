---
name: json-persistence
description: Reusable JSON-file persistence layer (atomic writes + Sample/Order repository CRUD + status state machine) for the SampleOrderSystem project, distilled from datapersistence-poc. Use when implementing or reviewing the data/storage layer, Sample/Order repositories, or order status transitions.
---

# JSON Persistence Layer (from `datapersistence-poc`)

Source PoC: `datapersistence-poc/` (28 passing tests). This skill captures the
validated persistence design so the main SampleOrderSystem project can reuse
it directly instead of re-deriving it.

## Layered design

```
storage.py      # generic atomic JSON file store (list[dict] <-> file)
models.py       # Sample / Order dataclasses + OrderStatus state machine
repository.py   # SampleRepository / OrderRepository (CRUD on top of storage)
```

Keep persistence in exactly this shape: a storage layer that knows nothing
about domain fields, and a repository layer that knows nothing about file
I/O. Models stay plain dataclasses with `to_dict`/`from_dict`.

## `JsonFileStore` — atomic write pattern

Critical property proven by the PoC: a crash mid-write must never corrupt
the data file, and concurrent access within one process must not race.

```python
class JsonFileStore:
    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write_raw([])

    def load(self) -> list[dict]:
        with self._lock:
            ...  # missing file -> [], empty file -> [], invalid JSON -> raise ValueError

    def save(self, records: list[dict]) -> None:
        with self._lock:
            self._write_raw(records)

    def _write_raw(self, records):
        tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, self.path)   # atomic on POSIX and Windows
```

Reuse this verbatim: write to a `.tmp` sibling file, `fsync`, then
`os.replace`. Do not write directly to the target path.

## Shared data schema

These field names/types are shared across all 4 PoCs and must not drift
when building the real system (dummy data generator, monitor, and MVC PoC
all assume this exact shape):

```
Sample: {id, name, avg_production_time_min, yield, stock}
Order:  {order_id, sample_id, customer_name, quantity, status, created_at}
```

- `yield` is a Python builtin name — store the field as `yield` in JSON but
  name the dataclass attribute `yield_` in code (see `models.py`).
- `status` ∈ `{RESERVED, REJECTED, PRODUCING, CONFIRMED, RELEASE}`.

## Order status state machine

```python
TRANSITIONS = {
    RESERVED:  {CONFIRMED, PRODUCING, REJECTED},
    PRODUCING: {CONFIRMED},
    CONFIRMED: {RELEASE},
    REJECTED:  set(),
    RELEASE:   set(),
}
```

`transition_status(order_id, new_status)` looks up the current status,
checks `new_status` is in the allowed set, and raises `ValueError` on an
invalid transition. This matches SPEC.md's state diagram (§2) and business
rules (§5) — reuse this table as-is. It also already reflects SPEC rule #9
(no transition out of `PRODUCING` back to `REJECTED`) and SPEC rule #8 (no
partial-release state — `RELEASE` is terminal).

> **Not yet covered by this PoC, must be added for the real system:** the
> FIFO stock-reservation decision logic in SPEC.md §3.4.1 (whether a
> `RESERVED` order becomes `CONFIRMED` or `PRODUCING`, and how much to
> queue for production) is business logic that sits **above** this
> repository layer — implement it in a service/controller that calls
> `adjust_stock` / `transition_status`, not inside the repository itself.

## Repository CRUD surface to replicate

```python
SampleRepository:
    create(name, avg_production_time_min, yield_, stock=0, id=None) -> Sample
    list_all() -> list[Sample]
    get_by_id(sample_id) -> Sample | None
    search_by_name(keyword) -> list[Sample]
    update(sample_id, **fields) -> Sample
    adjust_stock(sample_id, delta) -> Sample   # raises if result would go < 0
    delete(sample_id) -> bool

OrderRepository:
    create(sample_id, customer_name, quantity, order_id=None, status=RESERVED, created_at=None) -> Order
    list_all() -> list[Order]
    get_by_id(order_id) -> Order | None
    list_by_status(status) -> list[Order]
    transition_status(order_id, new_status) -> Order   # validated, raises ValueError
    delete(order_id) -> bool
```

Note PRD.md explicitly excludes partial cancel/release (§2), so `delete` on
`Order` should likely not be exposed as a user-facing menu action in the
real system even though the PoC keeps it as an unconditional hard delete
for its own convenience.

## Known limitations to carry forward or explicitly resolve

- Concurrency safety is only an in-process `threading.Lock` — no
  cross-process file lock. Fine for a single console-app user (matches
  PRD's single-user assumption), but don't assume it's safe if the real
  system ever runs multiple processes against the same JSON files.
- No schema migration support; the JSON schema is assumed fixed.
- The `id`/`order_id` uniqueness check does a linear scan (`any(...)`) on
  every `create`; acceptable at PoC data volumes, revisit if order counts
  grow large.

## Tests to port over

`datapersistence-poc/tests/` has 28 tests covering: missing-file bootstrap,
save/load round trip, no leftover `.tmp` after write, corrupted-file
error, duplicate-id guards, search/filter, stock floor-at-zero guard, every
valid/invalid status transition, and restart persistence (new repository
instance re-reads previously saved records). Port these as the baseline
test suite for the real persistence layer, then extend with the FIFO
reservation logic tests once that's implemented.
