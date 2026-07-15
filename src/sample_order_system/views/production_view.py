"""Console UI for [5] 생산라인 조회 (SCREEN_SPEC.md §6, SPEC.md §3.6)."""
from __future__ import annotations

from datetime import datetime


def _fmt_time(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%H:%M")


def _bar(pct: float, width: int = 10) -> str:
    filled = round(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


class ProductionView:
    def show_current_job(self, job) -> None:
        print("---------------------------------------------------------------------")
        print(" 현재 처리 중")
        print()
        if job is None:
            print(" 현재 처리 중인 작업 없음")
            return

        print(f"  주문번호  {job.order_id}   시료  {job.sample_name}")
        print(
            f"  주문량    {job.order_quantity} ea   재고 {job.current_stock} ea → "
            f"부족 {job.shortage_qty} ea → 실생산량 {job.actual_production_qty} ea"
        )
        print(f"           (수율 {job.yield_} / {job.total_production_minutes} min)")
        pct = round(job.progress_pct)
        print(f"  진행      {_bar(job.progress_pct)} {pct}%   완료 예정 {_fmt_time(job.estimated_completion_at)}")

    def show_waiting_queue(self, jobs) -> None:
        print("---------------------------------------------------------------------")
        print(" 대기 중인 주문 (FIFO 순)")
        print()
        if not jobs:
            print(" 대기 중인 주문 없음")
            return

        print(" 순서  주문번호   시료               주문량  부족분  실생산량  예상 완료")
        for job in jobs:
            print(
                f"  {job.order:<3} {job.order_id:<9} {job.sample_name:<18} "
                f"{job.order_quantity:>5} ea  {job.shortage_qty:>4} ea  "
                f"{job.actual_production_qty:>5} ea   {_fmt_time(job.estimated_completion_at)}"
            )
