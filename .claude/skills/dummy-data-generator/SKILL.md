---
name: dummy-data-generator
description: CLI tool patterns for generating reproducible, appendable dummy Sample/Order test data for the SampleOrderSystem project, distilled from dummydatagenerator-poc. Use when building or extending the test-data generator, or when seeding data for manual/integration testing.
---

# Dummy Data Generator (from `dummydatagenerator-poc`)

Source PoC: `dummydatagenerator-poc`. Generates Sample/Order records matching
the shared schema from [[json-persistence]] and appends them to the same
JSON files the real system reads/writes — reuse this design directly for
seeding test data against the real SampleOrderSystem.

## CLI shape to reuse

```bash
uv run dummydatagen --samples 12 --orders 36 --seed 42
uv run dummydatagen --samples 5 --orders 10 --data-dir ./data
```

| Flag | Meaning | Default |
|---|---|---|
| `--samples` | number of new Sample records to generate | 0 |
| `--orders` | number of new Order records to generate | 0 |
| `--data-dir` | directory holding `samples.json`/`orders.json` | `data` |
| `--seed` | RNG seed for reproducible output | `None` (nondeterministic) |

## Append, never overwrite

```python
existing_samples = load_json(samples_path)
new_samples = generate_samples(samples_count, existing_samples, rng)
all_samples = existing_samples + new_samples
save_json(samples_path, all_samples)   # existing records preserved
```

Running the tool twice accumulates data rather than resetting it — this
matches how the real system's own JSON files should behave, and lets you
seed incrementally during manual testing without wiping in-progress state.

## ID continuation rules (must match the real system's ID formats)

```python
def next_sample_id(existing_samples) -> str:
    """S-001, S-002, ... continuing from the max existing numeric suffix."""

def next_order_seq_for_date(existing_orders, date_str) -> int:
    """Per-date sequence for ORD-YYYYMMDD-NNNN, continuing from the max seq for that date."""
```

`SCREEN_SPEC.md`'s order-number format (`ORD-YYYYMMDD-XXXX`) is a **required**
format per SPEC.md §3 feedback, not just an example — this generator's
`next_order_seq_for_date` already implements it correctly; reuse verbatim.

## Field value ranges (for realistic seed data)

```
avg_production_time_min : uniform(0.1, 1.0), rounded to 2 decimals
yield                    : uniform(0.7, 0.99), rounded to 3 decimals
stock                    : randint(0, 1000)
quantity (order)         : randint(1, 500)
status (order)           : weighted random —
    RESERVED 25%, REJECTED 5%, PRODUCING 25%, CONFIRMED 20%, RELEASE 25%
```

New orders reference samples from **the full pool** (existing + newly
generated in this run), not only newly generated ones — so seeding orders
against a pre-existing sample catalog works correctly:

```python
samples_pool = all_samples if all_samples else new_samples
new_orders = generate_orders(orders_count, samples_pool, existing_orders, rng)
```

If `samples_pool` is empty (no samples exist and `--samples 0` was passed),
`generate_orders` returns `[]` rather than raising — replicate this guard.

## Reproducibility

All randomness flows through a single `random.Random(seed)` instance passed
explicitly into every generation function (never the global `random`
module) — this is what makes `--seed 42` reproduce identical output byte
for byte. Keep this pattern if extending the generator (e.g. adding
production-queue dummy entries per SPEC §3.6): thread the same `rng` through
rather than instantiating a new `Random()` per function.

## Known limitations to carry forward

- Not safe for concurrent CLI invocations against the same `--data-dir`
  (single-process tool, no file locking) — matches the single-user console
  app assumption elsewhere in the project.
- `MATERIALS` / `CUSTOMER_NAMES` are hardcoded demo pools, not real
  semiconductor industry data — fine for test seeding, don't read
  generated names as meaningful.
- Loads/serializes the entire JSON file per run; fine at PoC volumes, would
  need streaming if generating hundreds of thousands of records.

## Tests to port over

`tests/test_generator.py` covers: ID-continuation numbering, per-field
value ranges/types, `--seed` reproducibility, JSON save/append round-trip,
and the empty-samples-pool edge case for order generation. Port these
directly — the schema and ID formats are unchanged for the real system.
