"""CLI entrypoint for the dummy-data generator (Phase8-PLAN §3-3,
`.claude/skills/dummy-data-generator/SKILL.md`).

Usage:
    uv run dummydatagen --samples 12 --orders 36 --seed 42
"""
from __future__ import annotations

import argparse
import random
from datetime import date
from pathlib import Path

from sample_order_system.dummydata.generator import (
    generate_orders,
    generate_production_queue_entries,
    generate_samples,
)
from sample_order_system.storage.json_store import JsonFileStore


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate dummy Sample/Order test data.")
    parser.add_argument("--samples", type=int, default=0)
    parser.add_argument("--orders", type=int, default=0)
    parser.add_argument("--data-dir", type=str, default="data")
    parser.add_argument("--seed", type=int, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    rng = random.Random(args.seed)
    data_dir = Path(args.data_dir)

    samples_store = JsonFileStore(data_dir / "samples.json")
    orders_store = JsonFileStore(data_dir / "orders.json")
    queue_store = JsonFileStore(data_dir / "production_queue.json")

    existing_samples = samples_store.load()
    existing_orders = orders_store.load()
    existing_queue_entries = queue_store.load()

    new_samples = generate_samples(args.samples, existing_samples, rng)
    all_samples = existing_samples + new_samples

    samples_pool = all_samples if all_samples else new_samples
    new_orders = generate_orders(args.orders, samples_pool, existing_orders, rng, date.today())
    all_orders = existing_orders + new_orders

    samples_by_id = {s["id"]: s for s in all_samples}
    new_queue_entries = generate_production_queue_entries(new_orders, samples_by_id, rng)
    all_queue_entries = existing_queue_entries + new_queue_entries

    samples_store.save(all_samples)
    orders_store.save(all_orders)
    queue_store.save(all_queue_entries)
