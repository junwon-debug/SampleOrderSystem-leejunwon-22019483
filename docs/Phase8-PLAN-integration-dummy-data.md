# Phase 8 실행 계획: 메인 메뉴 통합 + 더미 데이터 생성기

> 상태: **확정 (유저 승인 완료)** — 2026-07-15 유저 승인 완료
> 관련 로드맵: [`PLAN.md`](./PLAN.md) Phase 8 / 관련 SPEC: [`SPEC.md`](./SPEC.md) §3.1
> 관련 스킬: `.claude/skills/dummy-data-generator/SKILL.md`
> 관련 화면: `SCREEN_SPEC.md` §1 (메인 메뉴)

## 1. Phase 목표

Phase 1~7 산출물 위에서 (1) 메인 메뉴 요약 정보(`MainView.build_summary()`)가 실제 데이터를
정확히 반영하는지 최종 점검/보완하고, (2) 모든 하위 메뉴([1]~[6]) 진입점이 실제 기능에 연결되어
있음을 코드/통합 테스트로 최종 검증하며, (3) 수동/통합 테스트용 더미 Sample/Order(및 생산 큐)
데이터를 재현 가능하게 생성하는 CLI를 추가한다. 본 프로젝트의 마지막 Phase로서, 전체 화면 간
흐름(시료 등록 → 주문 → 승인 → 생산 → 출고)이 실제로 이어져 동작함을 end-to-end 테스트로
못박는다.

## 2. 사전 조사 결과 (코드베이스 현황)

- `src/sample_order_system/main.py`(`build_main_controller`)를 확인한 결과, `[1]`~`[6]` 모든
  하위 컨트롤러(`SampleController`, `OrderController`, `ApprovalController`,
  `MonitoringController`, `ProductionController`, `ReleaseController`)가 **이미 실제 구현체로
  연결되어 있다.** Phase 1의 스텁은 각 Phase(2~7)에서 실제 로직으로 대체 완료된 상태이며, 스텁
  잔존 코드는 발견되지 않았다.
- `MainView.build_summary()`(Phase 1 산출물)는 이미 `등록 시료 종수`(`len(sample_repo.list_all())`),
  `총 재고`(`sum(s.stock ...)`), `전체 주문 건수`(`len(order_repo.list_all())`)를 실제 값으로
  계산하고 있다. 나머지 하나, **"생산 대기 건수"는 현재 `PRODUCING` 상태 주문 건수로 계산**되고
  있다(`producing_count`). 이는 Phase 1 시점에는 "생산 큐 모델이 아직 없어 임시로 근사한 값"이었으나,
  Phase 4/5에서 실제 `ProductionQueueRepository`(`data/production_queue.json`, WAITING/IN_PROGRESS
  상태를 갖는 큐 엔트리)가 도입되었다. "생산 대기 건수"를 (a) 여전히 `PRODUCING` 주문 건수로
  유지할지, (b) 실제 생산 큐 엔트리(WAITING + IN_PROGRESS) 건수로 바꿀지 재확인한 결과, 유저는
  (a) 기존 유지로 확정했다(§7 참조) — `MainView.build_summary()`는 이번 Phase에서 변경하지 않는다.
- 더미 데이터 생성기는 아직 코드베이스에 존재하지 않는다(`dummydata` 관련 디렉토리/파일 없음).
  스킬 문서(`dummy-data-generator/SKILL.md`)는 `samples.json`/`orders.json` 2개 파일만 다루던
  PoC 시절 설계이며, 현재 실제 시스템은 `data/production_queue.json`이라는 3번째 파일을 갖는다.
  더미로 생성된 `PRODUCING` 주문에 대응하는 생산 큐 엔트리가 없으면, 더미 데이터로 `[5] 생산라인
  조회` 메뉴를 열었을 때 "대기 중인 주문"이 텅 비어 보이는 불일치가 생긴다 — 유저 확인 결과 확장
  하기로 확정(§7 참조).
- `models/order_id.py`의 `next_order_id(existing_order_ids, today)`가 이미 `ORD-YYYYMMDD-XXXX`
  포맷 채번 로직을 실제 시스템 코드로 제공하고 있으므로, 더미 생성기는 이를 재사용해 로직 중복을
  피한다 — 유저 확인 결과 "오늘 날짜만 사용"으로 확정(§7 참조).

## 3. 구현 범위

### 포함

1. **메인 메뉴 요약 정보 최종 점검/보완**
   - `MainView.build_summary()`의 "생산 대기 건수"는 기존 정의(`PRODUCING` 상태 주문 건수)를 그대로
     유지한다(유저 확정, §7 참조) — 코드 변경 없음, 회귀 테스트로만 재확인.
   - 그 외 3개 항목(시료 종수/총 재고/전체 주문 건수)도 이미 올바르게 구현되어 있으므로 변경하지
     않는다.

2. **하위 메뉴 진입점 회귀 검증**
   - 신규 기능 추가가 아니라, `MainController`가 `[1]`~`[6]` 각각을 올바른 실제 컨트롤러로
     디스패치하는지에 대한 기존 테스트(`tests/test_main_controller.py`)를 재확인하고, 필요 시
     end-to-end 시나리오(§3-4)로 보강한다.

3. **더미 데이터 생성기 CLI 신규 구현** (`dummy-data-generator` 스킬 기반)
   - 순수 함수 계층(`src/sample_order_system/dummydata/generator.py`)
     - `next_sample_id(existing_samples) -> str` — `S-001`, `S-002` ... 형식, 기존 최대 번호
       다음부터 연속 채번
     - `generate_samples(count, existing_samples, rng) -> list[dict]` — 필드 범위는 스킬 문서
       그대로: `avg_production_time_min` uniform(0.1, 1.0) 소수 2자리, `yield` uniform(0.7, 0.99)
       소수 3자리, `stock` randint(0, 1000)
     - `generate_orders(count, samples_pool, existing_orders, rng, today) -> list[dict]` —
       `quantity` randint(1, 500), `status` 가중 랜덤(RESERVED 25% / REJECTED 5% / PRODUCING 25% /
       CONFIRMED 20% / RELEASE 25%), `sample_id`는 `samples_pool`(기존 + 신규 전체)에서 선택,
       `order_id`는 `models/order_id.py`의 `next_order_id`를 그대로 재사용해 오늘 날짜 기준으로
       채번(유저 확정 — §7 참조), `samples_pool`이 비어 있으면 `[]` 반환(가드)
     - `generate_production_queue_entries(orders, samples_by_id, rng) -> list[dict]` (신규 확장,
       유저 확정 — §7 참조) — `generate_orders`가 만든 `PRODUCING` 상태 주문마다 대응하는
       `WAITING` 상태 `ProductionQueueEntry`를 하나씩 생성(`shortage_qty`/`actual_production_qty`는
       주문 수량과 해당 시료 수율 기반으로 단순 계산, 실제 재고 정합성까지는 보장하지 않음 — §4
       "제외" 참조)
     - 모든 함수는 `random.Random(seed)` 인스턴스를 인자로 전달받아 사용(전역 `random` 모듈 직접
       사용 금지, 스킬 문서의 재현성 원칙 그대로 준수)
   - CLI 계층(`src/sample_order_system/dummydata/cli.py`)
     - `argparse` 기반, 플래그: `--samples`(기본 0), `--orders`(기본 0), `--data-dir`(기본 `data`),
       `--seed`(기본 `None`)
     - 기존 `samples.json`/`orders.json`/`production_queue.json`을 로드 → 신규 레코드를 append →
       저장(항상 append, 덮어쓰지 않음 — 스킬 문서 원칙)
   - `pyproject.toml`에 `[project.scripts] dummydatagen = "sample_order_system.dummydata.cli:main"`
     엔트리포인트를 등록한다(유저 확정 — §7 참조), `uv run dummydatagen --samples 12 --orders 36
     --seed 42` 형태로 실행 가능하게 한다.

4. **전체 화면 간 흐름 통합 테스트**
   - 실제 컨트롤러/리포지토리를 조합해(뷰만 페이크/모의 입력으로 대체) 아래 end-to-end 시나리오를
     검증:
     - 재고 충분 시나리오: 시료 등록 → 주문 등록(`RESERVED`) → 승인(재고 충분 → 즉시 `CONFIRMED`)
       → 출고(`RELEASE`) → 재고 최종 반영 확인
     - 재고 부족 시나리오: 시료 등록(재고 부족) → 주문 등록 → 승인(`PRODUCING` 전환 + 생산 큐 등록)
       → `ProductionLineService.process()`를 시간 진행시켜 생산 완료 시뮬레이션 → FIFO 원칙에 따른
       `PRODUCING → CONFIRMED` 전환 확인 → 출고(`RELEASE`) 확인
     - 거절 시나리오: `RESERVED` 주문 거절(`REJECTED`) → 이후 승인/생산/출고 대상 및 모니터링 집계
       대상에서 제외됨을 확인
     - `MainController.run()`이 `[1]`~`[6]` 각 선택 시 정확히 대응 컨트롤러의 `run()`을 호출하고
       `[0]`에서 루프를 종료하는지에 대한 통합 관점 재확인(기존 `test_main_controller.py`에 이미
       있다면 신규 작성 대신 참조만 하고 중복 작성하지 않음)

### 제외

- 각 개별 화면의 신규 기능/UI 변경 — Phase 2~7에서 이미 완성되었으며, 본 Phase는 통합 점검과 더미
  데이터 생성기 추가만 다룬다.
- 더미 데이터의 완전한 비즈니스 규칙(FIFO 재고 배분 원칙, SPEC §3.4.1) 정합성 보장 — 스킬 문서에
  명시된 대로 더미 생성기는 스키마에 맞는 랜덤 데이터를 생성하는 도구이며, 예를 들어 `PRODUCING`
  주문의 실제 재고 수치가 SPEC §3.4.1 공식과 정확히 맞아떨어지는 것까지 보장하지는 않는다. 이는
  실제 컨트롤러 흐름(승인 메뉴 등)을 통해 데이터를 넣을 때만 보장되는 성질이며, 더미 생성기는 어디까지나
  수동/화면 테스트용 "그럴듯한" 시드 데이터 제공이 목적임을 명확히 한다.
- 동시 CLI 실행에 대한 파일 잠금 등 동시성 보강 — 스킬 문서의 "known limitation"을 그대로 계승한다
  (단일 사용자 콘솔 앱 가정과 일치).
- 생산 큐 폴링/실시간 갱신, 모니터링 대시보드 자동 갱신 등 — Phase 7에서 이미 범위 제외로 확정된
  사항을 재론하지 않는다.

## 4. 관련 SPEC.md / SCREEN_SPEC.md 조항

- SPEC.md §3.1 (메인 메뉴 요약 정보 및 하위 메뉴 진입점)
- SCREEN_SPEC.md §1 (메인 메뉴 배너/요약/메뉴 레이아웃)
- `.claude/skills/dummy-data-generator/SKILL.md` 전체 (CLI 형태, append 원칙, ID 채번 규칙, 필드
  값 범위, 재현성, 알려진 한계)

## 5. 예상 변경 파일 목록

### 신규
- `src/sample_order_system/dummydata/__init__.py`
- `src/sample_order_system/dummydata/generator.py`
- `src/sample_order_system/dummydata/cli.py`
- `tests/test_dummy_data_generator.py`
- `tests/test_dummy_data_cli.py`
- `tests/test_end_to_end_flow.py`

### 수정
- `pyproject.toml` — `[project.scripts] dummydatagen` 엔트리포인트 추가 (유저 확정)

### 변경하지 않음 (유저 확정)
- `src/sample_order_system/views/main_view.py`, `tests/test_main_view.py` — "생산 대기 건수"는
  기존 정의(`PRODUCING` 주문 건수)를 그대로 유지하기로 확정했으므로 수정하지 않는다.

### 변경 없음 (조사 결과 이미 완성 확인)
- `src/sample_order_system/controllers/main_controller.py`, `src/sample_order_system/main.py` —
  하위 컨트롤러 디스패치는 이미 전부 실제 구현으로 연결되어 있어 수정 불필요 예상. 통합 테스트
  작성 중 누락이 발견되면 이 계획 문서를 갱신하고 유저에게 알린다.

## 6. 테스트 개요 (TDD RED 단계에서 그대로 사용)

### `tests/test_dummy_data_generator.py`
- `next_sample_id`
  - 기존 시료 없음 → `S-001`
  - 기존 최대 번호가 `S-007`일 때 → 다음은 `S-008`
  - 번호 형식이 아닌 기존 id가 섞여 있어도 무시하고 정상 채번
- `generate_samples`
  - 개수만큼 생성, 각 필드 타입/범위 검증(`avg_production_time_min` 0.1~1.0 소수 2자리, `yield`
    0.7~0.99 소수 3자리, `stock` 0~1000 정수)
  - id가 기존 시료와 겹치지 않고 연속 채번됨
- `generate_orders`
  - 개수만큼 생성, `quantity` 1~500 범위, `status`가 5개 값 중 하나
  - `sample_id`가 `samples_pool`(기존+신규) 범위 내에서만 선택됨
  - `order_id`가 `ORD-YYYYMMDD-XXXX` 포맷이며 기존 주문과 겹치지 않고 같은 날짜 내 연속 채번
    (`models/order_id.next_order_id` 재사용 검증)
  - `samples_pool`이 비어 있으면 빈 리스트 반환 (예외 없음)
- `generate_production_queue_entries` (유저 확정 — 구현 포함)
  - `PRODUCING` 상태 주문 각각에 대해 정확히 하나의 `WAITING` 큐 엔트리 생성
  - `RESERVED`/`REJECTED`/`CONFIRMED`/`RELEASE` 상태 주문에는 큐 엔트리가 생성되지 않음
  - 생성된 엔트리의 `order_id`/`sample_id`가 원본 주문과 일치
- `--seed` 재현성
  - 동일 `seed`로 두 번 생성 시 (신규 레코드만 비교) 완전히 동일한 결과
  - `seed`가 다르면 (통계적으로) 다른 결과가 나올 수 있음(비결정적 케이스는 스모크 수준만 확인)
- append 라운드트립
  - 기존 파일에 이미 레코드가 있는 상태에서 생성 실행 시, 기존 레코드가 보존된 채 새 레코드만
    추가되어 저장됨(전체 덮어쓰기 아님)

### `tests/test_dummy_data_cli.py`
- 플래그 파싱: `--samples`, `--orders`, `--data-dir`, `--seed` 각각의 기본값/커스텀값 반영 확인
- `--data-dir`로 지정한 임시 디렉토리에 `samples.json`/`orders.json`/`production_queue.json`이
  생성/갱신됨
- 두 번 연속 실행 시 레코드가 누적됨(초기화되지 않음)
- `--samples 0 --orders N`처럼 시료가 하나도 없는 상태에서 주문만 요청 시 에러 없이 빈 주문 목록
  처리(스킬 문서의 빈 pool 가드와 일치)

### `tests/test_end_to_end_flow.py`
- 재고 충분 시나리오: 시료 등록(`SampleRepository.create`, 재고 충분) → `OrderController`로 주문
  등록 → `ApprovalController`로 승인(즉시 `CONFIRMED` 확인) → `ReleaseController`로 출고 →
  최종 상태 `RELEASE`, 재고가 출고 수량만큼 정확히 차감됨을 확인
- 재고 부족 시나리오: 시료 등록(재고 부족) → 주문 등록 → 승인(`PRODUCING` 전환 + 생산 큐 등록 확인)
  → `ProductionLineService.process(now=...)`를 미래 시각으로 반복 호출해 생산 완료 시뮬레이션 →
  FIFO 원칙에 따라 `PRODUCING → CONFIRMED` 자동 전환 확인 → 출고까지 완료 확인
- 거절 시나리오: `RESERVED` 주문을 `ApprovalController`로 거절 → `REJECTED` 확인 → 이후
  `MonitoringController`의 주문량 집계에 포함되지 않음을 확인 → 이후 승인/거절 대상 목록에도
  나타나지 않음 확인
- `MainController` 전체 메뉴 순회: 페이크 뷰로 `"1"→"2"→"3"→"4"→"5"→"6"→"0"` 순서를 입력시켜
  각 하위 컨트롤러의 `run()`이 정확히 한 번씩 호출되고 `[0]`에서 루프가 종료됨을 확인 (기존
  `test_main_controller.py`에 동등한 테스트가 이미 있는지 우선 확인 후, 없으면 이 파일에 추가하고
  있으면 중복 작성하지 않음)

### `tests/test_main_view.py`
- "생산 대기 건수" 정의는 변경하지 않으므로(유저 확정), 기존 테스트를 그대로 유지한다. 본 Phase의
  end-to-end 테스트(`tests/test_end_to_end_flow.py`)에서 `MainView.build_summary()`가 승인/생산/
  출고 흐름 전반에 걸쳐서도 계속 일관되게 값을 계산하는지 회귀 관점으로만 추가 확인한다.

## 7. Open Questions — 유저 확정 결과 (2026-07-15)

모든 항목 유저 확인 완료. 아래 결정 사항은 §2/§3/§5/§6에 반영되어 있다.

1. **"생산 대기 건수"의 정의**: 현재 구현(`PRODUCING` 상태 주문 건수 기준) **유지** — 제안대로 확정.
   `MainView`/`MainView.build_summary()`는 이번 Phase에서 변경하지 않는다.
2. **더미 생성기의 `production_queue.json` 확장 여부**: **확장한다.** `generate_production_queue_entries`
   함수를 포함해, 더미로 생성된 `PRODUCING` 상태 주문마다 대응하는 `WAITING` 상태 생산 큐 엔트리를
   함께 생성한다 — 제안대로 확정.
3. **CLI 실행 방식**: `pyproject.toml`에 `[project.scripts] dummydatagen = "sample_order_system.dummydata.cli:main"`
   엔트리포인트를 **등록한다** — 제안대로 확정.
4. **더미 주문의 날짜 범위**: 더미 주문은 모두 **생성 실행 시점의 오늘 날짜**로만 생성하고, 기존
   `models/order_id.next_order_id` 함수를 그대로 재사용한다 — 제안대로 확정.

## 8. 커밋 계획 (COMMIT_CONVENTION.md 순서 반영, 세부 순서는 implementer가 조정)

1. `test: add pure dummy-data generator tests (sample/order id continuation, field ranges, seed reproducibility)` →
   `feat: implement dummy Sample/Order generator functions`
2. `test: add production-queue dummy entry generation tests` →
   `feat: generate matching production-queue entries for dummy PRODUCING orders`
3. `test: add dummy-data-generator CLI tests (flag parsing, append behavior)` →
   `feat: implement dummydatagen CLI` + `chore: register dummydatagen console script in pyproject.toml`
4. `test: add end-to-end order lifecycle integration tests` — 통합 테스트만으로 GREEN이면 구현 변경
   없이 test 커밋만 남긴다. 만약 통합 테스트 작성 중 실제 누락(예: 하위 메뉴 디스패치 오류)이
   발견되면 그 시점에 별도 `fix`/`feat` 커밋으로 대응하고 본 계획 문서를 갱신한다.
5. `docs: update PLAN.md Phase 8 status to complete`

각 test/feat 쌍은 `test-driven-development` 스킬의 RED(유저 검토) → GREEN → REVIEW(유저 승인) →
commit 사이클을 따른다. 이는 구현 단계(implementer)의 책임이며, 본 계획 문서는 그 사이클에서
사용할 목표/테스트 목록을 미리 정의하는 역할만 한다.
