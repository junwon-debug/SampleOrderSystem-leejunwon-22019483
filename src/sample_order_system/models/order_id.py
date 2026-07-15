"""Order id generation: ORD-YYYYMMDD-XXXX (Phase3-PLAN §3-1)."""
from __future__ import annotations

from datetime import date


def next_order_id(existing_order_ids: list[str], today: date) -> str:
    prefix = f"ORD-{today.strftime('%Y%m%d')}-"
    seqs = [
        int(order_id[len(prefix):])
        for order_id in existing_order_ids
        if order_id.startswith(prefix)
    ]
    next_seq = max(seqs, default=0) + 1
    return f"{prefix}{next_seq:04d}"
