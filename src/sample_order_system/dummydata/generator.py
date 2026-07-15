"""Pure dummy-data generation functions (Phase8-PLAN §3-3,
`.claude/skills/dummy-data-generator/SKILL.md`;
docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md §3).

All randomness flows through an explicit ``random.Random`` instance passed
in by the caller (never the global ``random`` module), so that a given
``seed`` reproduces identical output byte for byte.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timezone

from sample_order_system.models.fifo_allocation import evaluate_allocation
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

# Stage 1 (intent) weights: docs/BUGFIX-dummydata-status-ignores-stock-allocation-PLAN.md
# §3.1. Rough approximation of the previous 5-way status distribution, tunable
# without re-approval per plan §6 Open Question 1.
_INTENT_CHOICES = ["RESERVED_ONLY", "REJECTED", "APPROVE"]
_INTENT_WEIGHTS = [0.25, 0.05, 0.70]

# Stage 3 (release promotion) weight, applied only to orders resolved
# CONFIRMED in stage 2 (§3.1): ~25/(25+20) preserves the previous ratio of
# RELEASE vs CONFIRMED-remaining orders.
_RELEASE_PROMOTION_WEIGHT = 0.556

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


def _initial_sim_state(sample_id: str, current_stock: int, existing_orders: list[dict],
                        existing_queue_entries: list[dict]) -> dict:
    preceding_unfulfilled_qty = sum(
        o["quantity"]
        for o in existing_orders
        if o.get("sample_id") == sample_id and o.get("status") in ("CONFIRMED", "PRODUCING")
    )
    queued_production_qty = sum(
        e["actual_production_qty"]
        for e in existing_queue_entries
        if e.get("sample_id") == sample_id
    )
    return {
        "current_stock": current_stock,
        "preceding_unfulfilled_qty": preceding_unfulfilled_qty,
        "queued_production_qty": queued_production_qty,
    }


def generate_orders(
    count: int,
    samples_pool: list[dict],
    existing_orders: list[dict],
    existing_queue_entries: list[dict],
    rng,
    today: date,
) -> tuple[list[dict], list[dict]]:
    if not samples_pool:
        return [], []

    orders: list[dict] = []
    queue_entries: list[dict] = []
    order_ids = [o["order_id"] for o in existing_orders]
    created_at = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).isoformat()

    sim_state: dict[str, dict] = {}

    def _state_for(sample: dict) -> dict:
        sample_id = sample["id"]
        if sample_id not in sim_state:
            sim_state[sample_id] = _initial_sim_state(
                sample_id, sample.get("stock", 0), existing_orders, existing_queue_entries
            )
        return sim_state[sample_id]

    for _ in range(count):
        sample = rng.choice(samples_pool)
        order_id = next_order_id(order_ids, today)
        order_ids.append(order_id)
        quantity = rng.randint(1, 500)
        customer_name = rng.choice(CUSTOMER_NAMES)

        intent = rng.choices(_INTENT_CHOICES, weights=_INTENT_WEIGHTS)[0]

        status: str
        approved_at = None
        released_at = None

        if intent == "RESERVED_ONLY":
            status = "RESERVED"
        elif intent == "REJECTED":
            status = "REJECTED"
        else:
            state = _state_for(sample)
            result = evaluate_allocation(
                order_quantity=quantity,
                current_stock=state["current_stock"],
                queued_production_qty=state["queued_production_qty"],
                preceding_unfulfilled_qty=state["preceding_unfulfilled_qty"],
                yield_=sample.get("yield", 1.0) or 1.0,
                avg_production_time_min=sample.get("avg_production_time_min", 1.0),
            )
            if result.new_status == "CONFIRMED":
                state["preceding_unfulfilled_qty"] += quantity
                approved_at = created_at
                promote_to_release = rng.choices(
                    [True, False], weights=[_RELEASE_PROMOTION_WEIGHT, 1 - _RELEASE_PROMOTION_WEIGHT]
                )[0]
                if promote_to_release:
                    state["current_stock"] -= quantity
                    state["preceding_unfulfilled_qty"] -= quantity
                    status = "RELEASE"
                    released_at = created_at
                else:
                    status = "CONFIRMED"
            else:
                state["preceding_unfulfilled_qty"] += quantity
                state["queued_production_qty"] += result.actual_production_qty
                status = "PRODUCING"
                approved_at = created_at
                if result.actual_production_qty > 0:
                    queue_entries.append(
                        {
                            "order_id": order_id,
                            "sample_id": sample["id"],
                            "shortage_qty": result.shortage_qty,
                            "actual_production_qty": result.actual_production_qty,
                            "enqueued_at": created_at,
                            "status": "WAITING",
                            "units_produced": 0,
                            "started_at": None,
                            "total_production_minutes": None,
                            "estimated_completion_at": None,
                        }
                    )

        order = {
            "order_id": order_id,
            "sample_id": sample["id"],
            "customer_name": customer_name,
            "quantity": quantity,
            "status": status,
            "created_at": created_at,
            "approved_at": approved_at,
            "released_at": released_at,
        }
        orders.append(order)

    for sample_id, state in sim_state.items():
        sample = next(s for s in samples_pool if s["id"] == sample_id)
        sample["stock"] = state["current_stock"]

    return orders, queue_entries
