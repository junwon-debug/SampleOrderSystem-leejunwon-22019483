# Phase 3 PLAN: 시료 주문 (예약) (Order Reservation)

> 상태: **확정 (유저 승인 완료)**
> 관련 문서: `PLAN.md` §Phase 3 / `SPEC.md` §3.3 / `SCREEN_SPEC.md` §3 / `COMMIT_CONVENTION.md`
> 브랜치: `phase-3-order-reservation`
>
> 유저 답변 반영 이력: (1) 주문 등록 화면은 단일 플로우로 확정(1회 등록 후 메뉴 복귀, 반복 등록
> 루프 없음), (2) 고객명은 필수 입력이며 빈 문자열은 오류 처리(Phase 2의 "단순 에러 메시지 후
> 메뉴 복귀" 패턴 적용), (3) 주문 수량 상한 없음(0 이하만 오류), (4) 주문번호 생성 시 동시성 처리는
> 이번 Phase 범위에서 제외(단일 프로세스 콘솔 앱 전제).

## 1. Phase 목표

주문 담당자가 시료 ID·고객명·주문 수량을 입력해 신규 주문을 등록하는 기능을 구현한다. 등록된
주문은 고유한 `ORD-YYYYMMDD-XXXX` 형식의 주문번호를 부여받고 즉시 `RESERVED` 상태가 된다. 이
단계에서는 재고 확인을 하지 않는다(SPEC.md §3.3).

## 2. 현재 상태 확인 (Phase 1/2 산출물)

- `src/sample_order_system/models/order.py`: `Order` dataclass + `OrderRepository`가 이미 완전히
  구현되어 있음 (`create`/`list_all`/`get_by_id`/`list_by_status`/`transition_status`/`delete`,
  `tests/test_order_repository.py`로 검증됨). `create()`는 `order_id`를 선택 인자로 받으며, 넘기지
  않으면 `uuid4()`로 대체한다 — 즉 `ORD-YYYYMMDD-XXXX` 포맷 생성/검증 책임은 리포지토리가 아니라
  호출자(이번 Phase의 컨트롤러/서비스)에 있다 (Phase 1 확정 설계).
- `src/sample_order_system/models/sample.py`: `SampleRepository.get_by_id()`로 시료 존재 여부 확인
  가능. 이번 Phase에서 재고(`stock`)는 참조하지 않는다(재고 확인은 Phase 4의 몫).
- `src/sample_order_system/controllers/order_controller.py`,
  `src/sample_order_system/views/order_view.py`: 둘 다 스텁(`"기능은 아직 구현되지 않았습니다"`
  메시지만 출력).
- `main.py`(`build_main_controller`)는 이미 `OrderController(order_repo, OrderView())` 형태로
  배선되어 있어 생성자 시그니처를 바꾸지 않는 한 추가 배선 변경 불필요. 다만 시료 존재 검증을 위해
  `sample_repo`도 필요하므로 생성자 시그니처 변경이 필요하다(§4, §7 참조).
- `tests/test_main_controller.py`에 스텁 동작을 검증하는 것으로 보이는 테스트가 있다면(Phase 2의
  샘플 스텁 테스트와 동일한 패턴) 제거 대상이다. 실제 존재 여부는 구현 착수 시 재확인한다.

## 3. 구현 범위

### 포함
1. **주문번호 생성 로직** (`ORD-YYYYMMDD-XXXX`, §3-1 상세 설계)
2. **주문 등록 플로우** (SPEC.md §3.3, SCREEN_SPEC.md §3)
   - 입력: 시료 ID, 고객명, 주문 수량
   - 입력 내용 확인 화면([Y]/[N] 확정)
   - 시료 ID 유효성 검증: `SampleRepository.get_by_id()`로 존재 여부만 확인 (SPEC.md §3.2 "등록되지
     않은 시료는 주문 불가", 비즈니스 규칙 1번). 재고 수량 자체는 확인하지 않음(§3.3 명시)
   - 고객명 필수 검증: 빈 문자열(공백만 있는 경우 포함)은 입력 오류로 처리(§3-2 참조, 유저 확정
     사항)
   - 수량 입력값 검증: 정수 변환 실패 또는 0 이하 값은 입력 오류로 처리(§3-2 참조)
   - 확정 시 `OrderRepository.create()` 호출 → `RESERVED` 상태로 저장, 생성된 주문번호와 상태를
     완료 화면에 표시
   - [N] 취소 시 등록하지 않고 서브메뉴로 복귀
3. `OrderController`/`OrderView`의 스텁 제거 및 실제 구현으로 교체
4. `main.py` 배선 변경: `OrderController`가 `sample_repo`도 받도록 생성자 시그니처 확장

### 제외
- 재고 확인/차감 로직 (Phase 4에서 승인 시 수행)
- 생산 큐 등록, FIFO 재고 배분 (Phase 4/5)
- 승인/거절/출고 등 다른 메뉴 (Phase 4 이후)
- 주문 수정/취소 기능 (SPEC.md에 명시된 요구사항 없음)
- 동시성(여러 프로세스/스레드가 동시에 주문을 등록하는 상황)에 대한 락/원자성 보장 — 콘솔 단일
  프로세스 애플리케이션이라는 전제하에 이번 Phase 범위 밖으로 둔다(§3-1에서 상세 설명)

### 3-1. 주문번호 생성 로직 설계

**포맷**: `ORD-YYYYMMDD-XXXX` (날짜는 등록 시점의 로컬 날짜, 순번 `XXXX`는 해당 날짜 내에서
0001부터 시작하는 4자리 0-padded 정수)

**생성 알고리즘**:
1. 등록 시각 기준 오늘 날짜 문자열 `YYYYMMDD`을 구한다.
2. `OrderRepository.list_all()`로 전체 주문을 가져와, `order_id`가 `f"ORD-{today}-"` 접두사로
   시작하는 주문들만 필터링한다.
3. 필터링된 주문들의 접미사(`XXXX` 부분)를 정수로 파싱해 그 중 **최댓값 + 1**을 다음 순번으로
   삼는다 (해당 날짜 주문이 하나도 없으면 순번은 1). 단순히 "개수 + 1"이 아니라 "최댓값 + 1"을
   쓰는 이유: 만약 리포지토리에서 특정 주문이 삭제되는 경우(현재 UI에는 삭제 기능 없지만
   `OrderRepository.delete()` 자체는 존재)가 생기더라도 순번이 중복되지 않도록 하기 위함.
4. 순번을 4자리 0-padding해 `f"ORD-{today}-{seq:04d}"`를 최종 주문번호로 만든다.
5. 이 생성 로직은 새 모듈 `src/sample_order_system/models/order_id.py`의 순수 함수
   `next_order_id(existing_order_ids: list[str], today: date) -> str` (또는 유사 시그니처)로
   구현해 `OrderController`가 호출한다. 리포지토리 자체는 변경하지 않는다(Phase 1 확정 설계 유지).

**동시성/충돌 고려 여부**: 이번 Phase에서는 **다루지 않는다**(유저 확정 사항). 애플리케이션은
단일 프로세스 콘솔 애플리케이션이며(멀티스레드/멀티프로세스 동시 접근 시나리오는 SPEC.md/PRD.md에
언급 없음), "목록 조회 → 최댓값 계산 → create() 호출" 사이에 다른 스레드/프로세스가 끼어들어 같은
순번으로 주문을 생성하는 경쟁 조건(race condition)은 이론적으로 가능하지만 이번 프로젝트의
범위(단일 사용자 콘솔 도구)에서는 발생하지 않는다고 간주하고 별도 락/재시도 로직을 추가하지 않는다.
만약 향후 멀티 프로세스 환경을 고려해야 한다면 별도 Phase/이슈로 다룬다.

**날짜 경계 처리**: "오늘 날짜"는 각 주문 등록 시점(`datetime.now()`)마다 새로 계산하므로, 자정을
넘겨 등록된 주문은 자동으로 새 날짜 접두사와 1번 순번부터 시작한다(별도 리셋 로직 불필요, 접두사
필터링 자체가 날짜별로 분리됨).

### 3-2. 입력값 검증 설계

- **시료 ID**: `SampleRepository.get_by_id()`가 `None`을 반환하면 "등록되지 않은 시료" 오류
  메시지를 표시하고 등록을 진행하지 않는다(리포지토리 예외를 던지지 않고 컨트롤러가 사전 체크).
- **주문 수량**: 입력값을 `int()`로 변환 시도 → 실패(숫자가 아님) 또는 변환된 값이 0 이하이면 오류
  메시지를 표시하고 등록을 진행하지 않는다.
- **고객명**: **필수 입력**(유저 확정 사항). 입력값에서 앞뒤 공백을 제거(`strip()`)한 결과가 빈
  문자열이면(공백만 입력한 경우 포함) 오류로 처리한다. 형식 자체(길이 제한, 특수문자 등)에 대한
  별도 검증은 없음 — "값이 존재하는지"만 확인한다.
- Phase 2와 동일한 원칙: 오류 발생 시 재입력을 반복하지 않고, 오류 메시지 출력 후 곧바로 메뉴로
  복귀한다(Phase 2 확정 사항과 일관성 유지). 즉 고객명이 비어 있는 경우도 시료 ID 미존재/수량
  오류와 동일하게 "오류 메시지 출력 → 등록 취소 → 메뉴 복귀" 흐름을 따르며, 별도의 재입력 요구
  루프는 두지 않는다.

## 4. 예상 변경 파일

| 파일 | 변경 유형 | 내용 |
|---|---|---|
| `src/sample_order_system/models/order_id.py` | 신규 | `next_order_id()` 순수 함수 (날짜 접두사 + 순번 계산) |
| `src/sample_order_system/views/order_view.py` | 전면 재작성 | 입력 수집 / 확인 화면 / 완료 화면 / 오류 메시지 출력 |
| `src/sample_order_system/controllers/order_controller.py` | 전면 재작성 | 등록 플로우(입력 → 검증 → 확인 → 생성 → 결과 표시), `sample_repo` 의존성 추가 |
| `src/sample_order_system/main.py` | 수정 | `OrderController(order_repo, sample_repo, OrderView())` 형태로 배선 변경 |
| `tests/test_order_id.py` | 신규 | 주문번호 생성 로직 단위 테스트 |
| `tests/test_order_view.py` | 신규 | 화면 출력/입력 수집 포맷 테스트 |
| `tests/test_order_controller.py` | 신규 | 컨트롤러 플로우(리포지토리 연동 + Fake View) 테스트 |
| `tests/test_main_controller.py` | 확인/수정 | 스텁 전용 테스트가 있다면 제거, 배선 변경에 따른 fixture 업데이트 |
| `src/sample_order_system/models/order.py` | 변경 없음(예정) | 기존 `OrderRepository` 재사용 |
| `src/sample_order_system/models/sample.py` | 변경 없음(예정) | `get_by_id()`만 재사용 |

## 5. 주문 등록 플로우 요약

```
[2] 시료 주문
 시료 ID   > (입력)
 고객명    > (입력)
 주문 수량 > (입력)
---------------------------------------------------------------------
 (시료 ID가 존재하지 않으면 → 오류 메시지 출력 후 메뉴 복귀, 등록 중단)
 (고객명이 비어 있으면(공백만 입력 포함) → 오류 메시지 출력 후 메뉴 복귀, 등록 중단)
 (수량이 숫자가 아니거나 0 이하이면 → 오류 메시지 출력 후 메뉴 복귀, 등록 중단)
---------------------------------------------------------------------
 입력 내용 확인
 시료    {name} ({id})
 고객    {customer_name}
 수량    {quantity} ea

 [Y] 예약 접수   [N] 취소
 선택 > Y/N
---------------------------------------------------------------------
 [Y] → next_order_id() 로 주문번호 생성 → OrderRepository.create(status=RESERVED) →
       완료 메시지(주문번호, 현재 상태 RESERVED) 출력 → 메뉴 복귀
 [N] → 등록하지 않고 메뉴 복귀 ("취소되었습니다" 등 안내, 세부 문구는 구현 시 자유)
```

## 6. 테스트 계획 (TDD RED → GREEN)

### 6-1. `tests/test_order_id.py` (RED 1)
- `test_next_order_id_starts_at_0001_when_no_existing_orders_for_date`: 오늘 날짜의 기존 주문이
  없을 때 `ORD-YYYYMMDD-0001` 반환
- `test_next_order_id_increments_seq_for_same_date`: 같은 날짜의 기존 주문번호가 있을 때
  최댓값 + 1로 증가하는지 (`0001`, `0002` 존재 시 `0003` 반환)
- `test_next_order_id_ignores_other_dates`: 다른 날짜의 주문번호는 순번 계산에 영향을 주지 않는지
- `test_next_order_id_handles_gaps_by_using_max_plus_one`: 중간 번호가 비어있어도(예: `0001`,
  `0003`만 존재) 다음 번호는 `0004`(최댓값 + 1)인지 (개수 기반이 아님을 검증)
- `test_next_order_id_pads_seq_to_four_digits`: 순번이 10 이상이어도 4자리 0-padding 유지 검증

### 6-2. `tests/test_order_view.py` (RED 2)
- `test_prompt_order_input_collects_fields`: `monkeypatch`로 `input()` 시퀀스를 주입해 시료 ID/
  고객명/수량 입력값을 dict로 수집하는지 검증
- `test_show_order_confirmation_prints_summary_and_prompts`: 확인 화면에 시료명/ID/고객명/수량이
  출력되고 [Y]/[N] 입력을 받는지 (capsys + monkeypatch)
- `test_show_order_result_prints_order_number_and_status`: 완료 화면에 주문번호와 `RESERVED` 상태가
  출력되는지
- `test_show_order_error_prints_message`: 오류 메시지(존재하지 않는 시료 ID, 빈 고객명, 잘못된
  수량 등) 출력
- `test_show_cancel_message_on_no_confirmation`: [N] 선택 시 취소 안내 메시지 출력

### 6-3. `tests/test_order_controller.py` (RED 3, GREEN 이후)
- `test_register_flow_creates_reserved_order_on_confirmation`: 실제 `OrderRepository`(tmp_path) +
  `SampleRepository`(tmp_path, 시료 미리 등록) + `FakeOrderView`(입력값 + 확인 "Y" 반환)로 등록
  플로우 실행 → 리포지토리에 `RESERVED` 상태 주문이 저장되고, view에 생성된 주문번호/상태가
  전달되는지
- `test_register_flow_uses_next_order_id_format`: 생성된 주문의 `order_id`가
  `ORD-YYYYMMDD-XXXX` 포맷(정규식)에 맞는지, 같은 날짜 두 번째 등록 시 순번이 증가하는지
- `test_register_flow_shows_error_and_skips_creation_when_sample_not_found`: 존재하지 않는 시료
  ID 입력 시 `OrderRepository`에 아무 것도 생성되지 않고 view 오류 메시지 호출로 이어지는지
- `test_register_flow_shows_error_and_skips_creation_when_customer_name_is_empty`: 고객명이
  빈 문자열일 때 등록되지 않고 오류 메시지 호출로 이어지는지 (유저 확정 사항)
- `test_register_flow_shows_error_and_skips_creation_when_customer_name_is_whitespace_only`:
  고객명이 공백 문자만으로 이루어진 경우도 동일하게 오류 처리되는지 (`strip()` 검증)
- `test_register_flow_shows_error_and_skips_creation_on_invalid_quantity`: 수량이 숫자가 아니거나
  0 이하일 때 등록되지 않고 오류 메시지 호출로 이어지는지
- `test_register_flow_skips_creation_on_cancel`: 확인 단계에서 `FakeOrderView`가 "N"을 반환하면
  주문이 생성되지 않고 취소 메시지가 호출되는지
- `test_run_loop_dispatches_to_register_flow`: `OrderController.run()` 호출 시 등록 플로우가
  1회 수행된 후 반환되는지 (SCREEN_SPEC.md §3에는 별도 서브메뉴가 없고 바로 입력 화면으로 진입하는
  단일 플로우이므로 `run()` 자체가 곧 등록 플로우 — 유저 확정: 반복 등록 루프 없음)

### 6-4. `tests/test_main_controller.py` (확인/수정)
- 기존 `OrderController` 스텁 관련 placeholder 테스트가 있다면 제거
- `OrderController` 생성자 시그니처 변경(`sample_repo` 추가)에 따라 `MainController` 테스트의
  fixture/mock 구성을 갱신 (배선 변경이 `MainController` 자체 로직에는 영향 없음을 확인하는 선에서)

## 7. `main.py` 배선 변경

```python
order_controller = OrderController(order_repo, sample_repo, OrderView())
```

`OrderController.__init__(self, order_repo, sample_repo, view)` 형태로 시그니처를 확장한다(시료
존재 검증을 위해 `sample_repo` 조회가 필요하기 때문).

## 8. Open Questions — 유저 답변 반영 결과 (해결됨)

1. **화면 흐름 구조**: `OrderController.run()`은 한 번의 등록 플로우만 수행하고 메뉴로
   복귀한다(단일 플로우). 반복 등록 루프는 두지 않는다 — **확정**
2. **고객명 빈 값 허용 여부**: 고객명은 필수 입력이다. 빈 문자열(공백만 입력한 경우 포함)은 오류로
   처리하며, Phase 2와 동일하게 오류 메시지 출력 후 재입력 요구 없이 곧바로 메뉴로 복귀한다 —
   **확정**
3. **주문 수량 상한**: 상한 없음. 0 이하 값만 오류로 처리한다 — **확정**
4. **주문번호 생성 동시성 범위 제외**: 단일 프로세스 콘솔 앱이라는 전제하에 동시성 처리(락/재시도
   등)는 이번 Phase 범위에서 제외한다 — **확정**

## 9. 커밋 계획 (COMMIT_CONVENTION.md 순서, 예상)

1. `test: add order id generation tests for ORD-YYYYMMDD-XXXX format`
2. `feat: implement next_order_id date-based sequential generator`
3. `test: add OrderView console screen tests for reservation flow (SCREEN_SPEC §3)`
4. `feat: implement OrderView reservation input/confirmation/result screens`
5. `test: add OrderController reservation flow tests (SPEC §3.3)`
6. `feat: implement OrderController reservation flow; wire sample_repo in main.py`
7. (선택) `docs: mark Phase 3 완료 in PLAN.md`

---

본 문서는 위 유저 답변을 모두 반영해 확정되었습니다. 구현(implementer)은 본 계획을 그대로 따르되,
세부 값에 대한 이견이 있으면 구현 착수 전 다시 확인 바랍니다.
