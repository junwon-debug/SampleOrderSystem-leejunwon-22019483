# BUGFIX 계획: 재고 중복 배정(CONFIRMED 이중 예약) 근본 수정

- 브랜치: `fix/cascade-confirm-stock-double-count` (master에서 분기, 로드맵 정규 Phase 아님)
- 관련 이슈: 출고([6]) 처리 시 `ValueError: Stock cannot go below zero` 발생
- 범위: 최초에는 `ProductionLineService._cascade_confirm`의 이중 배정 버그(§1~§5)만
  다뤘으나, 유저 피드백에 따라 "CONFIRMED는 먼저 들어온 주문들을 모두 출고하고도 남는
  실제(물리) 재고가 확보된 시점에만 전환되어야 한다"는 원칙을 승인 시점 로직
  (`ApprovalController`/`fifo_allocation.evaluate_allocation`)에도 전면 적용하는 것으로
  범위를 확장했다 (§6, 유저 승인됨 — "옵션 B").

## 1. 버그 재현/증상

`[6] 출고 처리` 메뉴에서 `CONFIRMED` 주문을 선택해 출고를 실행하면
`ReleaseController._process_order` → `SampleRepository.adjust_stock(sample_id, -quantity)`에서
재고가 음수가 되어 `ValueError`가 발생하며 앱이 죽는다.

## 2. 근본 원인

`src/sample_order_system/models/production_line_service.py`의
`ProductionLineService._cascade_confirm` (110~126행)이 생산 완료 유닛 1개가 반영될 때마다
호출되어, 같은 시료의 `PRODUCING` 주문들을 `approved_at` 순으로 순회하며 물리 재고
(`Sample.stock`)로 충당 가능한 만큼 `CONFIRMED`로 전환한다.

이때 `running_stock`의 시작값을 `Sample.stock`(물리 재고) 그대로 사용한다. 그러나
**이미 `CONFIRMED`(아직 미출고) 상태인 동일 시료의 다른 주문에 배정된 수량이 전혀
차감되지 않는다.** `Sample.stock`은 승인/확정(`CONFIRMED`) 시점에는 차감되지 않고 오직
출고(`RELEASE`) 시점에만 차감되기 때문에, 물리 재고는 "아직 출고 전인 CONFIRMED 주문들의
몫"까지 그대로 포함하고 있다. 이를 빼지 않고 `PRODUCING` 주문에 다시 배정하면, 동일한
물리 재고 단위가 두 개 이상의 주문(기존 CONFIRMED 주문 + 새로 cascade-confirm된 주문)에
중복으로 배정되고, 두 주문을 모두 출고하려는 시점에 재고가 음수가 되어 위 예외가 발생한다.

이는 docs/SPEC.md §3.4.1 마지막 항목과 어긋난다:

> 생산이 완료되어 재고가 증가할 때도 동일 원칙 적용: 특정 `PRODUCING` 주문이
> `CONFIRMED`로 전환되려면, 자신보다 먼저 접수된 모든 미출고 주문의 수요가 먼저
> 충족된 이후(그 초과분이 자신의 주문 수량만큼 재고에 쌓인 이후)여야 한다

"미출고 주문의 수요"에는 `CONFIRMED`(§3.4.1 정의상 "미출고 수요" = `CONFIRMED` 또는
`PRODUCING`)도 포함되어야 하는데, `_cascade_confirm`은 `PRODUCING` 주문끼리의 순서만
고려하고 이미 존재하는 `CONFIRMED` 주문의 선점분을 빠뜨리고 있다.

대조군인 `ApprovalController._process_order` (approval_controller.py 64~113행)는
승인 시점에 `preceding_unfulfilled_qty`를 계산하며 `CONFIRMED` **와** `PRODUCING` 상태를
모두 합산해 올바르게 처리하고 있다 (73~76행). `_cascade_confirm`만 이 원칙을 놓치고 있다.

## 3. 수정 방안

**변경 위치**: `src/sample_order_system/models/production_line_service.py`,
`ProductionLineService._cascade_confirm` (110~126행)

**방향**: 물리 재고에서 이미 `CONFIRMED`(동일 시료, 미출고)된 주문 수량의 합을 먼저
차감한 값을 `running_stock`의 시작값으로 사용한다. project-manager가 제시한 출발 코드안이
SPEC §3.4.1 및 approval_controller의 대조군 로직과 부합함을 확인했고, 그대로 채택한다:

```python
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
```

주의점:
- `all_orders = self.order_repo.list_all()`로 한 번만 조회해 `confirmed_reserved`와
  `producing_orders` 계산에 재사용한다 (기존 코드는 `producing_orders` 계산에서만
  `list_all()`을 호출했음 — 중복 조회 제거는 부수 효과일 뿐 필수는 아니나, 일관성을 위해 반영).
- `running_stock`이 음수가 될 수 있다 (이미 CONFIRMED된 예약분이 아직 물리 재고로
  다 채워지지 않은 과도기 상태). 이 경우 첫 `PRODUCING` 주문 비교에서 `running_stock >=
  order.quantity`가 자연히 거짓이 되어 루프가 즉시 `break`하므로 별도 방어 코드는
  필요 없다.
- FIFO 순서(§3.4.1, §3.6)는 `PRODUCING` 주문들의 `approved_at` 정렬로 그대로 유지된다.
  `CONFIRMED` 주문은 이미 전환이 끝난 상태이므로 재정렬 대상이 아니라 "선점된 총량"으로만
  취급한다.

## 4. 작성할 실패 테스트 (RED)

파일: `tests/test_production_line_service.py` (기존 파일에 케이스 추가)

1. `test_cascade_does_not_confirm_producing_order_when_stock_already_reserved_by_confirmed_order`
   - 시료 재고 0에서 시작. 주문 A(qty=2)를 미리 `CONFIRMED`로 만들어 둔다(다른 흐름을 통해
     이미 확정되었다고 가정 — 테스트에서는 `order_repo.transition_status(..., CONFIRMED)`로
     직접 세팅).
   - 주문 B(qty=2)는 `PRODUCING`, 생산 큐에 실생산량 2로 등록.
   - 서비스 `process()`를 호출해 유닛 2개가 완료되어 물리 재고가 2가 되게 한다.
   - 기대: B는 여전히 `PRODUCING` (A의 예약분 2가 이미 재고 2를 다 점유하고 있으므로
     B에게 배정할 여유가 없음). 버그 상태에서는 이 테스트가 B가 `CONFIRMED`로 잘못
     전환되어 실패함 (RED 확인 포인트).

2. `test_cascade_confirms_producing_order_once_stock_covers_both_confirmed_reservation_and_it`
   - 위와 동일하게 A(qty=2, 이미 CONFIRMED)를 둔 상태에서, B(qty=2, PRODUCING) 큐에
     실생산량 4로 등록(또는 두 번의 process 호출로 재고를 4까지 늘림).
   - 기대: 재고가 4가 된 시점에 A 예약분 2를 제외한 잔여 2가 B의 수요(2)를 충당하므로
     B가 `CONFIRMED`로 전환됨.

3. `test_cascade_reserves_confirmed_orders_of_other_samples_are_ignored`
   - 기존 `test_cascade_only_considers_same_sample_orders`와 유사하게, 다른 시료(S-002)의
     `CONFIRMED` 주문이 S-001의 `_cascade_confirm` 계산에 영향을 주지 않음을 확인
     (시료별로 `confirmed_reserved` 필터링이 올바른지 검증).

4. (회귀 확인, 기존 테스트) `test_cascade_confirms_single_producing_order_when_stock_covers_it_after_one_unit`,
   `test_cascade_confirms_multiple_producing_orders_in_approved_at_order_when_stock_covers_all`,
   `test_cascade_stops_at_first_producing_order_whose_demand_not_yet_covered_no_skip_ahead`,
   `test_cascade_only_considers_same_sample_orders`, `test_cascade_runs_after_every_single_unit_not_only_after_entry_completion`
   — 수정 후에도 그대로 통과해야 한다 (해당 시나리오들은 사전 `CONFIRMED` 주문이 없으므로
   `confirmed_reserved == 0`이 되어 동작 변화가 없어야 함). 새 코드 작성 후 반드시 재실행해
   회귀 여부를 확인한다.

## 5. 영향 범위 점검

- `ApprovalController._process_order` (승인 시점 로직): `preceding_unfulfilled_qty`에
  `CONFIRMED` + `PRODUCING`을 모두 합산하고 있어(73~76행) `_cascade_confirm`과 같은
  "선행 미출고 수요 누락" 버그는 없다. 다만 §6에서 다루는 **범위 확장 대상**(미래 생산량을
  근거로 한 즉시 CONFIRMED 판단)이 이 컨트롤러에도 영향을 준다.
- `fifo_allocation.evaluate_allocation`: 순수 함수로 호출자가 넘긴 값을 그대로 계산할 뿐이며
  이중 배정 버그(선행 미출고 수요 누락)는 없다. §6의 재설계 대상 함수다.
- `ReleaseController._process_order`: `adjust_stock`의 예외 발생은 증상이지 원인이 아니므로
  이 파일은 변경하지 않는다 (근본 원인은 `_cascade_confirm`/`evaluate_allocation`에서 잘못된
  데이터가 만들어지는 것).
- 저장소 전체에서 "물리 재고에서 CONFIRMED 예약분을 차감"해야 하는 유사 계산 패턴을
  검색한 결과(`preceding_unfulfilled`, `CONFIRMED` 상태 필터링 등), `production_line_service.py`
  와 `fifo_allocation.py`(§6) 외 다른 위치에서 동일 이중 배정 버그는 발견되지 않았다.
- `dummydata/generator.py` 등 더미 데이터 생성기는 상태 전이 로직을 직접 재현하지 않으므로
  영향 없음.

## 6. 범위 확장 (유저 결정: 옵션 B 채택) — 승인 시점 즉시 CONFIRMED 판단 재설계

유저 결정: "먼저 들어온 주문들을 모두 출고시키고도 남는 실제 가용 재고가 확보된 시점에만
CONFIRMED" 원칙을 `_cascade_confirm`(§3, 변경 없음)뿐 아니라 승인 시점의 즉시 CONFIRMED
판단(`ApprovalController` → `fifo_allocation.evaluate_allocation`)에도 전면 적용한다.

### 6.1 새 원칙 정의

- **즉시 CONFIRMED 판단**은 오직 **물리적으로 지금 존재하는 재고**만으로 이루어진다:
  `현재 물리 재고 − 선행 미출고 수요(CONFIRMED + PRODUCING 합) ≥ 신규 주문 수량`일 때만
  즉시 `CONFIRMED`. 아직 완료되지 않은 생산 큐의 미래 예정 생산량(`queued_production_qty`)은
  이 판단에서 **제외**한다.
- 위 조건을 만족하지 못하면 신규 주문은 `PRODUCING`으로 전환된다. 이때:
  - **이미 큐에 예정된(다른 주문의) 미래 생산량**까지 합쳐서 전체 수요(선행 미출고 수요 +
    신규 주문 수량)를 충당할 수 있다면, **새로 생산 큐에 등록할 필요가 없다** (`shortage_qty
    = 0`, `actual_production_qty = 0`). 이 주문은 `PRODUCING` 상태로 대기하다가, 기존에
    큐잉된 생산이 유닛 단위로 완료될 때마다 `_cascade_confirm`(§3에서 이미 수정됨, CONFIRMED
    예약분을 올바르게 차감)에 의해 FIFO 순서로 자동 승격된다.
  - 그래도 부족하면(물리 재고 + 기존 큐 예정량으로도 전체 수요를 못 채우면), 그 부족분만큼만
    신규로 생산 큐에 등록한다 (기존 계산식 유지: `shortage = required - available`,
    `actual_production_qty = ceil(shortage / yield)`).
- 즉, "즉시 CONFIRMED 여부를 가르는 기준"과 "신규로 큐에 얼마나 추가 등록할지를 정하는 기준"을
  분리한다. 전자는 물리 재고만, 후자는 기존과 동일하게 물리 재고 + 기존 큐 예정량을 사용한다.
  이렇게 하면 "먼저 들어온 주문들을 모두 출고하고도 남는 재고가 확보된 시점에만 CONFIRMED"
  원칙을 지키면서도, 이미 계획된 생산을 중복으로 다시 큐에 쌓는 낭비도 막을 수 있다.

### 6.2 `docs/SPEC.md` §3.4.1 문구 개정

**변경 위치**: `docs/SPEC.md` §3.4.1 "재고 배분 원칙 (FIFO 예약)"

**현재 문구**:
```
- **가용 재고** = 현재 재고 + 생산 큐에 있는 해당 시료의 모든 예정 생산량(실 생산량 합)
- **선행 미출고 수요** = 자신보다 먼저 승인된, 아직 RELEASE되지 않은(즉 CONFIRMED 또는 PRODUCING 상태인) 동일 시료 주문 수량의 합
- 신규 주문 승인 시 필요 수량 = 선행 미출고 수요 + 신규 주문 수량
- **가용 재고 ≥ 필요 수량** → 신규 주문은 즉시 CONFIRMED
- **가용 재고 < 필요 수량** → 부족분(= 필요 수량 − 가용 재고)만큼 생산 큐에 신규 등록, 신규 주문은 PRODUCING
```

**개정 방향** (문구 초안, implementer가 docs 커밋 시 다듬을 수 있음):
```
- **선행 미출고 수요** = 자신보다 먼저 승인된, 아직 RELEASE되지 않은(즉 CONFIRMED 또는 PRODUCING 상태인) 동일 시료 주문 수량의 합
- **즉시 확정 가능 재고** = 현재 물리 재고 − 선행 미출고 수요 (미래 생산 큐 예정량은 포함하지 않는다)
- **즉시 확정 가능 재고 ≥ 신규 주문 수량** → 신규 주문은 즉시 CONFIRMED
  (먼저 들어온 모든 미출고 주문을 출고하고도 신규 주문을 출고할 수 있는 물리 재고가 실제로
  존재해야만 CONFIRMED로 전환한다. 아직 완료되지 않은 미래 생산량에 의존해 CONFIRMED로
  전환하지 않는다.)
- **즉시 확정 가능 재고 < 신규 주문 수량** → 신규 주문은 PRODUCING으로 전환한다. 이때:
  - **가용 재고** = 현재 재고 + 생산 큐에 있는 해당 시료의 모든 예정 생산량(실 생산량 합)
  - **필요 수량** = 선행 미출고 수요 + 신규 주문 수량
  - 가용 재고 ≥ 필요 수량이면 기존 큐 예정량만으로 향후 충당 가능하므로 신규 생산 큐 등록
    없이 PRODUCING 상태로 대기한다 (생산 완료 시 §3.4.1 후단의 cascade 원칙에 따라 자동으로
    CONFIRMED 전환됨)
  - 가용 재고 < 필요 수량이면 부족분(= 필요 수량 − 가용 재고)만큼 생산 큐에 신규 등록한다
```

(§3.4.1의 마지막 문단 "생산이 완료되어 재고가 증가할 때도 동일 원칙 적용 ..." 은 `_cascade_confirm`
의 동작을 그대로 기술하므로 변경하지 않는다.)

### 6.3 `fifo_allocation.evaluate_allocation` 재구현

**변경 위치**: `src/sample_order_system/models/fifo_allocation.py`

```python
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
        # order waits in PRODUCING and gets cascade-confirmed (§3.4.1 후단,
        # ProductionLineService._cascade_confirm) as existing queued units
        # complete.
        return AllocationResult(OrderStatus.PRODUCING, 0, 0, 0.0)

    shortage = required - available
    actual_production_qty = math.ceil(shortage / yield_)
    return AllocationResult(
        OrderStatus.PRODUCING,
        shortage,
        actual_production_qty,
        avg_production_time_min * actual_production_qty,
    )
```

`immediately_confirmable_stock`이 음수가 될 수 있으나(선행 미출고 수요가 물리 재고를 이미
초과한 상태), `order_quantity`(항상 양수)보다 작으므로 비교는 자연히 거짓이 되어 별도 방어
코드가 필요 없다.

### 6.4 `ApprovalController` 변경 — 실 생산량 0일 때 큐 등록 생략

**변경 위치**: `src/sample_order_system/controllers/approval_controller.py`, `_process_order`
(현재 100~107행)

현재 코드는 `result.new_status == OrderStatus.PRODUCING`이면 무조건 `queue_repo.create(...)`를
호출한다. 6.1~6.3 변경 후에는 `PRODUCING`이지만 `actual_production_qty == 0`(신규 생산이
필요 없는 경우)인 결과가 생길 수 있다. 이 경우 큐 엔트리를 생성하면 안 된다 — 실 생산량 0인
큐 엔트리는 `ProductionLineService`가 처리할 때 `_start_entry`/`_complete_one_unit`이
왜곡된 방식으로 동작할 위험이 있다(예: 0개 생산인데 재고를 1 증가시키는 등의 부작용). 조건을
다음과 같이 변경한다:

```python
if result.actual_production_qty > 0:
    self.queue_repo.create(
        order_id=order.order_id,
        sample_id=order.sample_id,
        shortage_qty=result.shortage_qty,
        actual_production_qty=result.actual_production_qty,
    )
```

(`result.new_status == OrderStatus.PRODUCING`이면서 `actual_production_qty == 0`인 경우,
새 큐 엔트리 없이 주문만 `PRODUCING`으로 전환된다. 이 주문은 기존에 큐잉된 다른 주문의 생산이
진행되면서 `_cascade_confirm`이 호출될 때 자동으로 검토·승격된다.)

### 6.5 작성/수정할 실패 테스트 (RED)

**A. `tests/test_fifo_allocation.py` (순수 함수 단위 테스트)**

1. **수정**: `test_confirms_when_stock_plus_queued_production_covers_order` (25~38행) —
   현재는 `current_stock=5, queued_production_qty=5, order_quantity=10, preceding_unfulfilled_qty=0`
   일 때 `CONFIRMED`를 기대한다. 새 원칙에서는 `immediately_confirmable_stock = 5 - 0 = 5 < 10`
   이므로 `PRODUCING`이어야 하고, `available(10) >= required(10)`이므로 `shortage_qty=0`,
   `actual_production_qty=0`이어야 한다. 테스트명을 새 기대 동작을 드러내도록 변경 (예:
   `test_producing_with_no_new_queue_entry_when_stock_plus_queued_production_covers_order_but_physical_stock_alone_is_insufficient`)
   하고 단언을 갱신한다.
2. **신규**: `test_confirms_only_when_physical_stock_alone_minus_preceding_demand_covers_order`
   — `current_stock=10, preceding_unfulfilled_qty=0, order_quantity=10, queued_production_qty=0`
   → `CONFIRMED` (경계값, 기존 `test_confirms_at_exact_boundary_available_equals_required`와
   같은 값이지만 "물리 재고만으로" 충당됨을 명시적으로 강조하는 케이스로 유지/보강).
3. **신규**: `test_does_not_confirm_immediately_when_only_queued_production_not_yet_physical_stock_would_cover_order`
   — `current_stock=0, queued_production_qty=10, order_quantity=10, preceding_unfulfilled_qty=0`
   → 예전 같으면 `available=10>=10`이라 CONFIRMED였겠지만, 새 원칙에서는
   `immediately_confirmable_stock = 0 - 0 = 0 < 10`이므로 `PRODUCING`, `shortage_qty=0`,
   `actual_production_qty=0` 기대. (§6.1 원칙의 핵심 케이스를 가장 직접적으로 검증)
4. 기존 `test_confirms_when_current_stock_alone_covers_order`,
   `test_confirms_at_exact_boundary_available_equals_required`,
   `test_producing_when_shortage_remains_after_stock_and_queue`,
   `test_shortage_increases_with_preceding_unfulfilled_demand`,
   `test_actual_production_qty_uses_ceil_division_with_fractional_yield`,
   `test_actual_production_qty_no_rounding_needed_when_yield_is_one`,
   `test_estimated_minutes_equals_avg_time_times_actual_production_qty`,
   `test_raises_value_error_when_yield_is_zero_or_negative` — 모두 `queued_production_qty=0`
   이거나 물리 재고만으로 이미 결론이 나는 케이스이므로 새 원칙에서도 값 변경 없이 그대로
   통과해야 한다 (회귀 확인 필수).

**B. `tests/test_approval_controller.py` (컨트롤러 통합 테스트)**

5. **수정**: `test_approve_flow_treats_existing_queue_production_as_available_stock` (213~228행)
   — 새 기대값으로 변경: `order.status == OrderStatus.PRODUCING` (CONFIRMED 아님),
   `queue_repo.list_all()`은 여전히 길이 1(기존 `ORD-OLD` 엔트리만, 신규 엔트리 추가되지
   않음 — `actual_production_qty=0`이므로). 테스트명도 새 기대 동작을 드러내도록 조정
   (예: `test_approve_flow_defers_to_producing_without_new_queue_entry_when_only_queued_production_covers_order`).
6. **회귀 확인**: `test_approve_flow_queued_production_qty_uses_remaining_units_not_full_actual_production_qty`
   (231~250행) — 이 테스트는 `available(4) < required(5)`라서 새 원칙에서도 여전히
   `PRODUCING`이 기대값이므로 **단언 변경 없이 그대로 통과해야 한다** (회귀 확인). 다만 실제
   생산량 계산이 여전히 올바른지(신규 등록 여부/수량) 확인하는 보강 단언 추가를 고려한다:
   `shortage_qty == 1`, `actual_production_qty == 1`.
7. **신규**: `test_approve_flow_confirms_immediately_only_when_physical_stock_minus_preceding_demand_covers_order`
   — 물리 재고와 선행 미출고 수요만으로 판단이 갈리는 경계 케이스를 컨트롤러 레벨에서도 검증
   (예: 재고 10, 선행 CONFIRMED 주문 8, 신규 주문 2 → 물리 재고 기준 즉시 CONFIRMED
   (10-8=2>=2); 생산 큐에 남는 예정량이 있더라도 이 판단에 영향 주지 않음을 함께 확인).
8. 나머지 기존 테스트(`test_approve_flow_transitions_to_confirmed_when_stock_sufficient`,
   `test_approve_flow_transitions_to_producing_and_registers_queue_entry_when_shortage`,
   `test_approve_flow_accounts_for_preceding_confirmed_and_producing_orders_of_same_sample`,
   `test_approve_flow_shows_selection_error_when_yield_is_zero` 등)는 모두
   `queued_production_qty=0`인 시나리오이므로 값 변경 없이 회귀 통과해야 한다.

**C. `tests/test_production_line_service.py`**: §4의 3건 + 기존 회귀 5건 그대로 유지
(변경 없음 — `_cascade_confirm`은 이미 §3에서 확정됨).

## 7. 예상 변경 파일

- `docs/SPEC.md` (§3.4.1 문구 개정, §6.2)
- `src/sample_order_system/models/production_line_service.py` (`_cascade_confirm` 수정, §3 — 변경 없음, 이미 확정)
- `src/sample_order_system/models/fifo_allocation.py` (`evaluate_allocation` 재구현, §6.3)
- `src/sample_order_system/controllers/approval_controller.py` (`_process_order`의 큐 등록 조건 변경, §6.4)
- `tests/test_production_line_service.py` (신규 테스트 3건 추가, §4 — 변경 없음)
- `tests/test_fifo_allocation.py` (1건 수정 + 2건 신규, §6.5-A)
- `tests/test_approval_controller.py` (1건 수정 + 1건 신규, §6.5-B)

## 8. 커밋 구성

동일 브랜치(`fix/cascade-confirm-stock-double-count`)에서 진행하되, cascade 수정과 approval
로직 수정을 서로 다른 test/fix 커밋 쌍으로 분리하고, SPEC.md 개정은 별도 `docs:` 커밋으로
분리한다 (`docs/COMMIT_CONVENTION.md` §3, §4 준수). 제안 순서:

```
1. test: add failing tests for cascade-confirm stock double-counting
   (tests/test_production_line_service.py — §4의 3건)
2. fix: exclude already-confirmed order quantities from cascade-confirm stock check
   (src/.../production_line_service.py — §3)
3. docs: redefine immediate-CONFIRM rule in SPEC.md §3.4.1 to require physical
   stock rather than future queued production
   (docs/SPEC.md — §6.2)
4. test: add failing tests for physical-stock-only immediate confirmation rule
   (tests/test_fifo_allocation.py, tests/test_approval_controller.py — §6.5)
5. fix: require physical stock (not future queued production) for immediate
   order confirmation at approval time
   (src/.../fifo_allocation.py, src/.../approval_controller.py — §6.3, §6.4)
```

각 test 커밋은 반드시 구현 변경 전에 커밋되어 실패(RED)를 확인한 상태를 남기고, 곧바로 이어지는
fix 커밋에서 최소 구현으로 통과(GREEN)시킨다.

## 9. Open Questions

1. **§6.5-A-3의 케이스명과 이미 존재하는 `test_confirms_when_stock_plus_queued_production_covers_order`
   와의 관계**: 두 테스트가 사실상 같은 입력 조합(재고+큐 예정량 합이 요구량과 같음)을 다루게
   될 수 있으므로, implementer 단계에서 하나로 통합할지 별도로 유지할지는 실제 코드 작성 중
   판단해도 되는 사소한 사항으로 남겨둔다 (계획을 다시 승인받을 필요는 없다고 판단).
2. **`ProductionQueueRepository.create`에 `actual_production_qty <= 0`을 막는 가드가
   없음**: 이번 계획은 "호출하는 쪽(`ApprovalController`)에서 0이면 아예 호출하지 않는다"로
   방어한다. 저장소 레벨 가드(예: `actual_production_qty <= 0`이면 `ValueError`)까지 추가할지는
   이번 버그 수정 범위 밖으로 보고 제안하지 않는다 (필요하면 별도 개선 이슈로 제안 가능).
3. **커밋 타입**: `docs/COMMIT_CONVENTION.md`에 `fix`/`docs` 타입이 모두 정의되어 있음을
   확인했다 (§2 표, `fix: guard adjust_stock against negative resulting stock`,
   `docs: add README` 예시 존재). §8의 커밋 순서를 그대로 사용할 예정이다.
