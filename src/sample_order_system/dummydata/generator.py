"""Pure dummy-data generation functions (Phase8-PLAN §3-3,
`.claude/skills/dummy-data-generator/SKILL.md`).

All randomness flows through an explicit ``random.Random`` instance passed
in by the caller (never the global ``random`` module), so that a given
``seed`` reproduces identical output byte for byte.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timezone

from sample_order_system.models.order_id import next_order_id

MATERIALS = [
    "SiC 파워기판-6인치",
    "GaN 에피웨이퍼",
    "실리콘 카바이드 다이",
    "사파이어 기판",
    "질화갈륨 트랜지스터",
]

CUSTOMER_NAMES = [
    "삼성전자 파운드리",
    "SK하이닉스",
    "ACME 반도체",
    "글로벌파운드리",
    "테스트 고객사",
]

ORDER_STATUSES = ["RESERVED", "REJECTED", "PRODUCING", "CONFIRMED", "RELEASE"]
ORDER_STATUS_WEIGHTS = [0.25, 0.05, 0.25, 0.20, 0.25]

_SAMPLE_ID_RE = re.compile(r"^S-(\d+)$")


def next_sample_id(existing_samples: list[dict]) -> str:
    seqs = []
    for s in existing_samples:
        match = _SAMPLE_ID_RE.match(s["id"])
        if match:
            seqs.append(int(match.group(1)))
    next_seq = max(seqs, default=0) + 1
    return f"S-{next_seq:03d}"


def generate_samples(count: int, existing_samples: list[dict], rng) -> list[dict]:
    samples: list[dict] = []
    pool = list(existing_samples)
    for _ in range(count):
        sample_id = next_sample_id(pool)
        sample = {
            "id": sample_id,
            "name": rng.choice(MATERIALS),
            "avg_production_time_min": round(rng.uniform(0.1, 1.0), 2),
            "yield": round(rng.uniform(0.7, 0.99), 3),
            "stock": rng.randint(0, 1000),
        }
        samples.append(sample)
        pool.append(sample)
    return samples


def generate_orders(
    count: int,
    samples_pool: list[dict],
    existing_orders: list[dict],
    rng,
    today: date,
) -> list[dict]:
    if not samples_pool:
        return []

    orders: list[dict] = []
    order_ids = [o["order_id"] for o in existing_orders]
    created_at = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).isoformat()
    for _ in range(count):
        sample = rng.choice(samples_pool)
        order_id = next_order_id(order_ids, today)
        order_ids.append(order_id)
        status = rng.choices(ORDER_STATUSES, weights=ORDER_STATUS_WEIGHTS)[0]
        approved_at = created_at if status in ("PRODUCING", "CONFIRMED", "RELEASE") else None
        released_at = created_at if status == "RELEASE" else None
        order = {
            "order_id": order_id,
            "sample_id": sample["id"],
            "customer_name": rng.choice(CUSTOMER_NAMES),
            "quantity": rng.randint(1, 500),
            "status": status,
            "created_at": created_at,
            "approved_at": approved_at,
            "released_at": released_at,
        }
        orders.append(order)
    return orders


def generate_production_queue_entries(
    orders: list[dict],
    samples_by_id: dict[str, dict],
    rng,
) -> list[dict]:
    entries: list[dict] = []
    for order in orders:
        if order["status"] != "PRODUCING":
            continue
        sample = samples_by_id.get(order["sample_id"], {})
        yield_ = sample.get("yield", 1.0) or 1.0
        quantity = order["quantity"]
        shortage_qty = quantity
        actual_production_qty = max(1, round(shortage_qty / yield_))
        entries.append(
            {
                "order_id": order["order_id"],
                "sample_id": order["sample_id"],
                "shortage_qty": shortage_qty,
                "actual_production_qty": actual_production_qty,
                "enqueued_at": datetime.now(timezone.utc).isoformat(),
                "status": "WAITING",
                "units_produced": 0,
                "started_at": None,
                "total_production_minutes": None,
                "estimated_completion_at": None,
            }
        )
    return entries
