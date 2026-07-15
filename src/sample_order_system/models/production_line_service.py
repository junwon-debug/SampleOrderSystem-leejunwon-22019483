"""ProductionLineService: single-line FIFO consumption of the production
queue, unit-by-unit (incremental) production model (Phase 5 PLAN §5,
SPEC.md §3.6, §3.4.1).

Each queue entry's ``actual_production_qty`` is produced one unit at a time,
every ``sample.avg_production_time_min`` minutes. Every time a single unit
completes, stock is incremented by 1 and the FIFO cascade confirmation
(§3.4.1) is re-evaluated immediately (not only once the whole entry is
done).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sample_order_system.models.order import OrderStatus


@dataclass
class CurrentJobView:
    order_id: str
    sample_id: str
    sample_name: str
    order_quantity: int
    current_stock: int
    shortage_qty: int
    actual_production_qty: int
    yield_: float
    total_production_minutes: float
    progress_pct: float
    estimated_completion_at: str


@dataclass
class WaitingJobView:
    order: int
    order_id: str
    sample_id: str
    sample_name: str
    order_quantity: int
    shortage_qty: int
    actual_production_qty: int
    estimated_completion_at: str


class ProductionLineService:
    def __init__(self, queue_repo, order_repo, sample_repo, now_fn=datetime.now):
        self.queue_repo = queue_repo
        self.order_repo = order_repo
        self.sample_repo = sample_repo
        self.now_fn = now_fn

    # ---- core tick ----
    def process(self, now: datetime | None = None) -> None:
        now = now or self.now_fn()
        # ``cursor`` tracks the virtual time at which the line last became
        # free. It starts equal to ``now`` (a genuinely idle line starts the
        # next job right now), but once a unit/entry completes mid-loop, the
        # line frees up at that unit's *due* time, not at the wall-clock
        # ``now`` of this call. Using ``cursor`` (rather than ``now``) as the
        # start time for the next entry lets several entries be started and
        # fully completed within a single ``process()`` call when ``now`` is
        # far in the future (PLAN §5-1/§10-3).
        cursor = now
        while True:
            entries = self.queue_repo.list_all()
            in_progress = next((e for e in entries if e.status == "IN_PROGRESS"), None)

            if in_progress is None:
                waiting = [e for e in entries if e.status == "WAITING"]
                if not waiting:
                    return
                self._start_entry(waiting[0], cursor)
                continue

            sample = self.sample_repo.get_by_id(in_progress.sample_id)
            unit_minutes = sample.avg_production_time_min
            next_unit_no = in_progress.units_produced + 1
            started_at = datetime.fromisoformat(in_progress.started_at)
            next_unit_due_at = started_at + timedelta(minutes=unit_minutes * next_unit_no)

            if now < next_unit_due_at:
                return

            self._complete_one_unit(in_progress, next_unit_no)
            cursor = next_unit_due_at
            continue

    def _start_entry(self, entry, now: datetime) -> None:
        sample = self.sample_repo.get_by_id(entry.sample_id)
        total_minutes = sample.avg_production_time_min * entry.actual_production_qty
        started_at = now
        estimated_completion_at = started_at + timedelta(minutes=total_minutes)
        self.queue_repo.mark_in_progress(
            entry.order_id,
            started_at.isoformat(),
            total_minutes,
            estimated_completion_at.isoformat(),
        )

    def _complete_one_unit(self, entry, next_unit_no: int) -> None:
        self.sample_repo.adjust_stock(entry.sample_id, 1)
        self._cascade_confirm(entry.sample_id)

        if next_unit_no >= entry.actual_production_qty:
            self.queue_repo.delete_by_order_id(entry.order_id)
        else:
            self.queue_repo.increment_units_produced(entry.order_id, next_unit_no)

    def _cascade_confirm(self, sample_id: str) -> None:
        stock = self.sample_repo.get_by_id(sample_id).stock
        all_orders = self.order_repo.list_all()

        confirmed_reserved = sum(
            o.quantity
            for o in all_orders
            if o.sample_id == sample_id and o.status == OrderStatus.CONFIRMED.value
        )
        producing_orders = sorted(
            (
                o
                for o in all_orders
                if o.sample_id == sample_id and o.status == OrderStatus.PRODUCING.value
            ),
            key=lambda o: o.approved_at or "",
        )
        running_stock = stock - confirmed_reserved
        for order in producing_orders:
            if running_stock >= order.quantity:
                self.order_repo.transition_status(order.order_id, OrderStatus.CONFIRMED)
                running_stock -= order.quantity
            else:
                break

    # ---- display-only views ----
    def current_job_view(self) -> CurrentJobView | None:
        entries = self.queue_repo.list_all()
        entry = next((e for e in entries if e.status == "IN_PROGRESS"), None)
        if entry is None:
            return None

        sample = self.sample_repo.get_by_id(entry.sample_id)
        order = self.order_repo.get_by_id(entry.order_id)
        now = self.now_fn()
        started_at = datetime.fromisoformat(entry.started_at)
        elapsed_minutes = (now - started_at).total_seconds() / 60.0
        progress_pct = min(100.0, elapsed_minutes / entry.total_production_minutes * 100.0)

        return CurrentJobView(
            order_id=entry.order_id,
            sample_id=entry.sample_id,
            sample_name=sample.name,
            order_quantity=order.quantity if order is not None else 0,
            current_stock=sample.stock,
            shortage_qty=entry.shortage_qty,
            actual_production_qty=entry.actual_production_qty,
            yield_=sample.yield_,
            total_production_minutes=entry.total_production_minutes,
            progress_pct=progress_pct,
            estimated_completion_at=entry.estimated_completion_at,
        )

    def waiting_queue_view(self) -> list[WaitingJobView]:
        entries = self.queue_repo.list_all()
        in_progress = next((e for e in entries if e.status == "IN_PROGRESS"), None)
        waiting = [e for e in entries if e.status == "WAITING"]

        if in_progress is not None:
            cumulative_eta = datetime.fromisoformat(in_progress.estimated_completion_at)
        else:
            cumulative_eta = self.now_fn()

        views: list[WaitingJobView] = []
        for idx, entry in enumerate(waiting, start=1):
            sample = self.sample_repo.get_by_id(entry.sample_id)
            total_minutes = sample.avg_production_time_min * entry.actual_production_qty
            cumulative_eta = cumulative_eta + timedelta(minutes=total_minutes)
            views.append(
                WaitingJobView(
                    order=idx,
                    order_id=entry.order_id,
                    sample_id=entry.sample_id,
                    sample_name=sample.name,
                    order_quantity=(
                        self.order_repo.get_by_id(entry.order_id).quantity
                        if self.order_repo.get_by_id(entry.order_id) is not None
                        else 0
                    ),
                    shortage_qty=entry.shortage_qty,
                    actual_production_qty=entry.actual_production_qty,
                    estimated_completion_at=cumulative_eta.isoformat(),
                )
            )
        return views
