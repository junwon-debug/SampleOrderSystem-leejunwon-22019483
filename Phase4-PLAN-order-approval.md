# Phase 4 PLAN: 주문 승인/거절 (FIFO 재고 배분)

> 상태: **확정 (유저 승인 완료)**
> 관련 문서: `PLAN.md` §Phase 4 / `SPEC.md` §3.4, §3.4.1, §4.3, §5(규칙 3,5,6,9) / `SCREEN_SPEC.md` §4 /
> `COMMIT_CONVENTION.md`
> 브랜치: `phase-4-order-approval` (Phase 3 산출물 위에서 생성됨)
>
> 유저 답변 반영 이력: (1) 생산 큐 스키마는 최소 필드만 정의(기본안 채택, Phase 5가 진행상태/
> 진행률/예상완료시각을 확장), (2) 수율 0인 시료는 승인 단계에서 방어적 오류 처리만 하고 시료
> 등록 단계에는 제약을 추가하지 않음(기본안 채택), (3) 승인/거절 화면은 단일 플로우(1건 처리 후
> 메뉴 복귀, 기본안 채택), (4) **RESERVED 목록 페이지네이션은 실제로 구현한다**(초안의 기본안
> "미구현"과 다른 유저 확정 사항 — Phase 2 시료 목록과 동일한 패턴/컴포넌트를 재사용, 상세는
> §6-1a 참조).

## 1. Phase 목표

`RESERVED` 상태 주문 목록에서 특정 주문을 선택해 **승인** 또는 **거절** 처리하는 기능을 구현한다.
승인 시에는 SPEC.md §3.4.1의 FIFO 재고 배분 원칙에 따라 "가용 재고"와 "선행 미출고 수요"를 계산해
전량 충당 가능하면 `CONFIRMED`, 부족하면 부족분만큼 생산 큐에 등록하고 `PRODUCING`으로 자동
분기한다. `PRODUCING` 전이 이후에는 해당 주문을 거절할 수 없다(SPEC §5 규칙 9, 이미 Phase 1의
`TRANSITIONS` 테이블에 구조적으로 반영되어 있음).

## 2. 현재 상태 확인 (Phase 1~3 산출물)

- `models/order.py`: `OrderRepository`에 `list_by_status`, `transition_status`가 이미 구현되어
  있고, `TRANSITIONS` 테이블이 `RESERVED → {CONFIRMED, PRODUCING, REJECTED}`,
  `PRODUCING → {CONFIRMED}`만 허용하므로 "PRODUCING 이후 거절 불가" 규칙은 **리포지토리 계층에서
  이미 강제**되고 있다. 이번 Phase는 이 전이 허용 여부를 결정하는 "언제 CONFIRMED/PRODUCING으로
  갈지" 판단 로직(FIFO 배분)만 추가하면 된다.
- `models/sample.py`: `SampleRepository.get_by_id()`로 현재 재고 조회 가능. 재고 자체는 이번
  Phase에서 직접 증감시키지 않는다(SPEC §3.6에 따라 재고 증가는 Phase 5의 "생산 완료" 이벤트에서만
  발생 — Phase 4는 큐 등록만 담당).
- `controllers/approval_controller.py`, `views/approval_view.py`: 둘 다 스텁.
- `controllers/production_controller.py`: 스텁(`order_repo`만 받음, Phase 5에서 큐 저장소 의존성
  추가 예정 — 이번 Phase 범위 아님).
- 생산 큐(Production Queue Entry, SPEC §4.3) 모델/리포지토리는 **아직 전혀 존재하지 않음**
  (Phase 1 Open Question 1에서 "Phase 4/5에서 처음부터 설계"로 확정됨). 이번 Phase에서 최초로
  설계·구현한다 (§4 참조).
- `main.py`(`build_main_controller`)는 `ApprovalController(order_repo, ApprovalView())` 형태로
  배선되어 있음 → `sample_repo`, 신규 생산 큐 저장소 의존성 추가로 시그니처 변경 필요.
- 메인 메뉴 "생산라인 N건 대기" 요약은 Phase 1에서 임시로 `PRODUCING` 상태 주문 건수로 계산하도록
  확정되어 있음(Phase 1 Open Question 4) — 이번 Phase는 이 계산 방식을 변경하지 않는다(실제 큐
  항목 수 기준으로 바꾸는 것은 범위 밖으로 간주).

## 3. 구현 범위

### 포함
1. **생산 큐(Production Queue Entry) 최소 데이터 모델 + Repository 신설** (SPEC §4.3, §4-1 참조)
2. **FIFO 재고 배분 판단 로직** (SPEC §3.4.1) — 순수 함수로 분리, 단위 테스트로 충분히 검증
3. **승인/거절 통합 플로우** (SPEC §3.4, SCREEN_SPEC §4)
   - `RESERVED` 목록 표시(**페이지네이션 포함**, Phase 2 `SampleController`/`SampleView`의
     페이지네이션 패턴을 재사용 — §6-1a 참조) → 번호 선택 → 재고 확인 결과(부족분/실생산량/예상
     소요시간 안내, 부족한 경우에만) 표시 → `[Y] 승인 / [N] 주문 거절` 단일 프롬프트 → 처리 결과
     화면
   - 승인 확정 시: FIFO 판단 결과에 따라 `CONFIRMED` 또는(`PRODUCING` + 생산 큐 등록)
   - 거절 확정 시: `REJECTED`로 전이 (큐 등록 없음)
   - 목록 페이지네이션 자체는 반복 탐색이 가능하지만(다음 페이지 이동), 처리(승인/거절)는 번호를
    선택한 시점에 1건만 수행하고 곧바로 메인 메뉴로 복귀한다(반복 처리 루프 없음 — §6-1 참조)
4. `ApprovalController`/`ApprovalView` 스텁 제거 및 실제 구현으로 교체
5. `main.py` 배선 변경: `ApprovalController`가 `sample_repo`, `production_queue_repo`도 받도록 확장

### 제외 (Phase 4/5 경계 — §6 참조)
- 생산 큐의 FIFO **소비**(현재 처리 중 작업 진행, 진행률/완료 시각 계산, 생산 완료 시 재고 증가 및
  `PRODUCING → CONFIRMED` 순차 전환) — **Phase 5에서 구현**. 이번 Phase는 큐에 항목을 **등록**하는
  것까지만 담당한다.
- 생산라인 조회 화면(SCREEN_SPEC §6) 자체 — Phase 5
- 출고 처리(Phase 6), 모니터링(Phase 7) 등 다른 메뉴
- 이미 승인/거절된 주문의 취소·재처리 (SPEC에 명시된 요구사항 없음)
- 승인/거절 화면의 반복 루프(1건 처리 후 곧바로 메뉴 복귀하는 단일 플로우로 확정 — §6-1 참조).
  단, 목록 자체의 페이지네이션은 구현한다(아래 "포함" 2-1 및 §6-1a 참조 — 페이지네이션 내비게이션과
  "1건 처리 후 메뉴 복귀"는 서로 다른 개념이며 함께 쓰인다)

## 4. 생산 큐(Production Queue Entry) 데이터 모델 설계

### 4-1. 배치 위치 및 스키마

- 신규 파일 `src/sample_order_system/models/production_queue.py`: `ProductionQueueEntry` dataclass
  + `ProductionQueueRepository` (Sample/Order와 동일한 `JsonFileStore` 기반 CRUD 패턴)
- 신규 데이터 파일: `data/production_queue.json` (다른 JSON 파일과 동일하게 `.gitignore` 대상,
  `data/.gitkeep` 관례 유지)

| 필드 | JSON 키 | 타입 | 비고 |
|---|---|---|---|
| `order_id` | `order_id` | `str` | 대상 주문번호 참조. **주문 1건당 큐 항목 1건**(1:1) — SCREEN_SPEC §6 예시 표의 각 행이 서로 다른 주문번호에 대응하는 것과 일치 |
| `sample_id` | `sample_id` | `str` | 대상 시료 (가용 재고 계산 시 시료별 합산에 사용) |
| `shortage_qty` | `shortage_qty` | `int` | 부족분 (= 필요 수량 − 가용 재고, SPEC §3.4.1) |
| `actual_production_qty` | `actual_production_qty` | `int` | 실 생산량 = `ceil(shortage_qty / yield_)` |
| `enqueued_at` | `enqueued_at` | `str` (ISO 8601) | 큐 등록 일시. 정렬 근거로 직접 사용하지는 않음(§4-2) — 표시/디버깅용 |

- **FIFO 순서 결정 방식**: 큐 항목은 승인 처리가 일어나는 시점에 **JSON 리스트 끝에 append**되며,
  `ProductionQueueRepository.list_all()`은 저장 순서(append 순서) 그대로 반환한다. 이 프로젝트는
  단일 프로세스 콘솔 앱이고 승인은 한 번에 한 건씩 순차 처리되므로, "리스트 저장 순서 = 승인된
  순서 = 생산 큐 전역 FIFO 순서"가 그대로 성립한다. 별도의 승인 시각(`approved_at`) 필드를
  `Order`에 추가하거나 전역 시퀀스 카운터를 두는 등의 추가 스키마 변경은 필요하지 않다고 판단했다
  (Phase 3까지 확정된 `Order` 스키마를 이번 Phase에서 변경하지 않아도 됨).
- **진행 상태/진행률/예상 완료 시각 필드는 이번 Phase에 포함하지 않는다.** SPEC §4.3은 이 필드들을
  요구하지만, 그 값은 생산 라인이 실제로 큐를 소비하기 시작해야 의미가 생기는 값(Phase 5의 책임)
  이므로, Phase 4는 "등록"에 필요한 최소 필드만 우선 정의하고 Phase 5의 plan-manager가 스키마를
  확장(예: `status`, `progress`, `estimated_completion_at` 필드 추가)하도록 남겨둔다 — 유저
  확정 사항(§7 항목 1).

### 4-2. `ProductionQueueRepository` 인터페이스

```python
class ProductionQueueRepository:
    def __init__(self, store: JsonFileStore) -> None: ...
    def create(self, order_id: str, sample_id: str, shortage_qty: int,
               actual_production_qty: int, enqueued_at: str | None = None) -> ProductionQueueEntry: ...
    def list_all(self) -> list[ProductionQueueEntry]: ...  # append 순서 = FIFO 순서
    def list_by_sample(self, sample_id: str) -> list[ProductionQueueEntry]: ...
    def get_by_order_id(self, order_id: str) -> ProductionQueueEntry | None: ...
```

- `list_by_sample()`은 FIFO 배분 계산 시 "해당 시료의 모든 예정 생산량 합"을 구하는 데 사용.
- 삭제(`delete`)/소비 관련 메서드는 이번 Phase에서 정의하지 않는다 — Phase 5가 큐를 어떻게
  소비(제거/상태 변경)할지 결정할 때 함께 설계하는 편이 자연스럽다고 판단했기 때문(Phase 4는 "쌓기"만
  담당).

## 5. FIFO 재고 배분 알고리즘 설계 (SPEC §3.4.1)

### 5-1. 순수 함수로 분리

신규 파일 `src/sample_order_system/models/fifo_allocation.py`에 순수 함수로 구현한다(Phase 3의
`order_id.py`와 동일한 설계 관례 — 리포지토리 I/O와 분리해 단위 테스트를 쉽게 만든다).

```python
@dataclass
class AllocationResult:
    new_status: OrderStatus          # CONFIRMED 또는 PRODUCING
    shortage_qty: int                # 0이면 재고로 전량 충당 가능
    actual_production_qty: int       # 0이면 생산 큐 등록 불필요
    estimated_production_minutes: float  # avg_production_time_min * actual_production_qty (0이면 불필요)


def evaluate_allocation(
    order_quantity: int,
    current_stock: int,
    queued_production_qty: int,      # 해당 시료의 생산 큐 실생산량 합
    preceding_unfulfilled_qty: int,  # 해당 시료의 CONFIRMED+PRODUCING 주문 수량 합 (자신 제외)
    yield_: float,
    avg_production_time_min: float,
) -> AllocationResult:
    available = current_stock + queued_production_qty
    required = preceding_unfulfilled_qty + order_quantity
    if available >= required:
        return AllocationResult(OrderStatus.CONFIRMED, 0, 0, 0.0)

    shortage = required - available
    actual_production_qty = math.ceil(shortage / yield_)
    return AllocationResult(
        OrderStatus.PRODUCING,
        shortage,
        actual_production_qty,
        avg_production_time_min * actual_production_qty,
    )
```

### 5-2. 컨트롤러에서의 입력값 산출

`ApprovalController`가 `evaluate_allocation()` 호출 전 아래 값을 조회해 넘긴다.

- `current_stock`: `sample_repo.get_by_id(order.sample_id).stock`
- `queued_production_qty`: `sum(e.actual_production_qty for e in queue_repo.list_by_sample(order.sample_id))`
- `preceding_unfulfilled_qty`: `sum(o.quantity for o in order_repo.list_all() if o.sample_id == order.sample_id and o.status in (CONFIRMED, PRODUCING))`
  - 이 값은 "자신보다 먼저 승인된" 주문들의 합인데, 현재 대상 주문은 아직 `RESERVED` 상태이고
    승인은 한 번에 한 건씩 순차 처리되므로, 이 시점에 이미 `CONFIRMED`/`PRODUCING` 상태인 동일
    시료 주문은 정의상 전부 "자신보다 먼저 승인된" 주문이다. 따라서 별도의 승인 순서 비교 로직
    없이 상태 필터링만으로 정확히 계산된다.
- `yield_`, `avg_production_time_min`: 대상 `Sample`에서 조회

### 5-3. `yield_ == 0` 경계 처리

수율이 0인 시료는 `ceil(shortage / 0)`이 정의되지 않는다(0으로 나누기). SPEC/SCREEN_SPEC 어디에도
0 수율 케이스에 대한 명시적 규칙이 없다. 이번 Phase에서는 방어적으로 `yield_ <= 0`이면
`evaluate_allocation()`이 `ValueError`를 던지고, `ApprovalController`는 이를 잡아 승인 불가 오류
메시지를 표시(승인 취소, 메뉴 복귀)하는 것으로 처리한다 — 유저 확정 사항(§7 항목 2). 시료 등록
단계(Phase 2)에는 별도 제약을 추가하지 않는다.

## 6. 승인/거절 컨트롤러·뷰 설계

### 6-1. 플로우 (SCREEN_SPEC §4)

```
[3] 주문 승인/거절
 승인 대기 중인 예약 목록 (RESERVED)
 번호  주문번호  고객  시료  수량  상태
 [1] ... [2] ... [3] ... [4] ... [5] ...

 ...외 N건   [N] 다음페이지
 승인할 번호 > (숫자 입력 시 해당 항목 처리로 진행 / "n"·"N" 입력 시 다음 페이지, 다음 페이지가
              없거나 그 외 입력이면 메인 메뉴로 복귀 — §6-1a 참조)
 승인할 번호 > 3
---------------------------------------------------------------------
 (선택한 주문에 대해 evaluate_allocation() 실행)
 재고 확인 중...
 시료  {name}   현재 재고  {stock} ea
 주문 수량 {qty} ea    부족분  {shortage} ea  ← 이 수량만 생산   (shortage>0일 때만 부족분 라인 표시)

 (shortage == 0) 재고 충분. 승인하시겠습니까?
 (shortage  > 0) 재고 부족. 부족분 {shortage} ea 승인하시겠습니까? (실생산량 {actual} ea / {minutes} min)

 [Y] 승인   [N] 주문 거절
 선택 > Y/N
---------------------------------------------------------------------
 [Y] → order_repo.transition_status(order_id, result.new_status)
       (result.new_status == PRODUCING 이면 queue_repo.create(...)도 함께 실행)
       → 승인 완료 화면 (상태 변경 RESERVED → [CONFIRMED|PRODUCING])
 [N] → order_repo.transition_status(order_id, REJECTED)
       → 거절 완료 화면 (상태 변경 RESERVED → [REJECTED])
```

- `RESERVED` 목록이 비어 있으면 안내 메시지 출력 후 즉시 서브메뉴(메인 메뉴)로 복귀
- 잘못된 번호(범위 밖/숫자 아님) 입력 시 오류 메시지 출력 후 복귀 (Phase 2/3과 동일하게 재입력 루프
  없이 곧바로 복귀 — 기존 확정 관례 유지)
- 이번 Phase의 승인/거절 "처리" 자체는 Phase 3의 `OrderController`처럼 **단일 플로우**(선택 → 확인
  → 처리 → 복귀)로 구현하고, 반복 루프(연속으로 여러 건 승인/거절)는 두지 않는다 — **유저 확정
  사항**. 단, 목록을 넘겨보는 페이지네이션 자체는 반복 가능하다(§6-1a)

### 6-1a. RESERVED 목록 페이지네이션 설계 (유저 확정 사항 — Phase 2 패턴 재사용)

Phase 2 `SampleController`/`SampleView`의 페이지네이션 설계(Phase2-PLAN-sample-management.md §3-1)를
그대로 재사용한다.

- **페이지 크기**: `PAGE_SIZE = 5` (Phase 2와 동일한 상수값, `ApprovalView`에 정의)
- **목록 조회 시점**: `run()` 진입 시 `order_repo.list_by_status(OrderStatus.RESERVED)`로 매번 새로
  조회한다(등록/승인 등으로 갱신될 수 있으므로). 화면에 표시할 때는 각 주문의 `sample_id`를
  `sample_repo.get_by_id()`로 조회해 시료명을 함께 붙여 표시용 리스트를 구성한다.
- **페이지 상태 관리**: 현재 페이지 인덱스(0-base `page`)는 `ApprovalController.run()` 내부의
  로컬 변수로만 관리한다(Phase 2와 동일 — 세션 상태를 객체 필드로 유지하지 않음). 화면을 나갔다가
  다시 들어오면 항상 1페이지부터 시작.
- **화면 출력**: `ApprovalView.show_reserved_list(entries, page, page_size)`가 해당 페이지 슬라이스만
  번호(1-base, **페이지 내 상대 번호**)와 함께 표시하고, 다음 페이지가 존재하면
  `(page + 1) * page_size < len(entries)` 조건에 따라 "...외 N건  [N] 다음페이지" 문구를 하단에
  표시한다(마지막 페이지면 생략) — Phase 2 `show_sample_list`와 동일한 문구/조건 패턴.
- **입력 처리 (`prompt_order_selection()`의 값 해석은 컨트롤러 책임)**:
  - 입력값이 `"n"`/`"N"`이고 다음 페이지가 존재하면 → `page += 1` 후 같은 화면을 다시 출력(페이지
    이동, 승인/거절 처리로 진행하지 않음)
  - 입력값이 **현재 페이지에 표시된 범위 내의 숫자**(1-base, 페이지 내 상대 번호)이면 → 해당 페이지
    슬라이스에서 대상 주문을 선택해 재고 확인(§6-1의 나머지 플로우)으로 진행
  - 그 외 모든 입력(빈 문자열, 범위 밖 숫자, 마지막 페이지에서의 `"n"` 등) → 오류 메시지 출력 후
    메인 메뉴로 복귀(재입력 루프 없음 — Phase 2/3과 동일한 관례)
  - 페이지 번호 직접 점프, 이전 페이지 이동은 지원하지 않는다(Phase 2와 동일하게 "다음페이지"만
    지원)
- **번호 체계 주의**: SCREEN_SPEC §4 예시는 번호가 항상 1~N(전체 목록 기준)로 보이지만, 페이지네이션
  도입에 따라 이번 Phase는 Phase 2 목록 화면과 동일하게 **페이지 내 상대 번호**(각 페이지에서 항상
  1부터 시작)를 사용한다. 이는 Phase 2 시료 목록/검색 결과 화면과 동일한 규칙이며, SCREEN_SPEC의
  번호 예시는 "레이아웃 예시일 뿐 실제 값은 예시"라는 문서 서두 원칙에 따라 그대로 따르지 않아도
  무방하다고 판단했다.

### 6-2. `ApprovalController` 생성자 변경

```python
class ApprovalController:
    def __init__(self, order_repo, sample_repo, queue_repo, view):
        ...
    def run(self) -> None: ...
```

### 6-3. `ApprovalView` 신규 메서드 (안)

- `PAGE_SIZE = 5` (클래스 상수)
- `show_reserved_list(entries, page, page_size)` — 번호(페이지 내 상대 1-base)/주문번호/고객/
  시료명/수량/상태 표, 다음 페이지 존재 시 "...외 N건  [N] 다음페이지" 문구 포함 (Phase 2
  `show_sample_list`와 동일한 패턴)
- `show_no_reserved_orders_message()`
- `prompt_order_selection() -> str` — 원시 입력값을 그대로 반환(해석은 컨트롤러 책임, Phase 2
  `prompt_list_navigation`과 동일한 설계 원칙)
- `show_selection_error(message)`
- `show_allocation_check(sample_name, current_stock, order_quantity, result: AllocationResult)`
- `prompt_approval_or_rejection() -> str` (`Y`/`N`)
- `show_approval_result(order_id, old_status, new_status)`
- `show_rejection_result(order_id, old_status="RESERVED", new_status="REJECTED")`

### 6-4. `main.py` 배선 변경

```python
production_queue_repo = ProductionQueueRepository(JsonFileStore(DATA_DIR / "production_queue.json"))
...
approval_controller = ApprovalController(order_repo, sample_repo, production_queue_repo, ApprovalView())
```

## 7. Open Questions — 유저 답변 반영 결과 (해결됨)

1. **생산 큐 스키마 분할(Phase 4 최소 필드 vs Phase 5 확장)**: §4-1 제안대로 이번 Phase는
   `order_id`/`sample_id`/`shortage_qty`/`actual_production_qty`/`enqueued_at`만 정의하고,
   진행상태·진행률·예상완료시각은 Phase 5에서 스키마를 확장한다 — **확정**
2. **수율(yield) 0인 시료의 승인 처리**: 승인 단계에서 방어적으로 `ValueError` → 승인 불가 오류
   메시지 처리만 하며, 시료 등록/데이터 단계에는 별도 제약을 추가하지 않는다 — **확정**
3. **승인/거절 화면의 반복 처리 여부**: 단일 플로우(1건 선택·처리 후 곧바로 메인 메뉴로 복귀,
   반복 승인/거절 루프 없음) — **확정**
4. **RESERVED 목록 페이지네이션 여부**: **페이지네이션을 실제로 구현한다** (초안의 기본안 "미구현"과
   다른 유저 확정 사항). Phase 2 `SampleController`/`SampleView`의 페이지네이션 설계(`PAGE_SIZE=5`,
   `"n"` 입력으로만 다음 페이지 이동, 그 외 입력은 복귀, 페이지 내 상대 번호 사용)를 그대로
   재사용한다 — **확정**. 상세 설계는 §6-1a 참조. 페이지네이션(목록 탐색)과 승인/거절 처리(단일
   플로우, 항목 3)는 서로 다른 개념이며 함께 적용된다: 목록은 페이지를 넘겨볼 수 있지만, 일단 번호를
   선택해 처리를 시작하면 그 처리 자체는 1건으로 끝나고 메인 메뉴로 복귀한다.

## 8. 예상 변경 파일 목록

| 파일 | 변경 유형 | 내용 |
|---|---|---|
| `src/sample_order_system/models/production_queue.py` | 신규 | `ProductionQueueEntry` dataclass + `ProductionQueueRepository` |
| `src/sample_order_system/models/fifo_allocation.py` | 신규 | `AllocationResult` + `evaluate_allocation()` 순수 함수 |
| `src/sample_order_system/views/approval_view.py` | 전면 재작성 | RESERVED 목록/재고 확인/승인·거절 결과 화면 (SCREEN_SPEC §4) |
| `src/sample_order_system/controllers/approval_controller.py` | 전면 재작성 | 선택 → FIFO 계산 → 승인/거절 확정 플로우, `sample_repo`/`queue_repo` 의존성 추가 |
| `src/sample_order_system/main.py` | 수정 | `ProductionQueueRepository` 배선 + `ApprovalController` 생성자 인자 확장 |
| `tests/test_production_queue_repository.py` | 신규 | 큐 저장소 CRUD + FIFO(append) 순서 테스트 |
| `tests/test_fifo_allocation.py` | 신규 | `evaluate_allocation()` 순수 함수 단위 테스트 |
| `tests/test_approval_view.py` | 신규 | 화면 출력/입력 수집 포맷 테스트 |
| `tests/test_approval_controller.py` | 신규 | 컨트롤러 플로우(실 리포지토리 + FakeView) 통합 테스트, FIFO 시나리오 포함 |
| `tests/test_main_controller.py` | 확인/수정 | `ApprovalController` 관련 fixture 배선 갱신 (배선 변경 확인용, 스텁 관련 placeholder 테스트는 이미 없음) |
| `src/sample_order_system/models/order.py` | 변경 없음(예정) | 기존 `TRANSITIONS`/`transition_status` 재사용, 스키마 변경 없음 |
| `src/sample_order_system/models/sample.py` | 변경 없음(예정) | `get_by_id()`만 재사용 (재고 증감은 Phase 5) |

## 9. 테스트 계획 (TDD RED → GREEN)

### 9-1. `tests/test_production_queue_repository.py` (RED 1)
- `test_create_persists_entry_and_appears_in_list_all`
- `test_list_all_preserves_append_order_as_fifo_order`: 여러 시료가 섞여 등록돼도 저장 순서 그대로
  반환되는지 (전역 FIFO 순서 보존 검증)
- `test_list_by_sample_filters_correctly`
- `test_get_by_order_id_returns_entry_or_none`
- `test_repository_reads_previously_saved_records_after_restart` (Phase 1 관례와 동일한 지속성 검증)

### 9-2. `tests/test_fifo_allocation.py` (RED 2)
- `test_confirms_when_current_stock_alone_covers_order`
- `test_confirms_when_stock_plus_queued_production_covers_order`
- `test_confirms_at_exact_boundary_available_equals_required`
- `test_producing_when_shortage_remains_after_stock_and_queue`
- `test_shortage_increases_with_preceding_unfulfilled_demand`: 선행 CONFIRMED/PRODUCING 수요가
  있으면 현재 재고만으로 충분해 보여도 PRODUCING으로 분기하는지 (SPEC §5 규칙 3 핵심 시나리오)
- `test_actual_production_qty_uses_ceil_division_with_fractional_yield`
- `test_actual_production_qty_no_rounding_needed_when_yield_is_one`
- `test_estimated_minutes_equals_avg_time_times_actual_production_qty`
- `test_raises_value_error_when_yield_is_zero_or_negative`

### 9-3. `tests/test_approval_view.py` (RED 3)
- `test_show_reserved_list_prints_rows_with_index_and_status`
- `test_show_reserved_list_prints_placeholder_when_empty` (또는 `show_no_reserved_orders_message`와
  분리해 검증)
- `test_show_reserved_list_shows_only_page_size_rows_and_next_page_hint`: RESERVED 항목 6개 이상
  (PAGE_SIZE=5 초과)일 때 1페이지에는 5건만 표시되고 "...외 N건  [N] 다음페이지" 문구가 출력되는지
  (Phase 2 `test_show_sample_list_shows_only_page_size_rows_and_next_page_hint`와 동일한 패턴)
- `test_show_reserved_list_omits_next_page_hint_on_last_page`
- `test_show_reserved_list_shows_second_page_rows_when_page_index_1`: `page=1` 호출 시 6~10번째
  항목이 표시되고 번호가 다시 1부터 시작(페이지 내 상대 번호)하는지
- `test_show_no_reserved_orders_message`
- `test_prompt_order_selection_returns_raw_input` (`"n"`, `""`, 숫자 문자열 등 원시값 그대로 반환)
- `test_show_selection_error_prints_message`
- `test_show_allocation_check_prints_confirmed_case_without_shortage_line`
- `test_show_allocation_check_prints_producing_case_with_shortage_and_estimate`
- `test_prompt_approval_or_rejection_returns_choice`
- `test_show_approval_result_prints_status_transition_to_confirmed`
- `test_show_approval_result_prints_status_transition_to_producing`
- `test_show_rejection_result_prints_status_transition_to_rejected`

### 9-4. `tests/test_approval_controller.py` (RED 4, GREEN 이후 통합)
- `test_run_shows_message_and_returns_when_no_reserved_orders`
- `test_run_shows_error_and_returns_on_invalid_selection`
- `test_run_advances_page_when_navigation_input_is_n_and_next_page_exists`: RESERVED 주문이
  PAGE_SIZE보다 많고 view의 다음 입력이 `"n"`일 때 다음 호출에서 `page=1`로 다시 표시되는지
  (Phase 2 `test_list_flow_advances_page_...`와 동일한 패턴, `FakeApprovalView.prompt_order_selection`이
  순차적으로 `["n", "2"]` 등을 반환하도록 스텁)
- `test_run_returns_to_main_menu_on_non_numeric_non_n_selection`: 페이지 이동도 처리 선택도 아닌
  입력(빈 문자열 등)이면 오류 없이 메인 메뉴로 복귀하는지
- `test_run_returns_to_main_menu_when_n_pressed_on_last_page`: 마지막 페이지에서 `"n"` 입력 시
  다음 페이지로 진행하지 않고 복귀하는지 (Phase 2 `test_list_flow_returns_to_submenu_when_n_pressed_on_last_page`
  와 동일한 가드)
- `test_run_selects_correct_order_using_page_relative_index`: 2페이지에서 상대 번호 `"1"`을
  선택하면 전체 목록 기준 6번째 주문(0-index 5)이 대상으로 처리되는지 (페이지 슬라이스 인덱싱
  정확성 검증)
- `test_approve_flow_transitions_to_confirmed_when_stock_sufficient`
- `test_approve_flow_transitions_to_producing_and_registers_queue_entry_when_shortage`: 큐 저장소에
  `order_id`/`shortage_qty`/`actual_production_qty`가 정확히 기록되는지까지 검증
- `test_approve_flow_accounts_for_preceding_confirmed_and_producing_orders_of_same_sample`: 동일
  시료에 이미 `CONFIRMED`/`PRODUCING` 주문이 있을 때, 현재 재고만 보면 충분해도 `PRODUCING`으로
  분기하는지 (SPEC §3.4.1/§5 규칙 3 End-to-End 검증)
- `test_approve_flow_treats_existing_queue_production_as_available_stock`: 동일 시료의 기존 큐
  실생산량이 가용 재고에 합산되어 `CONFIRMED`로 전환될 수 있는지
- `test_reject_flow_transitions_reserved_order_to_rejected_without_queue_entry`
- `test_reject_flow_never_offered_for_non_reserved_orders`: RESERVED 목록에는 다른 상태 주문이
  노출되지 않아 애초에 선택 대상이 될 수 없음을 검증(목록 필터링 테스트로 방어선 확인)
- `test_producing_order_cannot_be_rejected_via_repository_guard`: (회귀 방지용) 이미 존재하는
  `OrderRepository.transition_status`가 `PRODUCING → REJECTED` 전이를 막는지 재확인(Phase 1
  테스트와 중복되더라도 이번 Phase가 의존하는 안전장치임을 명시적으로 문서화)

### 9-5. `tests/test_main_controller.py` (확인/수정)
- `ApprovalController` 생성자 시그니처 변경에 따른 fixture 갱신(디스패치 로직 자체는 Fake를 쓰므로
  영향 없음 — 배선 관련 스모크만 재확인)

## 10. 커밋 계획 (COMMIT_CONVENTION.md 순서, 예상)

1. `test: add ProductionQueueRepository CRUD and FIFO ordering tests`
2. `feat: implement ProductionQueueEntry model and ProductionQueueRepository`
3. `test: add FIFO allocation pure function tests (SPEC §3.4.1)`
4. `feat: implement evaluate_allocation FIFO stock allocation logic`
5. `test: add ApprovalView console screen tests (SCREEN_SPEC §4)`
6. `feat: implement ApprovalView reserved-list/allocation-check/result screens`
7. `test: add ApprovalController approve/reject flow tests (SPEC §3.4)`
8. `feat: implement ApprovalController approve/reject flow; wire sample_repo and production_queue_repo in main.py`
9. (선택) `docs: mark Phase 4 완료 in PLAN.md`

---

본 문서는 위 유저 답변을 모두 반영해 확정되었습니다. 구현(implementer)은 본 계획을 그대로 따르되,
세부 값(PAGE_SIZE 등)에 대한 이견이 있으면 구현 착수 전 다시 확인 바랍니다.
