---
name: mvc-scaffold
description: Console MVC package structure and controller-dispatch wiring pattern for the SampleOrderSystem project, distilled from consolemvc-poc. Use when setting up the project skeleton, adding a new menu/screen, or wiring Model/View/Controller together in main.py.
---

# Console MVC Scaffold (from `consolemvc-poc`)

Source PoC: `consolemvc-poc/` (26 passing tests, structure/flow-only PoC —
business logic is intentionally minimal there). This skill captures the
package layout and dependency-wiring pattern to reuse for the real
SampleOrderSystem implementation.

## Package layout — one Controller + View pair per main menu item

```
src/<pkg>/
  models/
    sample.py     # Sample dataclass + SampleRepository
    order.py      # Order dataclass + OrderRepository + OrderStatus
  views/
    main_view.py        # menu screen (banner + summary + choices)
    sample_view.py       # [1] 시료 관리
    order_view.py         # [2] 시료 주문
    approval_view.py      # [3] 주문 승인/거절
    monitoring_view.py    # [4] 모니터링
    production_view.py    # [5] 생산라인 조회
    release_view.py       # [6] 출고 처리
  controllers/
    main_controller.py       # dispatches menu choice -> sub-controller
    sample_controller.py
    order_controller.py
    approval_controller.py
    monitoring_controller.py
    production_controller.py
    release_controller.py
  storage/
    json_store.py   # only if not reusing the [[json-persistence]] skill's storage.py
main.py             # wiring/composition root + main loop start
```

This maps directly onto SPEC.md §3's seven screens (메인 메뉴 + 6 sub-menus) and
`SCREEN_SPEC.md`'s screen numbering — keep controller/view names aligned to
those section numbers so the mapping stays obvious.

## Layering rules (verified by the PoC's test design)

- **Model** never imports View or Controller. Pure data + persistence only.
- **View** never contains business logic — only console input/output
  formatting. It should be swappable for a test stub with zero behavior
  change in the controller.
- **Controller** holds the flow control only: read input via View, call
  Model, decide what to show next via View. Business rules that don't fit
  in a one-line model call (e.g. the SPEC §3.4.1 FIFO reservation decision)
  belong in a controller method or a dedicated service the controller
  calls — not inside the View.
- Views are **constructor-injected** into controllers, never constructed
  internally. This is what lets tests replace a real console `View` with a
  fake that records calls instead of doing I/O — no `input()`/`print()`
  ever runs during the test suite.

## Composition root pattern (`main.py`)

```python
def build_main_controller() -> MainController:
    sample_repo = SampleRepository(DATA_DIR / "samples.json")
    order_repo = OrderRepository(DATA_DIR / "orders.json")

    sample_controller = SampleController(sample_repo, SampleView())
    order_controller = OrderController(order_repo, OrderView())
    approval_controller = ApprovalController(order_repo, ApprovalView())
    monitoring_controller = MonitoringController(sample_repo, order_repo, MonitoringView())
    production_controller = ProductionController(order_repo, ProductionView())
    release_controller = ReleaseController(order_repo, sample_repo, ReleaseView())

    return MainController(
        sample_controller=sample_controller,
        order_controller=order_controller,
        approval_controller=approval_controller,
        monitoring_controller=monitoring_controller,
        production_controller=production_controller,
        release_controller=release_controller,
        view=MainView(),
    )


def main() -> None:
    build_main_controller().run()
```

All wiring happens in one place (`main.py`); every controller receives its
dependencies (repositories + view) through its constructor. Add the
production-queue repository/controller here the same way when implementing
SPEC §3.6 (this PoC left `PRODUCING → CONFIRMED` as a dummy/unreachable
transition since production-line simulation was out of its scope — the
real system must implement that transition via the FIFO logic in
[[json-persistence]] + SPEC §3.4.1, wired through a production controller
here).

## Testing pattern to replicate

Tests never touch real console I/O. Each controller test constructs the
controller with a real (or in-memory) repository and a fake View object
whose methods just record what was called, then asserts:
1. The repository ended up in the expected state.
2. The View was called with the expected data.

This is why the PoC has 26 tests with zero `input()`/`print()` invocations.
Follow the same shape: `test_<x>_model.py` for repository/model behavior,
`test_<x>_controller.py` for controller→model/view wiring, and one
`test_main_controller.py` verifying menu-choice dispatch.

## Windows console encoding gotcha

Korean text in console output can garble on Windows under the default
cp949 codepage. The PoC's fix (carry forward): run with

```powershell
chcp 65001
$env:PYTHONUTF8 = "1"
```

before `uv run python main.py`, or set `PYTHONUTF8=1` in the process
environment so it isn't a manual step every time.
