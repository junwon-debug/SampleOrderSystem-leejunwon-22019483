# BUGFIX 계획: 더미데이터 생성기의 주문 상태가 재고/배분 규칙을 무시하는 문제

- 브랜치(예정): `fix/dummydata-status-ignores-stock-allocation`
- **분기 기준(브랜치 베이스, 유저 승인 확정)**: `fix/cascade-confirm-stock-double-count`
  (master 아님) — 근거는 §1 참조. 브랜치 생성은 project-manager가 수행한다
  (plan-manager는 브랜치를 만들지 않음).
- 로드맵 정규 Phase 아님 (버그 수정 계획, `docs/BUGFIX-*-PLAN.md` 네이밍 준수)
- **상태: 유저 승인 완료 (본 계획 문서는 확정본).** 브랜치 베이스, RNG 확률 상수의
  구현 중 조정 허용, 교차실행 일관성에 `existing_queue_entries` 반영 포함,
  `generate_production_queue_entries` 완전 제거, SKILL.md 갱신은 이번 범위 제외,
  승인 순서 근사는 범위 밖 유지 — 모두 유저 확인/승인됨 (§6 참조).

## 0. 문제 요약

`src/sample_order_system/dummydata/generator.py`의 `generate_orders`가 각 주문의
`status`를 `ORDER_STATUSES`/`ORDER_STATUS_WEIGHTS`에 대한 **완전히 독립적인 가중
랜덤 선택**으로 정하며, 해당 시료의 재고(`stock`)나 같은 시료의 다른 주문과 전혀
연동하지 않는다. 그 결과 실제 시스템에서는 절대 발생할 수 없는 조합이 더미 데이터로
만들어진다. 예:

- 재고 0인 시료에 수량 300짜리 `CONFIRMED` 주문이 존재
- 동일 시료에 대해 `CONFIRMED` 주문 수량의 합이 물리 재고를 초과
- `RELEASE` 주문이 있는데도 그 출고량이 재고에 전혀 반영되지 않음 (재고가 이미
  차감된 것처럼 보이지 않음)

`generate_production_queue_entries` 또한 모든 `PRODUCING` 주문에 대해
`shortage_qty = quantity`(주문 수량 전체)로 단순 설정하고 있어, 실제로는
"부족분 = 필요 수량 − 가용 재고"(SPEC.md §3.4.1)여야 할 값이 항상 과대 계산된다.

이 더미 데이터를 실제 시스템 화면(모니터링, 생산라인 조회, 출고 처리 등)에 로드하면
실제로는 도달 불가능한 화면 상태가 나타나 수동 테스트/데모의 신뢰성을 해친다.

## 1. 브랜치 베이스 결정 및 근거

**권장: `fix/cascade-confirm-stock-double-count` 위에서 분기한다.**

이유:

1. 이번 수정의 핵심은 "더미 주문 상태를 실제 SPEC.md §3.4.1 즉시-CONFIRM 규칙과
   일치하도록 시뮬레이션하는 것"이다. 그런데 §3.4.1의 **올바른** 정의("물리 재고 −
   선행 미출고 수요"만으로 즉시 CONFIRMED 여부 판단, 미래 생산 큐 예정량은 제외)와
   그 구현체인 `fifo_allocation.evaluate_allocation`은 **`master`에는 없고
   `fix/cascade-confirm-stock-double-count`에만 존재한다** (커밋 `02daa204`/`4ccec53`
   등, 아직 master에 병합되지 않음). `master`에는 구 버전 규칙("가용 재고 = 재고 +
   생산 큐 예정량"으로 즉시 CONFIRMED 판단하는 버그 있는 정의)이 남아 있다.
2. 이번 계획(§3)은 실제로 `evaluate_allocation`을 **그대로 재사용**하는 방향으로
   설계한다 (§3.3). `master`에서 분기하면 이미 한 번 고쳐진 배분 로직을 다시
   중복 구현하거나, 구 버전 버그 있는 규칙을 그대로 베낀 더미 데이터 시뮬레이션을
   작성했다가 나중에 `fix/cascade-confirm-stock-double-count`가 master에 병합될 때
   또다시 재작업/충돌해야 하는 위험이 크다.
3. 두 브랜치가 별도로 master에 병합될 경우, 순서와 무관하게 결국 두 수정 모두
   반영되어야 하며, 로직적으로도 이번 수정은 저 브랜치의 수정 결과에 **의존**한다
   (independent가 아니라 종속 관계). 따라서 두 브랜치를 순차 누적하는 것이 자연스럽다.
4. 반대로 만약 더미데이터 생성기가 §3.4.1 시뮬레이션을 자체적으로 단순화해서
   재구현하고 `evaluate_allocation`을 전혀 import하지 않는 방향을 택한다면 이론상
   `master` 기준도 가능은 하다. 그러나 그 경우 "실제 배분 로직"과 "더미데이터용
   재현 로직" 두 벌을 만들게 되어 향후 SPEC.md §3.4.1이 다시 바뀔 때 두 곳을 각각
   고쳐야 하는 유지보수 부담이 생긴다. §3.3에서 서술하듯 이번 계획은 재사용을
   택했으므로, 이 대안은 채택하지 않는다.

결론: `fix/dummydata-status-ignores-stock-allocation`은
`fix/cascade-confirm-stock-double-count` 위에서 분기한다.

## 2. 구현 범위

**포함**

- `generate_orders`: 시료별로 주문을 순차 시뮬레이션하여, 재고/선행 미출고 수요를
  반영한 실제로 도달 가능한 상태(`RESERVED`/`REJECTED`/`PRODUCING`/`CONFIRMED`/
  `RELEASE`)만 부여하도록 재작성
- `generate_production_queue_entries`(또는 이를 대체하는 새 설계): `PRODUCING`
  주문의 `shortage_qty`/`actual_production_qty`를 SPEC.md §3.4.1/§3.6 계산식에 맞게
  산출 (원시 `quantity`를 그대로 쓰지 않음)
- `Sample.stock` 값이 "이미 출고된(RELEASE) 주문들의 수량이 차감된 이후"의 값으로
  일관되게 생성되도록 조정 (§3.2 참조 — 필요 시 `generate_samples`가 만든 초기
  재고값을 `generate_orders`가 후처리)
- 같은 배치(동일 CLI 1회 실행) 내에서 새로 생성되는 시료+주문+생산큐 항목 간의
  일관성 보장
- 기존에 파일에 저장되어 있던(이번 실행 이전에 생성된) 시료를 새 주문이 참조하는
  경우, 그 시료에 대한 기존 주문(`existing_orders`)의 `CONFIRMED`/`PRODUCING`
  수량을 "선행 미출고 수요"의 초기값으로 반영 (완전한 재시뮬레이션은 아니지만,
  이미 함수 인자로 들어오는 `existing_orders`를 활용해 최소한의 교차-실행 일관성
  확보 시도)
- **(유저 승인, 범위 확장 확정)** 기존에 디스크에 저장되어 있던 생산 큐 항목
  (`production_queue.json`, `existing_queue_entries`)의 시료별 예정 생산량
  (`actual_production_qty` 합)도 `queued_production_qty`의 초기값에 반영한다.
  이를 위해 `generate_orders`(또는 관련 함수)가 `existing_queue_entries`를
  새 파라미터로 받도록 시그니처를 확장하고, `cli.py`도 `queue_store.load()`
  결과를 이 파라미터로 전달하도록 수정한다 (§3.2, §3.4 참조).
- `rng`(`random.Random`) 하나로 완전히 결정론적으로 재현되는 특성 유지
  (`--seed` 동일 → 동일 출력)
- 관련 테스트 전면 재작성 (`tests/test_dummy_data_generator.py`,
  `tests/test_dummy_data_cli.py`)

**제외**

- 실제 시스템의 시간 기반 생산 진행(`ProductionLineService.process` 틱 단위 진행)을
  더미데이터에 그대로 재현하는 것 (더미데이터는 여전히 "스냅샷" 성격 — 큐 항목은
  전부 `WAITING` 상태로만 생성되는 기존 관행 유지, 이는 변경하지 않음)
- `docs/SPEC.md` 문구 변경 (이번 버그는 SPEC 자체가 아니라 더미데이터 생성기 구현의
  SPEC 미준수 문제이므로 SPEC.md는 수정하지 않는다)
- `.claude/skills/dummy-data-generator/SKILL.md` 갱신 (**유저 확인, 이번 범위에서
  제외 확정** — 별도 후속 작업으로 분리, §6 참조)
- 시료별 "등장 순서 = 승인 순서" 근사의 재설계 (**유저 확인, 범위 밖으로 유지
  확정** — 기존 단순화 수준 그대로 허용, §6 참조)

## 3. 수정 방안

### 3.1 핵심 설계 결정: 상태를 "독립적으로 뽑지 않고 시뮬레이션으로 도출"

기존: `status = rng.choices(ORDER_STATUSES, weights=ORDER_STATUS_WEIGHTS)[0]` —
5개 상태를 동등한 층위로 취급.

변경: 실제 시스템에는 "승인 담당자가 CONFIRMED와 PRODUCING을 직접 선택"하는
개념이 없다 — 승인 시점에 재고/선행 수요에 따라 시스템이 자동으로 둘 중 하나를
결정한다 (§3.4.1). 이를 반영해 2단계로 나눈다.

**1단계 (의도 결정, rng 가중치 사용)**: 각 주문에 대해 다음 중 하나를 뽑는다.

```
INTENT_RESERVED_ONLY : 0.25   (그대로 RESERVED 유지)
INTENT_REJECTED       : 0.05   (REJECTED)
INTENT_APPROVE        : 0.70   (=기존 PRODUCING 0.25 + CONFIRMED 0.20 + RELEASE 0.25)
```

**2단계 (실제 배분 판단, `evaluate_allocation` 재사용)**: `INTENT_APPROVE`로 뽑힌
주문에 대해서만 시료별 누적 상태(아래 §3.2)를 이용해
`fifo_allocation.evaluate_allocation(...)`을 호출, 실제 `CONFIRMED`/`PRODUCING`
여부와 `shortage_qty`/`actual_production_qty`를 얻는다. 이 결과가 그 주문의 실제
상태가 되며, rng가 "CONFIRMED를 의도"했더라도 재고가 부족하면 실제로는
`PRODUCING`이 된다 (반대도 가능성 없음 — 재고가 넉넉하면 항상 CONFIRMED).

**3단계 (출고 의도, rng 가중치 사용, CONFIRMED로 판정된 주문에 한해)**: 2단계
결과가 `CONFIRMED`인 주문에 대해서만, 별도의 가중 동전을 던져 `RELEASE`로
추가 전환할지 결정한다. 확률은 기존 분포(RELEASE 25% : CONFIRMED로 남는 비율 20%)의
비율을 최대한 보존하도록 `p_release_given_confirmed ≈ 25/(25+20) ≈ 0.556`으로
잡는다 (정확한 상수는 구현 단계에서 실측 분포를 보고 미세 조정 가능 — §6 Open
Question 1).

`PRODUCING`으로 판정된 주문은 RELEASE 후보가 되지 않는다 (아직 출고 대상이 아님).

이 설계의 장점: 뽑히는 상태가 항상 실제 시스템이 도달 가능한 상태와 일치하고,
`evaluate_allocation`을 그대로 재사용하므로 로직 중복이 없다.

### 3.2 시료별 순차 시뮬레이션 상태

`generate_orders`는 시료별로 다음 누적 변수를 유지하며 주문을 순서대로(같은 시료를
참조하는 주문이 여러 개면 그 등장 순서를 승인 순서로 간주) 처리한다.

- `current_stock`: 해당 시료의 "현재 물리 재고" 작업 변수. 초기값은
  `generate_samples`가 만든 랜덤 `stock` 값(신규 시료) 또는 로드된 기존 시료의
  `stock` 값(기존 시료)
- `preceding_unfulfilled_qty`: 지금까지 이 시료에 대해 `CONFIRMED`
  (아직 미출고) 또는 `PRODUCING`으로 확정된 수량의 합. 초기값은 신규 시료면 0,
  기존 시료면 `existing_orders` 중 해당 시료의 `CONFIRMED`+`PRODUCING` 수량 합
- `queued_production_qty`: 해당 시료의 생산 큐 예정 수량(실 생산량 기준) 합.
  **초기값은 `existing_queue_entries` 중 해당 `sample_id`를 가진 항목들의
  `actual_production_qty` 합** (유저 승인, §2 범위 확장 확정 — 디스크에 이미
  존재하는 생산 큐도 "가용 재고" 계산에 반영해 교차-실행 일관성을 강화한다).
  이후 이번 배치에서 신규로 큐에 등록되는 수량만큼 계속 누적한다.

각 주문 처리 순서 (§3.1의 2단계):

```
result = evaluate_allocation(
    order_quantity=quantity,
    current_stock=current_stock,
    queued_production_qty=queued_production_qty,
    preceding_unfulfilled_qty=preceding_unfulfilled_qty,
    yield_=sample["yield"],
    avg_production_time_min=sample["avg_production_time_min"],
)
```

- `result.new_status == CONFIRMED`: `preceding_unfulfilled_qty`는 변경하지 않음
  (이미 물리 재고로 충당되어 나중 주문에 영향 주는 "미출고 수요"가 아니라, 정확히는
  §3.4.1 정의상 CONFIRMED도 "미출고 수요"에 포함되므로 **`preceding_unfulfilled_qty
  += quantity`로 반영**해야 다음 주문의 계산이 올바르다. — 이하 3단계(RELEASE 승격)
  에서 그만큼 다시 빼준다.
- `result.new_status == PRODUCING`: `preceding_unfulfilled_qty += quantity`,
  `queued_production_qty += result.actual_production_qty` (0일 수 있음 — 이미
  큐잉된 예정량만으로 충당 가능한 경우, §6.4 판례와 동일하게 신규 큐 항목을 만들지
  않음)

3단계(RELEASE 승격, CONFIRMED 판정된 주문에 한해 동전 던지기로 결정):

- 승격 시: `current_stock -= quantity` (출고 시점에 물리 재고 차감, SPEC.md §3.7),
  `preceding_unfulfilled_qty -= quantity` (더 이상 미출고 수요가 아니므로 제거),
  `approved_at`/`released_at` 채움
- 승격하지 않을 시(그대로 CONFIRMED 유지): `approved_at`만 채움,
  `preceding_unfulfilled_qty`는 그대로 유지(위에서 이미 더했음)

시뮬레이션이 끝난 뒤, 해당 시료의 최종 `current_stock`을 `sample["stock"]`에
반영한다 (원본 dict를 in-place mutate — `generate_samples`가 만든 dict와
`generate_orders`에 전달되는 `samples_pool`의 dict가 동일 객체 참조이므로, 이는
`cli.py`가 이미 하고 있는 `samples_pool = all_samples if all_samples else
new_samples` 및 `all_samples = existing_samples + new_samples` 패턴과 자연스럽게
맞물린다). **이 dict 변형은 이번 실행에서 실제로 주문이 참조한 시료에 한해서만
일어나야 하며, 아무 주문도 참조하지 않은 시료(신규/기존 모두)는 건드리지 않는다.**

### 3.3 `evaluate_allocation` 재사용 여부: 재사용 채택

지시사항 §3에서 재사용이 어려우면 단순화된 자체 시뮬레이션도 허용한다고 했으나,
`fifo_allocation.evaluate_allocation`은 이미 순수 함수(파일 I/O 없음, 스칼라
입력/`AllocationResult` dataclass 출력)이고 `.claude/skills/dummy-data-generator/
SKILL.md`가 요구하는 "메모리 내 list/dict 조작만" 제약과도 충돌하지 않는다.
따라서 재사용을 채택한다 — 이유는 §1과 동일 (로직 중복 방지, SPEC.md §3.4.1이
바뀔 때 한 곳만 고치면 되도록).

`dummydata/generator.py`에 다음 import를 추가한다:

```python
from sample_order_system.models.fifo_allocation import evaluate_allocation
```

### 3.4 `generate_production_queue_entries` 처리

기존처럼 "완성된 주문 목록을 받아 다시 훑으며 큐 항목을 만드는" 2단계 구조를
유지하되, `shortage_qty`/`actual_production_qty`를 다시 계산하지 않고 **`generate_
orders`가 시뮬레이션 중 이미 계산해 둔 값을 그대로 사용**한다. 이를 위해
`generate_orders`의 반환 형태를 변경한다:

```python
def generate_orders(
    count: int,
    samples_pool: list[dict],
    existing_orders: list[dict],
    existing_queue_entries: list[dict],
    rng,
    today: date,
) -> tuple[list[dict], list[dict]]:
    """Returns (orders, queue_entries)."""
```

(유저 승인에 따라 `existing_queue_entries: list[dict]` 파라미터를 추가했다 — §2
범위 확장 확정. 각 항목은 `sample_id`/`actual_production_qty` 키를 포함하는
기존 `production_queue.json` 레코드 형태이며, §3.2의 `queued_production_qty`
초기값 계산에만 사용된다.)

`queue_entries`는 `actual_production_qty > 0`인 `PRODUCING` 주문에 대해서만
생성된다 (실 생산량이 0인 경우 신규 큐 등록 없음 — `ApprovalController`의
`if result.actual_production_qty > 0` 가드와 동일 원칙,
`docs/BUGFIX-cascade-confirm-stock-double-count-PLAN.md` §6.4 참조).

`generate_production_queue_entries`는 이 변경 이후 더 이상 별도로 존재할 이유가
없으므로 **제거하고 로직을 `generate_orders`에 통합한다 (유저 승인, 하위호환
래퍼 불필요 확정 — §6 참조)**.

`cli.py`도 함께 변경한다 (`existing_queue_entries` 전달 포함):

```python
existing_queue_entries = queue_store.load()
...
new_orders, new_queue_entries = generate_orders(
    args.orders, samples_pool, existing_orders, existing_queue_entries, rng, date.today()
)
```

### 3.5 재현성(reproducibility) 보존

- 모든 랜덤 결정(시료 선택, 수량, 1단계 intent, 3단계 release 동전 던지기)은 여전히
  전달받은 단일 `rng` 인스턴스에서만 뽑는다. `evaluate_allocation` 호출 자체는
  랜덤성이 없는 순수 계산이므로 재현성에 영향 없음.
- 시료별 "등장 순서"는 현재와 동일하게 `orders` 리스트를 생성하는 메인 루프의
  순서(= 이번 실행에서 `rng.choice(samples_pool)`로 뽑히는 순서)를 그대로 승인
  순서로 간주한다. 시료별 재고 시뮬레이션을 위해 내부적으로 시료ID → 누적상태
  딕셔너리를 유지하며 처리하되, 최종 `orders` 리스트의 순서/개수는 지금과 동일하게
  유지한다 (기존 `test_generates_requested_count`, `test_order_id_format_and_
  continuation` 등 순서 의존 테스트와의 호환을 최대한 보존).

## 4. 작성/수정할 테스트 (RED)

### 4.1 `tests/test_dummy_data_generator.py` (대폭 재작성)

기존 `TestGenerateOrders`/`TestGenerateProductionQueueEntries`/
`TestSeedReproducibility`의 다수 케이스가 튜플 반환 및 새 로직에 맞춰 **수정
필요**. 신규/변경 테스트 목록:

1. `test_generate_orders_returns_tuple_of_orders_and_queue_entries` — 반환 타입이
   `(list, list)`인지 확인 (신규, 시그니처 변경 확인용)
2. `test_confirmed_orders_quantity_sum_never_exceeds_sample_physical_stock` —
   신규 샘플+대량 주문(예: 50건) 생성 후, 시료별로 미출고(`CONFIRMED`, 아직
   `RELEASE` 아님) 주문 수량 합이 그 시료의 최종 `stock`을 초과하지 않음을 검증
   (요구사항 2 핵심 불변식)
3. `test_producing_order_shortage_reflects_actual_shortfall_not_raw_quantity` —
   결정론적 시나리오(단일 시료, `stock`을 낮게 고정하기 위해 작은 seed/직접 dict
   구성, 큰 수량의 주문 하나) 구성 후, 해당 주문이 `PRODUCING`으로 떨어지면
   `shortage_qty < quantity`(전량이 아님)이고 §3.6 계산식
   (`actual_production_qty == ceil(shortage_qty / yield)`)과 일치함을 검증
4. `test_zero_stock_new_sample_never_produces_immediately_confirmed_order` —
   신규 시료의 초기 `stock == 0`을 강제한 상태에서 생성된 주문 중 그 시료의
   `CONFIRMED` 주문이 하나도 없음을 검증 (선행 수요 없이 재고 0에서 즉시 확정은
   불가능 — §3.4.1)
5. `test_release_order_quantity_is_deducted_from_final_sample_stock` — 시료 하나의
   초기 랜덤 stock을 기록해 두고, 생성된 `RELEASE` 주문들의 수량 합을 뺀 값이
   (그 사이 생산으로 증가한 재고가 없는, 즉 `PRODUCING`이 없는 단순 케이스로
   구성) 최종 `sample["stock"]`과 일치하는지 검증 (요구사항 2 세번째 불변식)
6. `test_queue_entry_not_created_when_actual_production_qty_is_zero` — 기존 큐
   예정량만으로 충당 가능해 `actual_production_qty == 0`인 `PRODUCING` 주문에
   대해서는 큐 항목이 생성되지 않음을 검증 (결정론적 시나리오로 구성)
7. `test_generate_orders_folds_in_existing_confirmed_and_producing_orders_of_same_sample`
   — `existing_orders`에 이미 같은 시료의 `CONFIRMED`/`PRODUCING` 주문이 있는
   상태에서 신규 주문을 생성하면, 그 선행 수요를 고려해 신규 주문의 즉시-CONFIRMED
   가능 여부가 달라짐을 검증 (교차 실행 일관성)
7-1. `test_generate_orders_folds_in_existing_queue_entries_available_stock_of_same_sample`
   (신규, 유저 승인 범위 확장 반영) — `existing_queue_entries`에 이미 같은 시료의
   예정 생산량(`actual_production_qty`)이 있는 상태에서, 그 예정량이
   `queued_production_qty` 초기값에 반영되어 신규 주문의 PRODUCING 판정 시
   "신규로 큐에 추가 등록해야 하는 수량"이 그만큼 줄어듦을 결정론적 시나리오로
   검증 (예: 기존 큐 예정량만으로 충분해 `actual_production_qty == 0`이 되는
   경우와, 기존 큐 예정량을 반영하지 않으면 잘못 계산될 값과의 대비)
8. `test_generate_orders_does_not_mutate_stock_of_unrelated_samples` — 이번 배치의
   어떤 주문도 참조하지 않는 시료(신규/기존)의 `stock`이 호출 전후 변하지 않음을
   검증
9. `test_same_seed_produces_identical_orders_and_queue_entries` (기존
   `TestSeedReproducibility` 확장) — orders/queue_entries 튜플 전체가 동일 seed에서
   바이트 단위로 동일함을 검증
10. 기존 회귀 유지가 필요한 케이스(수정하여 유지): `test_generates_requested_count`,
    `test_quantity_in_range_and_status_is_one_of_five_values`,
    `test_sample_id_chosen_only_from_samples_pool`,
    `test_order_id_format_and_continuation`,
    `test_empty_samples_pool_returns_empty_list`,
    `test_generated_order_dict_deserializes_via_order_from_dict`,
    `test_confirmed_order_has_approved_at_set`,
    `test_release_order_has_approved_at_and_released_at_set` — 모두 튜플 반환에
    맞춰 언패킹 부분만 수정, 단언 내용은 대부분 유지 (일부는 표본 크기를 늘려
    "적어도 하나는 CONFIRMED/RELEASE"라는 sanity 조건이 새 확률 모델에서도
    현실적으로 만족되는지 확인 필요 — 실패 시 표본 크기 또는 §3.1 상수 조정)
11. `TestGenerateProductionQueueEntries` 클래스는 제거하고 그 안의 케이스들
    (WAITING 상태 확인, non-producing 주문 제외 확인, order_id/sample_id 일치
    확인)을 `generate_orders`가 반환하는 `queue_entries`에 대한 검증으로 이전

### 4.2 `tests/test_dummy_data_cli.py`

- 기존 `test_producing_orders_get_matching_production_queue_entries`,
  `test_generated_orders_json_loads_via_real_order_repository_without_error` 등은
  큰 변경 없이 통과해야 함 (회귀 확인)
- 신규: `test_end_to_end_generated_data_satisfies_confirmed_stock_invariant` —
  `main([...])` 실행 후 `SampleRepository`/`OrderRepository`로 실제로 로드해
  시료별 미출고 CONFIRMED 합 ≤ 재고 불변식을 CLI 레벨에서도 검증 (요구사항 2에
  대한 종단 회귀 방어)
- `cli.py`가 `generate_orders`의 튜플 반환을 올바르게 처리하는지 확인하는 기존
  테스트들의 언패킹 관련 회귀 확인
- 신규: `test_running_twice_reuses_existing_production_queue_entries_for_consistency`
  — 1차 실행으로 특정 시료에 `production_queue.json` 예정 생산량을 만든 뒤, 2차
  실행에서 `main()`이 `queue_store.load()` 결과를 `generate_orders`에
  `existing_queue_entries`로 전달하는지(및 그 결과 새로 생성되는 주문의 상태가
  기존 큐 예정량을 반영해 계산되는지) CLI 레벨에서 검증

## 5. 예상 변경 파일

- `src/sample_order_system/dummydata/generator.py` (핵심 재작성:
  `generate_orders` 시그니처 변경(`existing_queue_entries` 파라미터 추가,
  `(orders, queue_entries)` 튜플 반환) 및 로직 변경, `generate_production_queue_entries`
  완전 제거 후 로직 통합, `evaluate_allocation` import)
- `src/sample_order_system/dummydata/cli.py` (`queue_store.load()` 결과를
  `generate_orders`에 `existing_queue_entries`로 전달, 튜플 반환 처리로 업데이트,
  `generate_production_queue_entries` 별도 호출 제거)
- `tests/test_dummy_data_generator.py` (대폭 재작성, §4.1)
- `tests/test_dummy_data_cli.py` (일부 수정 + 신규 케이스, §4.2)

**이번 범위에서 제외 (유저 확인 확정)**: `.claude/skills/dummy-data-generator/
SKILL.md` 갱신은 별도 후속 작업으로 분리한다 (§6 참조). 이번 커밋에는 포함하지
않는다.

## 6. Open Questions (유저 검토 결과 — 모두 결론 확정됨)

1. **[확정: 재승인 불필요, 구현 중 조정 허용]** 3단계 RELEASE 승격 확률 상수
   (`p_release_given_confirmed ≈ 0.556`) 및 1단계 intent 가중치
   (`0.25/0.05/0.70`)의 정확한 값: 기존 5-분포 비율을 최대한 보존하려는
   근사치이며, 실제 구현 중 대량 샘플(예: orders=50~100)로 실측했을 때 "각
   상태가 최소 1건 이상 나오는지"(sanity 테스트, §4.1-10) 등을 만족하도록 구현
   단계에서 implementer가 합리적으로 미세 조정할 수 있다 (재승인 불필요, 기존
   cascade-confirm 계획의 Open Question 1과 동일한 처리 방침 — 유저 확인).
2. **[확정: 포함, 범위 확장]** 교차 실행(cross-run) 일관성 범위: 당초 초안은
   `existing_orders`만 반영하고 `existing_queue_entries`(디스크에 이미 저장된
   생산 큐의 예정 생산량)는 제외했으나, **유저 결정에 따라 이번 범위에 포함**한다.
   `generate_orders`가 `existing_queue_entries`를 새 파라미터로 받아
   `queued_production_qty` 초기값에 반영하고, `cli.py`도 `queue_store.load()`
   결과를 전달하도록 시그니처/로직을 확장한다 (§2, §3.2, §3.4, §4.1-7-1, §4.2
   반영 완료).
3. **[확정: 완전 제거]** `generate_production_queue_entries`는 하위 호환용 얇은
   래퍼 없이 **완전히 제거**하고 로직을 `generate_orders`에 통합한다 (계획
   원안대로 확정 — 유저 확인).
4. **[확정: 이번 범위에서 제외]** `.claude/skills/dummy-data-generator/SKILL.md`
   갱신은 이번 버그 수정 커밋/PR에 포함하지 않고 **별도 후속 작업으로 분리**한다
   (§2 "제외", §5 반영 완료 — 유저 확인).
5. **[확정: 범위 밖 유지]** 시료별 "승인 순서" 근사(§3.5 "등장 순서 = 승인
   순서")는 기존 단순화 수준(모든 더미 주문이 동일 `created_at`을 갖는 기존
   관행)과 동일한 수준으로 **그대로 허용**하며, 이번 버그 수정 범위 밖으로 유지한다
   (유저 확인).

## 7. 커밋 구성 (제안)

```
1. test: add failing tests for stock-consistent dummy order status simulation
   (tests/test_dummy_data_generator.py, tests/test_dummy_data_cli.py)
2. fix: derive dummy order status/shortage from FIFO stock allocation instead
   of independent random choice
   (src/.../dummydata/generator.py, src/.../dummydata/cli.py)
```

(`.claude/skills/dummy-data-generator/SKILL.md` 갱신 커밋은 §2/§5/§6-4에서 확정한
대로 이번 범위에서 제외하고 별도 후속 작업으로 분리한다 — 이번 PR에는 포함하지
않는다.)

각 `test:` 커밋은 구현 변경 전에 커밋되어 실패(RED)를 확인한 상태를 남기고, 이어지는
`fix:` 커밋에서 최소 구현으로 통과(GREEN)시킨다 (`docs/COMMIT_CONVENTION.md` §3 준수).
