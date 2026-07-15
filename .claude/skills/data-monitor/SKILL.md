---
name: data-monitor
description: Console monitoring dashboard patterns (order-count aggregation, stock status/remaining-ratio computation, polling refresh) for the SampleOrderSystem project, distilled from datamonitor-poc. Use when implementing SPEC.md §3.5 모니터링 or any read-only dashboard over the Sample/Order JSON data.
---

# Data Monitoring Dashboard (from `datamonitor-poc`)

Source PoC: `datamonitor-poc`. It's a read-only console dashboard over the
same Sample/Order JSON files as [[json-persistence]] — reuse its shape for
SPEC.md §3.5 (모니터링), but **replace its stock-threshold formula**, which
was a PoC-only placeholder since finalized differently by user feedback.

## What to reuse as-is

### Order-count aggregation (matches SPEC §3.5 / §5 rule #4 exactly)

```python
TRACKED_ORDER_STATUSES = ["RESERVED", "CONFIRMED", "PRODUCING", "RELEASE"]

def order_counts_by_status(orders):
    counts = {status: 0 for status in TRACKED_ORDER_STATUSES}
    for order in orders:
        status = order.get("status")
        if status in counts:
            counts[status] += 1
    return counts
```

`REJECTED` is excluded from `TRACKED_ORDER_STATUSES` entirely — a status
with zero orders is still shown as `0`, not omitted. This is exactly SPEC
§3.5's "REJECTED는 집계에서 제외" requirement — port unchanged.

### Polling/refresh CLI shape

```
python -m datamonitor.cli --once              # one-shot print (scripting/tests)
python -m datamonitor.cli                     # poll every 5s (default), redraw, Ctrl+C to stop
python -m datamonitor.cli --interval 2         # custom interval
python -m datamonitor.cli path/to/other.json --once
```

Reuse this `--once` vs. polling-loop split: `--once` makes the dashboard
logic trivially unit-testable (pure functions over already-loaded JSON, no
sleep loop involved), while the polling loop is a thin wrapper that just
calls the same functions repeatedly and redraws.

### Summary dashboard fields

```python
def summary_dashboard(samples, orders):
    counts = order_counts_by_status(orders)
    stocks = stock_report(samples)
    return {
        "total_samples": len(samples),
        "total_stock": sum(s.get("stock", 0) for s in samples),
        "total_orders": len(orders),
        "active_orders": sum(counts.values()),
        "producing_count": counts.get("PRODUCING", 0),
        "depleted_sample_count": sum(1 for s in stocks if s["status"] == "고갈"),
        "low_stock_sample_count": sum(1 for s in stocks if s["status"] == "부족"),
        "order_counts": counts,
    }
```

Matches the summary figures shown on SPEC's main-menu example screen
(등록 시료 종수, 총 재고, 전체 주문 건수, 생산 대기 건수) — reuse this shape for
`main.py`'s main-menu summary line too, not just the monitoring screen.

## What NOT to reuse: the stock-status formula

This PoC used a **placeholder, arbitrary global constant** because the
Sample schema has no "max capacity" field:

```python
STOCK_CAPACITY = 100       # PoC placeholder — do NOT carry into the real system
LOW_STOCK_RATIO = 0.2
```

SPEC.md §3.5 (finalized via user feedback) replaces this with a per-sample,
order-driven formula. Implement this instead:

```python
def order_total_for_sample(sample_id, orders) -> int:
    """Sum of quantity for RESERVED + PRODUCING + CONFIRMED orders of this sample."""
    return sum(
        o["quantity"] for o in orders
        if o["sample_id"] == sample_id and o["status"] in ("RESERVED", "PRODUCING", "CONFIRMED")
    )

def stock_status(stock: int, order_total: int) -> str:
    if stock == 0:
        return "고갈"                    # unconditional, regardless of order_total
    if stock < order_total:
        return "부족"
    return "여유"

def remaining_pct(stock: int, order_total: int) -> float:
    denom = max(500, order_total)        # SPEC-fixed floor, not a per-sample capacity field
    return round(stock / denom * 100, 1)
```

This is a direct swap-in replacement for this PoC's `_stock_status` /
`remaining_pct` computation — same call sites, different formula. See
`SPEC.md` §3.5 for the authoritative definition if it's revised further.

## Known limitations to carry forward

- Polling re-reads the entire JSON file every interval (no mtime/diff
  check). Acceptable at PoC data volumes; revisit only if this becomes a
  measurable bottleneck.
- Korean status labels (여유/부족/고갈) can garble on Windows cp949 consoles
  — same fix as [[mvc-scaffold]]: `chcp 65001` / `PYTHONUTF8=1`.
- This tool is read-only by design; it must never write to the Sample/Order
  JSON files (that's [[json-persistence]]'s responsibility).

## Tests to port over

`tests/test_monitor.py` covers: status-count aggregation excluding
REJECTED (with zero-count statuses still present), stock-status boundary
values, remaining-percent calculation, and every summary-dashboard field.
Port these, then replace the stock-status/remaining-pct test cases with
ones asserting the SPEC §3.5 formula above instead of the PoC's
`STOCK_CAPACITY`-based one.
