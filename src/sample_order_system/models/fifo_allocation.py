"""FIFO stock allocation pure function (SPEC.md §3.4.1).

Kept free of repository I/O so it can be unit tested in isolation, mirroring
the design convention established by ``order_id.py`` in Phase 3.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from sample_order_system.models.order import OrderStatus


@dataclass
class AllocationResult:
    new_status: OrderStatus
    shortage_qty: int
    actual_production_qty: int
    estimated_production_minutes: float


def evaluate_allocation(
    order_quantity: int,
    current_stock: int,
    queued_production_qty: int,
    preceding_unfulfilled_qty: int,
    yield_: float,
    avg_production_time_min: float,
) -> AllocationResult:
    if yield_ <= 0:
        raise ValueError("Yield must be greater than zero to evaluate production allocation.")

    immediately_confirmable_stock = current_stock - preceding_unfulfilled_qty
    if immediately_confirmable_stock >= order_quantity:
        return AllocationResult(OrderStatus.CONFIRMED, 0, 0, 0.0)

    available = current_stock + queued_production_qty
    required = preceding_unfulfilled_qty + order_quantity
    if available >= required:
        # Already-queued production (for other orders ahead in line) will
        # eventually cover this order too; no new queue entry is needed. This
        # order waits in PRODUCING and gets cascade-confirmed (SPEC.md
        # §3.4.1, ProductionLineService._cascade_confirm) as existing queued
        # units complete.
        return AllocationResult(OrderStatus.PRODUCING, 0, 0, 0.0)

    shortage = required - available
    actual_production_qty = math.ceil(shortage / yield_)
    return AllocationResult(
        OrderStatus.PRODUCING,
        shortage,
        actual_production_qty,
        avg_production_time_min * actual_production_qty,
    )
