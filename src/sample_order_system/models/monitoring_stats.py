"""Pure monitoring calculations for [4] 모니터링 (SPEC.md §3.5)."""
from __future__ import annotations

TRACKED_ORDER_STATUSES = ["RESERVED", "CONFIRMED", "PRODUCING", "RELEASE"]

_ORDER_TOTAL_STATUSES = ("RESERVED", "PRODUCING", "CONFIRMED")


def order_counts_by_status(orders) -> dict:
    counts = {status: 0 for status in TRACKED_ORDER_STATUSES}
    for order in orders:
        if order.status in counts:
            counts[order.status] += 1
    return counts


def order_total_for_sample(sample_id, orders) -> int:
    return sum(
        order.quantity
        for order in orders
        if order.sample_id == sample_id and order.status in _ORDER_TOTAL_STATUSES
    )


def stock_status(stock: int, order_total: int) -> str:
    if stock == 0:
        return "고갈"
    if stock < order_total:
        return "부족"
    return "여유"


def remaining_pct(stock: int, order_total: int) -> float:
    denom = max(500, order_total)
    return round(stock / denom * 100, 1)


def stock_report(samples, orders) -> list:
    report = []
    for sample in samples:
        order_total = order_total_for_sample(sample.id, orders)
        stock = sample.stock
        report.append(
            {
                "sample": sample,
                "stock": stock,
                "status": stock_status(stock, order_total),
                "remaining_pct": remaining_pct(stock, order_total),
            }
        )
    return report
