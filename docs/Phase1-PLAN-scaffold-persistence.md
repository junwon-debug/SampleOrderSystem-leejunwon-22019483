# Phase 1 실행 계획: 프로젝트 스캐폴딩 + 데이터 계층

> 상태: **승인됨 (확정)** — 2026-07-15 유저 승인 완료
> 관련 로드맵: [`PLAN.md`](./PLAN.md) Phase 1 / 관련 SPEC: [`SPEC.md`](./SPEC.md) §2, §4, §5
> 관련 스킬: `.claude/skills/mvc-scaffold/SKILL.md`, `.claude/skills/json-persistence/SKILL.md`

## 1. Phase 목표

콘솔 MVC 패키지 골격(메뉴 항목은 스텁)과, JSON 파일 기반 원자적 저장소 위에 구현된
Sample/Order 데이터 모델 + Repository + 상태 전이 검증 로직을 구축하여, 이후 모든 Phase(2~8)가
이 기반 위에서 실제 비즈니스 로직만 채워 넣을 수 있도록 한다.

## 2. 구현 범위

### 포함
- 패키지 구조 생성 (`src/sample_order_system/` 하위 models/views/controllers, `main.py`)
- `pyproject.toml` (uv 기반), 최소 의존성(pytest) 설정 — TDD 대상 아닌 설정 파일이므로 테스트 없이 구성
- `storage.py`: 원자적 JSON 파일 저장소 (`JsonFileStore`) — tmp 파일 + `os.replace` 패턴
- `models/sample.py`: `Sample` dataclass + `SampleRepository` (CRUD, `adjust_stock`, `search_by_name`)
- `models/order.py`: `Order` dataclass + `OrderStatus` + `OrderRepository` (CRUD,
  `list_by_status`, `transition_status`)
- `main.py`: composition root + `MainController` 디스패치 골격 (메뉴 [1]~[6], [0] 종료 — 각
  하위 컨트롤러는 스텁으로 "미구현" 메시지만 반환)
- 6개 하위 View/Controller 페어의 **빈 스켈레톤 파일**만 생성 (클래스/메서드 시그니처 존재, 내부는
  `pass` 또는 "Phase N에서 구현 예정" 스텁). 실제 로직은 각 담당 Phase에서 채움.

### 제외
- 시료 등록/조회/검색, 주문 생성, 승인/거절 FIFO 판단, 생산 큐 처리, 출고, 모니터링의 **실제 비즈니스
  로직** — 각각 Phase 2~7에서 구현
- 더미 데이터 생성기 (Phase 8)
- 생산 큐 항목(Production Queue Entry, SPEC §4.3) 자체 데이터 모델/Repository — 이 Phase에서는
  Order/Sample 모델만 다룬다. 생산 큐는 Phase 4/5에서 별도로 설계한다 (Open Question 1 참조).

## 3. 관련 SPEC.md / SCREEN_SPEC.md 섹션

- SPEC.md §2, §2.1: 주문 상태 정의 및 상태 전이도 → `transition_status` 검증 로직에 반영
- SPEC.md §4.1, §4.2: Sample/Order 데이터 모델 필드
- SPEC.md §5: 비즈니스 규칙 요약 (규칙 1, 2, 5, 7, 8, 9는 이번 Phase의 상태 전이 테이블에 직접
  반영. 규칙 3, 6은 FIFO 배분 로직으로 Phase 4/5에서 구현하며, 이번 Phase는 그 로직이 호출할
  `adjust_stock`/`transition_status` 기반만 준비)
- SCREEN_SPEC.md §1(메인 메뉴): `main.py`/`MainController`의 메뉴 구조·요약 정보 표시 자리만 마련
  (요약 수치 계산 로직은 스텁 — 실제 집계는 Phase 8에서 완성)

## 4. 패키지/폴더 구조

```
SampleOrderSystem/
  pyproject.toml
  main.py                              # 진입점 (src.sample_order_system.main:main 호출)
  src/
    sample_order_system/
      __init__.py
      main.py                          # composition root (build_main_controller, main())
      models/
        __init__.py
        sample.py                      # Sample dataclass + SampleRepository
        order.py                       # Order dataclass + OrderStatus + OrderRepository
      storage/
        __init__.py
        json_store.py                  # JsonFileStore (원자적 저장)
      views/
        __init__.py
        main_view.py
        sample_view.py
        order_view.py
        approval_view.py
        monitoring_view.py
        production_view.py
        release_view.py
      controllers/
        __init__.py
        main_controller.py
        sample_controller.py
        order_controller.py
        approval_controller.py
        monitoring_controller.py
        production_controller.py
        release_controller.py
  data/                                 # JSON 데이터 파일 저장 위치 (gitignore 대상)
    .gitkeep
  tests/
    test_json_store.py
    test_sample_repository.py
    test_order_repository.py
    test_main_controller.py
  .gitignore                           # data/*.json, __pycache__, .venv 등
```

- 루트 `main.py`는 `python main.py` / `uv run python main.py`로 실행 가능하도록 하는 얇은 래퍼이며,
  실제 조립 로직은 `src/sample_order_system/main.py`에 둔다 (스킬 문서의 composition root 패턴 준수).
- `data/` 디렉토리는 `.gitignore`로 JSON 산출물을 제외하되, 디렉토리 존재를 위해 `.gitkeep`만 커밋.

## 5. Sample / Order 데이터 모델 필드 정의

### 5.1 Sample (`models/sample.py`)

| 필드 (dataclass 속성) | JSON 키 | 타입 | 비고 |
|---|---|---|---|
| `id` | `id` | `str` | 고유, 예: `S-001` |
| `name` | `name` | `str` | 시료명 |
| `avg_production_time_min` | `avg_production_time_min` | `float` | min/ea |
| `yield_` | `yield` | `float` | 0~1. 속성명은 `yield_`(예약어 회피), JSON 키는 `yield` |
| `stock` | `stock` | `int` | 현재 재고 수량, 0 이상 |

`to_dict()` / `from_dict()` 메서드로 dataclass ↔ JSON dict 변환 (JSON 키는 위 표의 `JSON 키` 컬럼
그대로 사용).

### 5.2 Order (`models/order.py`)

| 필드 (dataclass 속성) | JSON 키 | 타입 | 비고 |
|---|---|---|---|
| `order_id` | `order_id` | `str` | 고유, 포맷 `ORD-YYYYMMDD-XXXX` (실제 발급 로직은 Phase 3에서 구현. 이 Phase의 Repository는 `order_id`를 인자로 받아 저장만 하며 형식을 강제하지 않음 — Open Question 2 참조) |
| `sample_id` | `sample_id` | `str` | Sample.id 참조 |
| `customer_name` | `customer_name` | `str` | 고객명 |
| `quantity` | `quantity` | `int` | 주문 수량, 1 이상 |
| `status` | `status` | `str` | `OrderStatus` Enum 값 문자열 |
| `created_at` | `created_at` | `str` (ISO 8601) | 접수 일시 |

SPEC §4.2는 "등록/처리 관련 일시(접수, 승인, 생산완료, 출고 등)"를 요구하지만, 승인/생산완료/출고
시각 필드는 각 이벤트가 실제로 발생하는 Phase(3.4/3.6/3.7)에서 `update()`를 통해 추가하는 편이
자연스럽다고 판단하여 이번 Phase에서는 `created_at`만 필수 필드로 두고 나머지는 Open Question으로
남긴다 (Open Question 3).

### 5.3 OrderStatus

```python
class OrderStatus(str, Enum):
    RESERVED = "RESERVED"
    REJECTED = "REJECTED"
    PRODUCING = "PRODUCING"
    CONFIRMED = "CONFIRMED"
    RELEASE = "RELEASE"
```

## 6. 상태 전이 규칙 명세

SPEC.md §2.1 및 §5(규칙 5, 7, 8, 9)를 그대로 반영한 전이 테이블:

```python
TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.RESERVED:  {OrderStatus.CONFIRMED, OrderStatus.PRODUCING, OrderStatus.REJECTED},
    OrderStatus.PRODUCING: {OrderStatus.CONFIRMED},
    OrderStatus.CONFIRMED: {OrderStatus.RELEASE},
    OrderStatus.REJECTED:  set(),
    OrderStatus.RELEASE:   set(),
}
```

- `OrderRepository.transition_status(order_id, new_status)`: 현재 상태를 조회 → `TRANSITIONS`에서
  허용 여부 확인 → 허용되지 않으면 `ValueError` 발생 → 허용되면 상태 갱신 후 저장.
- 이 Phase에서는 "언제 CONFIRMED vs PRODUCING으로 갈지"를 결정하는 FIFO 배분 로직(SPEC §3.4.1)은
  구현하지 않는다. `transition_status`는 순수하게 "이 전이가 허용되는가"만 검증하며, 호출 여부/시점
  결정은 Phase 3/4/5의 컨트롤러/서비스 책임이다.

## 7. Repository 인터페이스 설계

### 7.1 `JsonFileStore` (`storage/json_store.py`)

```python
class JsonFileStore:
    def __init__(self, path: Path) -> None: ...
    def load(self) -> list[dict]: ...
    def save(self, records: list[dict]) -> None: ...
```

- 생성자에서 부모 디렉토리 생성, 파일 없으면 빈 리스트로 초기화.
- `load()`: 파일 없음/빈 파일 → `[]`, 손상된 JSON → `ValueError` 발생.
- `save()`: `.tmp` 파일에 쓰고 `fsync` 후 `os.replace()`로 원자적 교체.
- `threading.Lock`으로 프로세스 내 동시 접근 직렬화.

### 7.2 `SampleRepository` (`models/sample.py`)

```python
class SampleRepository:
    def __init__(self, store: JsonFileStore) -> None: ...
    def create(self, name: str, avg_production_time_min: float, yield_: float,
               stock: int = 0, id: str | None = None) -> Sample: ...
    def list_all(self) -> list[Sample]: ...
    def get_by_id(self, sample_id: str) -> Sample | None: ...
    def search_by_name(self, keyword: str) -> list[Sample]: ...
    def update(self, sample_id: str, **fields) -> Sample: ...
    def adjust_stock(self, sample_id: str, delta: int) -> Sample: ...  # 결과가 음수면 ValueError
    def delete(self, sample_id: str) -> bool: ...
```

### 7.3 `OrderRepository` (`models/order.py`)

```python
class OrderRepository:
    def __init__(self, store: JsonFileStore) -> None: ...
    def create(self, sample_id: str, customer_name: str, quantity: int,
               order_id: str | None = None, status: OrderStatus = OrderStatus.RESERVED,
               created_at: str | None = None) -> Order: ...
    def list_all(self) -> list[Order]: ...
    def get_by_id(self, order_id: str) -> Order | None: ...
    def list_by_status(self, status: OrderStatus) -> list[Order]: ...
    def transition_status(self, order_id: str, new_status: OrderStatus) -> Order: ...
    def delete(self, order_id: str) -> bool: ...   # 내부/테스트 편의용, 메뉴에서는 노출하지 않음
```

- `create()`의 `id`/`order_id` 중복 검사는 선형 스캔(`any(...)`)으로 충분 (PoC와 동일 수준).

## 8. `main.py` 디스패치 골격 설계

```python
# src/sample_order_system/main.py
def build_main_controller() -> MainController:
    sample_repo = SampleRepository(JsonFileStore(DATA_DIR / "samples.json"))
    order_repo = OrderRepository(JsonFileStore(DATA_DIR / "orders.json"))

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

- `MainController.run()`: 루프를 돌며 `MainView`로 메뉴 출력 → 입력 받아 `[1]`~`[6]`은 해당
  하위 컨트롤러의 진입 메서드(예: `sample_controller.run()`) 호출, `[0]`이면 루프 종료.
- 이번 Phase의 각 하위 컨트롤러(`SampleController` 등)는 생성자와 `run()` 메서드만 존재하고,
  `run()`은 "[기능명]은 아직 구현되지 않았습니다" 같은 placeholder만 View를 통해 출력한다 (실제 로직
  없음 — Phase 2~7에서 구현 예정 부분에 대한 스텁).
- `MainView`는 SCREEN_SPEC.md §1의 배너/메뉴 레이아웃을 출력하되, 요약 수치(등록 시료 종수, 총 재고,
  전체 주문 건수, 생산라인 대기 건수)는 이번 Phase에서 `sample_repo`/`order_repo`로부터 실제 집계
  가능한 항목(시료 종수=len(list_all()), 총 재고=sum(stock), 전체 주문 건수=len(list_all()))은 바로
  계산하되, "생산라인 대기 건수"는 생산 큐 모델이 아직 없으므로 0 또는 PRODUCING 상태 주문 건수로
  임시 대체한다 (Open Question 4).

## 9. 테스트 전략 (TDD RED 대상 목록)

`test-driven-development` 스킬에 따라 아래 순서로 기능 단위 RED → GREEN → REVIEW 사이클을 반복한다.
(fixture 파일은 `tests/` 아래, 실제 파일 I/O는 `tmp_path` pytest fixture로 임시 디렉토리 사용.)

### 9.1 `tests/test_json_store.py` (스토리지 계층)
1. `test_missing_file_bootstraps_empty_list` — 파일이 없을 때 `load()`가 `[]` 반환하고 파일이 생성됨
2. `test_save_then_load_round_trip` — 저장한 레코드를 그대로 다시 읽어옴
3. `test_no_leftover_tmp_file_after_save` — `save()` 이후 `.tmp` 파일이 남아있지 않음
4. `test_load_raises_on_corrupted_json` — 손상된 JSON 파일을 읽으면 `ValueError`
5. `test_empty_file_loads_as_empty_list` — 빈 파일(0바이트)일 때 `[]` 반환

### 9.2 `tests/test_sample_repository.py`
6. `test_create_assigns_and_persists_sample` — `create()` 후 `list_all()`에 나타남
7. `test_create_rejects_duplicate_id` — 동일 `id`로 `create()` 시 예외
8. `test_get_by_id_returns_none_when_missing`
9. `test_search_by_name_returns_partial_matches`
10. `test_update_changes_fields_and_persists`
11. `test_adjust_stock_increases_and_decreases`
12. `test_adjust_stock_raises_when_result_negative` — 재고가 음수가 되는 조정 시 `ValueError`
13. `test_delete_removes_sample`
14. `test_repository_reads_previously_saved_records_after_restart` — 새 Repository 인스턴스가
    이전에 저장된 데이터를 그대로 읽음 (재시작 지속성)

### 9.3 `tests/test_order_repository.py`
15. `test_create_order_defaults_to_reserved_status`
16. `test_create_rejects_duplicate_order_id`
17. `test_list_by_status_filters_correctly`
18. `test_transition_reserved_to_confirmed_succeeds`
19. `test_transition_reserved_to_producing_succeeds`
20. `test_transition_reserved_to_rejected_succeeds`
21. `test_transition_producing_to_confirmed_succeeds`
22. `test_transition_confirmed_to_release_succeeds`
23. `test_transition_producing_to_rejected_raises` — SPEC §5 규칙 9 검증
24. `test_transition_release_to_anything_raises` — RELEASE는 최종 상태
25. `test_transition_rejected_to_anything_raises` — REJECTED는 최종 상태
26. `test_transition_unknown_order_id_raises`

### 9.4 `tests/test_main_controller.py` (MVC 디스패치 골격)
27. `test_menu_choice_1_dispatches_to_sample_controller` — 페이크 View/서브컨트롤러로 `[1]` 선택 시
    `sample_controller.run()`이 호출됨을 검증 (실제 I/O 없음)
28. `test_menu_choice_0_exits_loop` — `[0]` 선택 시 `run()` 루프가 종료됨
29. `test_each_submenu_choice_dispatches_to_correct_controller` — `[2]`~`[6]` 각각이 올바른
    하위 컨트롤러로 라우팅되는지 parametrize로 검증 (동일 동작의 여러 입력이므로 parametrize 사용 적합)

> 스텁 컨트롤러/뷰 자체의 "미구현 안내 메시지 출력" 동작은 이번 Phase에서 최소 스모크 테스트만
> 둔다 (예: `sample_controller.run()`이 예외 없이 실행되고 view의 placeholder 메서드를 호출하는지
> 정도). 상세 화면 동작 테스트는 각 기능이 실제 구현되는 Phase에서 작성한다.

## 10. 예상 변경 파일 목록

**신규 생성**
- `pyproject.toml`
- `main.py`
- `.gitignore`
- `data/.gitkeep`
- `src/sample_order_system/__init__.py`
- `src/sample_order_system/main.py`
- `src/sample_order_system/models/__init__.py`
- `src/sample_order_system/models/sample.py`
- `src/sample_order_system/models/order.py`
- `src/sample_order_system/storage/__init__.py`
- `src/sample_order_system/storage/json_store.py`
- `src/sample_order_system/views/__init__.py`
- `src/sample_order_system/views/main_view.py`
- `src/sample_order_system/views/sample_view.py`
- `src/sample_order_system/views/order_view.py`
- `src/sample_order_system/views/approval_view.py`
- `src/sample_order_system/views/monitoring_view.py`
- `src/sample_order_system/views/production_view.py`
- `src/sample_order_system/views/release_view.py`
- `src/sample_order_system/controllers/__init__.py`
- `src/sample_order_system/controllers/main_controller.py`
- `src/sample_order_system/controllers/sample_controller.py`
- `src/sample_order_system/controllers/order_controller.py`
- `src/sample_order_system/controllers/approval_controller.py`
- `src/sample_order_system/controllers/monitoring_controller.py`
- `src/sample_order_system/controllers/production_controller.py`
- `src/sample_order_system/controllers/release_controller.py`
- `tests/test_json_store.py`
- `tests/test_sample_repository.py`
- `tests/test_order_repository.py`
- `tests/test_main_controller.py`

## 11. 커밋 계획 (COMMIT_CONVENTION.md 순서 반영)

1. `docs: add Phase 1 plan for scaffold and persistence layer` (본 문서, 승인 후)
2. `chore: scaffold project structure with pyproject.toml and package skeleton` — 폴더/빈 파일
   구조, `pyproject.toml` (TDD 대상 아닌 설정성 변경이므로 test 없이 chore로 우선 커밋)
3. `test: add atomic JSON file store tests` → `feat: implement atomic JSON file store`
4. `test: add sample repository CRUD tests` → `feat: implement Sample model and SampleRepository`
5. `test: add order repository and status-transition tests` → `feat: implement Order model, OrderStatus, and OrderRepository`
6. `test: add main controller dispatch tests` → `feat: implement MVC scaffold with stub sub-controllers and main dispatch loop`

각 test/feat 쌍은 test-driven-development 스킬의 RED(유저 검토) → GREEN → REVIEW(유저 승인) →
commit 사이클을 따른다. 이는 구현 단계(implementer)의 책임이며, 본 계획 문서는 그 사이클에서
사용할 목표/테스트 목록을 미리 정의하는 역할만 한다.

## 12. Open Questions — 유저 승인으로 확정됨 (2026-07-15)

1. **생산 큐(Production Queue Entry, SPEC §4.3) 모델의 위치**: **확정** — 이번 Phase에서는 전혀
   다루지 않는다. Phase 4/5에서 처음부터 설계한다.
2. **`order_id` 포맷 강제 시점**: **확정** — Repository는 포맷을 강제하지 않는다. `ORD-YYYYMMDD-XXXX`
   포맷 생성/검증은 Phase 3의 주문 등록 컨트롤러 책임이며, `OrderRepository.create()`는 전달받은
   `order_id`를 그대로 저장한다.
3. **Order의 승인/생산완료/출고 일시 필드**: **확정** — 이번 Phase 스키마(`created_at`만 필수)에는
   포함하지 않는다. 각 이벤트가 실제 발생하는 Phase에서 `update(**fields)`로 자유롭게 추가한다.
4. **메인 메뉴 "생산라인 대기 건수" 임시 계산 방식**: **확정** — `PRODUCING` 상태 주문 건수로
   임시 계산한다.
5. **패키지 이름/uv 사용 여부**: **확정** — 패키지명 `sample_order_system`, `uv` 기반
   `pyproject.toml` 사용.
