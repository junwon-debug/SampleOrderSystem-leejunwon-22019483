# Phase 6 PLAN: 출고 처리 (release-processing)

> 상태: **확정 (유저 승인 완료)** — 이 문서 기준으로 TDD RED 단계를 진행한다.

## 1. Phase 목표

`CONFIRMED` 상태 주문 목록을 조회하여 담당자가 특정 주문을 선택하면, 해당 주문 전량을 즉시 출고
처리하고 상태를 `RELEASE`로 전환한다 (부분 출고 없음). SPEC.md §3.7 / SCREEN_SPEC.md §7을 그대로
구현 대상으로 한다.

## 2. 구현 범위

**포함**
- `[6] 출고 처리` 메뉴: `CONFIRMED` 주문 목록 표시 → 번호 선택 → 즉시 출고 실행 → 결과 화면 표시
- `Order` 모델에 출고 처리 일시를 기록할 필드 추가 및 `OrderRepository.transition_status`에서
  `CONFIRMED → RELEASE` 전이 시 해당 일시를 자동 기록
- **`RELEASE` 전이 성공 시 `Sample.stock`을 `order.quantity`만큼 차감** (유저 최종 결정, §8-2 확정
  참조). 실제 물리적 출고가 일어나는 시점(= `RELEASE` 전이)에 재고를 내보내는 것으로 확정.
- `ReleaseController` / `ReleaseView` 실제 구현 (현재 스텁 파일을 대체)
- `main.py` 조립(compose)은 이미 두 스텁을 와이어링해 두었으므로 시그니처 유지 확인만 하면 되고,
  기존 생성자 시그니처(`ReleaseController(order_repo, sample_repo, view)`)를 그대로 유지

**제외**
- 부분 출고, 출고 취소/되돌리기 기능 (SPEC.md §3.7, §5-8에 의해 범위 밖)
- 승인/거절, 생산 큐/생산라인 로직 변경 (Phase 4/5 완료 산출물 그대로 사용, 코드 수정 없음). 재고
  차감은 `RELEASE` 전이 시점으로 확정되었으므로 Phase 4/5(`ApprovalController`,
  `ProductionLineService`)는 건드릴 필요가 없다.

**재고 차감 관련 코드 확인 결과 및 최종 결정 (§8-2 근거)**
- `sample_repo.adjust_stock(...)`은 현재 코드베이스 전체에서 단 한 곳에서만 호출된다:
  `ProductionLineService._complete_one_unit`에서 생산 1건 완료마다 `+1`로 **증가**시키는 호출뿐이다.
  `ApprovalController`(직접 `CONFIRMED` 분기)와 `ProductionLineService._cascade_confirm`
  (`PRODUCING → CONFIRMED` 분기) 어느 쪽도 `Sample.stock`을 차감하지 않는다. 즉 현재 시스템은 재고를
  늘리기만 하고, 실제로 소모(차감)되는 지점이 하나도 없다.
- 유저 확인 결과 이 차감 지점은 "`CONFIRMED` 진입 시점"이 아니라 **"실제 출고(`RELEASE` 전이)
  시점"**으로 확정되었다. 따라서 Phase 4/5 코드는 그대로 두고, Phase 6 범위인 `ReleaseController`
  (또는 그 협력 대상인 `OrderRepository`/`SampleRepository`) 내에서만 차감 로직을 추가한다.

## 3. 관련 SPEC/SCREEN_SPEC 근거

- SPEC.md §3.7 출고 처리: "CONFIRMED 상태 주문 목록 표시 → 담당자가 특정 주문 선택 후 출고 실행 →
  처리 완료 시 상태를 RELEASE로 전환, 출고 수량/처리 일시 기록 → 부분 출고 없음, 항상 주문 수량
  전체를 한 번에 처리"
- SPEC.md §2 상태 전이도: `CONFIRMED --(출고)--> RELEASE`
- SPEC.md §5-7, §5-8 (비즈니스 규칙): `CONFIRMED`만 출고 가능, `RELEASE`는 최종 상태, 부분 출고
  미지원
- SCREEN_SPEC.md §7 (출고 처리 화면): 목록 컬럼(번호/주문번호/고객/시료/수량), 선택 즉시 실행(승인
  화면과 달리 Y/N 확인 단계 없음), 완료 화면(주문번호/출고수량/처리일시/상태 변경 내역)

## 4. 기존 코드 구조 파악 결과

- `Order` 데이터클래스(`src/sample_order_system/models/order.py`)는 이미 `approved_at: str | None`
  필드를 갖고 있으며, `OrderRepository.transition_status`에서 `RESERVED` → (REJECTED 아닌 상태)
  전이 시 `approved_at`을 자동 채우는 패턴이 존재. 이 패턴을 그대로 재사용해 `released_at` 필드를
  추가하고 `CONFIRMED → RELEASE` 전이 시 자동 기록한다.
- `TRANSITIONS` 딕셔너리에 이미 `OrderStatus.CONFIRMED: {OrderStatus.RELEASE}`가 정의되어 있어 상태
  전이 가드는 별도 수정 불필요 (그대로 사용).
- `ReleaseController`/`ReleaseView` 스텁이 이미 존재 (`controllers/release_controller.py`,
  `views/release_view.py`) — 생성자 시그니처(`order_repo, sample_repo, view`)를 유지한 채 내부
  로직만 채운다. `main.py`의 `build_main_controller`는 이미 이 시그니처로 조립되어 있어 변경 불필요.
- `ApprovalController`(`controllers/approval_controller.py`)의 페이지네이션(`PAGE_SIZE = 5`,
  `_resolve_selection`, `[N] 다음페이지` 네비게이션) 구조를 참고해 동일한 스타일로
  `ReleaseController`를 구현한다. 다만 승인 화면과 달리 출고 화면은 번호 선택 후 별도 Y/N 확인 단계
  없이 즉시 실행한다 (SCREEN_SPEC.md §7 화면 그대로).
- 타임스탬프 표시 포맷: `production_view.py`가 ISO 문자열을 `strftime("%H:%M")`으로 변환해 표시하는
  것처럼, `ReleaseView`도 `released_at`(ISO, UTC) 문자열을 `%Y-%m-%d %H:%M:%S` 형식으로 변환해
  출력한다 (SCREEN_SPEC.md §7 예시: `2026-04-16 09:34:02`).

## 5. 상세 설계

### 5.1 `models/order.py` 변경
- `Order` 데이터클래스에 `released_at: str | None = None` 필드 추가 (필드 순서상 `approved_at` 다음에
  추가, 기존 저장된 JSON 레코드와의 하위 호환을 위해 기본값 `None` 유지).
- `OrderRepository.transition_status`에 다음 로직 추가 (기존 `approved_at` 자동 기록 블록 바로
  아래):
  ```python
  if (
      current == OrderStatus.CONFIRMED
      and new_status == OrderStatus.RELEASE
      and r.get("released_at") is None
  ):
      r["released_at"] = datetime.now(timezone.utc).isoformat()
  ```
- `Order.from_dict`는 `Order(**d)` 형태로 `d`에 있는 키만 언패킹하므로, `released_at` 필드에 기본값
  `None`이 있는 한 기존 JSON 레코드(구버전, `released_at` 키 없음)를 로드해도 에러 없이
  `released_at=None`으로 채워진다 (`approved_at` 필드가 도입됐을 때와 동일한 방식, 실제로 별도 방어
  코드 없이 잘 동작 중임을 `test_order_repository.py`에서 확인함). 별도 방어 코드 불필요.

### 5.2 `models/order.py` (OrderRepository) — 조회
- 별도 신규 메서드 불필요. 기존 `list_by_status(OrderStatus.CONFIRMED)`를 그대로 사용한다.

### 5.3 `controllers/release_controller.py` 재작성
- 생성자: `ReleaseController(order_repo, sample_repo, view)` (기존 시그니처 유지)
- `run()` 흐름 (ApprovalController와 유사한 페이지네이션 구조, PAGE_SIZE=5):
  1. `order_repo.list_by_status(OrderStatus.CONFIRMED)` 조회. 없으면
     `view.show_no_confirmed_orders_message()` 후 반환.
  2. 각 주문에 대해 `sample_name` 조회 후 `{"order": order, "sample_name": ...}` 형태의 entries 구성
  3. 페이지 단위로 `view.show_confirmed_list(entries, page, PAGE_SIZE)` 표시,
     `view.prompt_order_selection()`으로 번호 입력받음
  4. 입력이 `n`/`N`이고 다음 페이지 존재 시 페이지 이동 후 반복
  5. 그 외 입력은 페이지 내 상대 인덱스로 해석 (`ApprovalController._resolve_selection`과 동일 로직
     재사용 또는 동일 헬퍼 복제). 유효하지 않으면 `view.show_selection_error(...)` 후 반환
  6. 유효한 선택 시 **확인 단계 없이 즉시** 출고 실행:
     - `order_repo.transition_status(order.order_id, OrderStatus.RELEASE)`
     - 전이가 성공하면 `sample_repo.adjust_stock(order.sample_id, -order.quantity)` 호출로 재고를
       차감한다 (순서: 상태 전이 → 재고 차감. 상태 전이가 `ValueError`로 실패하면 재고를 건드리지
       않는다. `transition_status`는 원자적 파일 저장을 사용하므로 전이 실패 시 재고 차감 호출까지
       도달하지 않음)
     - 갱신된 주문 반환값에서 `released_at`, `quantity` 사용
     - `view.show_release_result(order_id=updated.order_id, released_quantity=updated.quantity,
       released_at=updated.released_at, old_status="CONFIRMED", new_status=updated.status)` 호출
  - `adjust_stock`은 결과가 음수가 되면 `ValueError`를 던지도록 이미 구현되어 있음 (§5.6 참조 — 이론상
    발생할 수 없지만 방어적 안전망으로 그대로 활용).

### 5.4 `views/release_view.py` 재작성
- `show_no_confirmed_orders_message()`: "출고 가능한 주문이 없습니다." 등 안내
- `show_confirmed_list(entries, page, page_size)`: SCREEN_SPEC.md §7 포맷대로
  `번호 / 주문번호 / 고객 / 시료 / 수량` 컬럼 출력, 페이지네이션 시 "...외 N건 [N] 다음페이지" 표시
  (`ApprovalView.show_reserved_list` 포맷 참고)
- `prompt_order_selection()`: `input(" 출고할 번호 > ")`
- `show_selection_error(message)`
- `show_release_result(order_id, released_quantity, released_at, old_status, new_status)`:
  ```
  출고 처리 완료.

  주문번호   ORD-20260416-0042
  출고수량   150 ea
  처리일시   2026-04-16 09:34:02
  상태       CONFIRMED → [RELEASE]
  ```
  `released_at`(ISO)을 `datetime.fromisoformat(...).strftime("%Y-%m-%d %H:%M:%S")`로 변환해 출력

### 5.6 재고 차감 시 음수 방어 로직 필요 여부 (판단 근거)

**결론: 별도의 추가 방어 로직 없이, 기존 `SampleRepository.adjust_stock`의 `ValueError` 가드만으로
충분하다.** 근거는 다음과 같은 불변식(invariant)이 항상 성립하기 때문이다.

> **불변식**: 임의의 시점에 `Sample.stock`(물리 재고)은 해당 시료에 대해 현재 `CONFIRMED` 상태(즉,
> 아직 `RELEASE`되지 않은) 주문 수량의 합보다 항상 크거나 같다.

- 이 불변식은 §3.4.1 FIFO 배분 로직에 의해 유지된다:
  - 신규 주문이 `RESERVED → CONFIRMED`로 직접 전이될 때, `evaluate_allocation`은
    `현재 재고 + 큐의 예정 생산량 ≥ 선행 미출고 수요 + 신규 주문 수량`을 확인한 뒤에만 `CONFIRMED`로
    분기한다. 여기서 "선행 미출고 수요"에는 이미 `CONFIRMED`인 주문의 수량이 포함된다.
  - `PRODUCING → CONFIRMED` 캐스케이드 전환(`ProductionLineService._cascade_confirm`) 또한 매 생산
    1건 완료마다 물리 재고를 기준으로 `running_stock >= order.quantity`를 확인한 뒤에만 순차적으로
    `CONFIRMED` 전환하며, 이미 `CONFIRMED`인 주문은 필터 대상(`status == PRODUCING`)에서 제외되므로
    이중 계산되지 않는다.
  - 지금까지(Phase 6 이전)는 `Sample.stock`이 차감되는 지점이 전혀 없었으므로("늘어나기만 함"),
    새로 `CONFIRMED`로 전환될 때마다 검증하는 이 부등식은 항상 물리 재고 기준으로 최신 상태를
    반영하며, 결과적으로 "현재 시점에 물리 재고 ≥ 현재 CONFIRMED 주문 수량 합"이 항상 성립한 채로
    유지되어 왔다.
- Phase 6에서 `RELEASE` 전이 시 `stock -= order.quantity`를 추가하면: 출고된 주문은 동시에
  (a) 더 이상 `CONFIRMED` 집합에 속하지 않게 되고 (상태가 `RELEASE`로 바뀌므로), (b) 물리 재고에서도
  동일한 수량만큼 차감된다. 즉 "물리 재고"와 "현재 CONFIRMED 주문 수량 합" 양쪽에서 동시에
  `order.quantity`만큼 빠지므로, 위 불변식은 출고 이후에도 그대로 유지된다.
- 따라서 임의의 `CONFIRMED` 주문을 출고할 때 그 시점의 물리 재고는 항상 `>= order.quantity`이며,
  `adjust_stock(sample_id, -order.quantity)` 호출이 음수 재고를 만들 일은 이론상 없다.
- 다만 방어적 관점에서, 만약 어떤 이유로(예: 향후 코드 변경으로 불변식이 깨지는 경우) `adjust_stock`이
  `ValueError`를 던지면, 이는 데이터 정합성 버그를 나타내는 신호이므로 `ReleaseController`는 이를
  삼키지 않고 그대로 전파되게 두거나(테스트에서 예외 발생 자체를 검증), 최소한 `view`를 통해 사용자에게
  노출한다. 별도의 사전 검증(재고 조회 후 `>=` 비교)은 중복이므로 추가하지 않는다 (기존
  `adjust_stock`의 가드가 곧 그 방어 로직).

### 5.7 `main.py`
- 변경 없음 — 이미 `ReleaseController(order_repo, sample_repo, ReleaseView())`로 조립됨. 필드 추가로
  인한 `Order`/`OrderRepository` API 변경은 하위 호환(`released_at` 기본값 `None`)이므로 다른
  Phase 코드에 영향 없음.

## 6. 테스트 계획 (RED 단계에서 그대로 사용)

### `tests/test_order_repository.py` (기존 파일에 케이스 추가)
- `transition_status`로 `CONFIRMED → RELEASE` 전이 시 `released_at`이 자동으로 채워지는지 확인
- `RELEASE`로 전이된 주문을 다시 다른 상태로 전이 시도 시 `ValueError` (기존 `TRANSITIONS`가 이미
  보장하지만 회귀 확인 차원에서 재확인)
- `RESERVED`/`PRODUCING` 등 `CONFIRMED`가 아닌 상태에서 `RELEASE`로 직접 전이 시도 시 `ValueError`
- (하위 호환) `released_at` 키가 없는 기존 레코드(dict)를 `Order.from_dict`로 로드해도 에러 없이
  `released_at=None`으로 채워지는지 확인

### `tests/test_release_controller.py` (신규 파일)
- `FakeReleaseView`를 `FakeApprovalView` 스타일로 구현
- CONFIRMED 주문이 없을 때 `show_no_confirmed_orders_message` 호출 후 즉시 반환, 목록 미표시
- CONFIRMED 주문 1건 존재 시 번호 선택 → `RELEASE`로 전이, `show_release_result` 호출 인자
  (`order_id`, `released_quantity == order.quantity`, `released_at` not None, `old_status ==
  "CONFIRMED"`, `new_status == "RELEASE"`) 검증
- 잘못된 번호 입력 시 `show_selection_error` 호출, 상태 변경 없음
- 6건 이상 등록 시 페이지네이션 동작(`n` 입력으로 다음 페이지 이동, 상대 인덱스로 올바른 주문
  선택) — `ApprovalController` 페이지네이션 테스트와 동일한 패턴
- `CONFIRMED`가 아닌 상태(`RESERVED`, `PRODUCING`)의 주문은 목록에 나타나지 않는지 확인
- 출고 처리 후 재조회 시 해당 주문이 더 이상 `list_by_status(CONFIRMED)`에 포함되지 않는지 확인
- **(재고 차감 검증, 확정)** 출고 처리 전 `sample_repo.get_by_id(sample_id).stock`이 `S`였다면, 출고
  처리 후 `S - order.quantity`로 정확히 감소하는지 확인
- 동일 시료에 대해 `CONFIRMED` 주문이 여러 건 있을 때, 그중 하나만 출고 처리하면 그 주문 수량만큼만
  차감되고 나머지 `CONFIRMED` 주문 수량에는 영향이 없는지 확인 (다른 주문의 `quantity`/`status`가
  그대로인지, 재고는 딱 그 주문 수량만큼만 줄었는지)
- (경계 확인용, 선택) 재고가 정확히 `order.quantity`와 같을 때 출고 처리 시 재고가 정확히 0이 되고
  `ValueError`가 발생하지 않는지 확인 — §5.6의 불변식 논증을 뒷받침하는 회귀 테스트

### `tests/test_release_view.py` (신규 파일)
- `show_confirmed_list`가 SCREEN_SPEC.md §7 컬럼(번호/주문번호/고객/시료/수량)을 포함해 출력하는지
  (capsys 사용, 다른 `test_*_view.py` 스타일 참고)
- `show_release_result`가 `released_at` ISO 문자열을 `%Y-%m-%d %H:%M:%S` 포맷으로 변환해 출력하는지
- 페이지네이션 "...외 N건 [N] 다음페이지" 표시 여부

### `tests/test_main_controller.py` (기존 파일 확인, 필요 시 케이스 보강)
- 메뉴 `[6]` 선택 시 `release_controller.run()`이 호출되는지 확인 (이미 통과 중일 가능성 높음 —
  스텁이 이미 연결되어 있으므로 회귀 확인 차원)

## 7. 예상 변경/신규 파일 목록

| 파일 | 종류 |
|---|---|
| `src/sample_order_system/models/order.py` | 변경 (`released_at` 필드, `transition_status` 로직 추가) |
| `src/sample_order_system/controllers/release_controller.py` | 변경 (스텁 → 실제 구현, `RELEASE` 전이 성공 시 `sample_repo.adjust_stock`로 재고 차감) |
| `src/sample_order_system/views/release_view.py` | 변경 (스텁 → 실제 구현) |
| `tests/test_order_repository.py` | 변경 (케이스 추가) |
| `tests/test_release_controller.py` | 신규 |
| `tests/test_release_view.py` | 신규 |
| `tests/test_main_controller.py` | 변경 가능 (필요 시 케이스 보강, 없을 수도 있음) |

`main.py`는 변경 없음(이미 올바르게 조립됨).

## 8. Open Questions (모두 해결됨 — 계획 확정)

1. ~~`released_quantity` 별도 필드 여부~~ — **확정**: 별도 필드를 추가하지 않고 `order.quantity`를
   그대로 출고 수량으로 표시한다.
2. ~~출고 시점 재고 차감 여부/위치~~ — **확정**: 실제 출고(`RELEASE` 전이) 시점에
   `Sample.stock`을 `order.quantity`만큼 차감한다 (선택지 C). Phase 4/5(`ApprovalController`,
   `ProductionLineService`)는 수정하지 않는다. 음수 재고 방어는 §5.6의 불변식 논증에 따라
   `SampleRepository.adjust_stock`의 기존 `ValueError` 가드로 충분하며 별도 사전 검증 로직은
   추가하지 않는다.
3. ~~확인(Y/N) 단계 유무~~ — **확정**: 번호 선택 즉시 실행(별도 Y/N 확인 단계 없음).

모든 Open Question이 해결되어 본 계획 문서는 **확정**되었다.
