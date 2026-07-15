# Phase 7 계획: 모니터링

> 상태: **확정 (유저 승인 완료)**
> 관련 문서: `PLAN.md` (Phase 7 섹션) / `SPEC.md` §3.5 / `SCREEN_SPEC.md` §5 /
> `.claude/skills/data-monitor/SKILL.md`

## 1. Phase 목표

`[4] 모니터링` 메뉴에서 (1) 상태별 주문 건수 집계와 (2) 시료별 재고 상태(여유/부족/고갈) +
잔여율을 조회하는 기능을 구현한다. `data-monitor` 스킬의 주문 집계 로직/구조는 그대로
재사용하고, 스킬 문서에 PoC placeholder로 명시된 재고 판정식(`STOCK_CAPACITY` 고정값
기반)은 SPEC.md §3.5의 공식(주문 총합 기반, 분모 하한 500)으로 전량 대체한다.

## 2. 구현 범위

### 포함
- `[4] 모니터링` 서브메뉴: `[1] 주문량 확인`, `[2] 재고량 확인`, `[0] 뒤로`
  (기존 `sample_controller`의 서브메뉴 루프 패턴과 동일한 구조)
- 주문량 확인: 상태별(`RESERVED`/`CONFIRMED`/`PRODUCING`/`RELEASE`) 건수 집계, `REJECTED` 제외
  (0건인 상태도 표시), `PRODUCING` 행에 "← 생산라인 대기" 주석 표시
- 재고량 확인: 등록된 시료 각각에 대해 재고 수량, 상태 라벨(`[여유]`/`[부족]`/`[고갈]`),
  잔여율(막대 그래프 + %) 표시
- 재고량 확인 목록에도 Phase 2 `SampleController`/`SampleView` (시료 목록) 및 Phase 4
  `ApprovalController` (승인 대기 목록)와 동일한 페이지네이션 패턴(`PAGE_SIZE = 5`,
  `[N] 다음페이지`, `prompt_list_navigation()`으로 `n`/`N` 입력 처리)을 적용한다 (유저 확정
  사항 — §8 참조)
- 순수 계산 로직(`order_counts_by_status`, `order_total_for_sample`, `stock_status`,
  `remaining_pct`, `stock_report`)을 컨트롤러/뷰와 분리된 모듈로 작성해 단위 테스트 가능하게 함
  (data-monitor 스킬의 "`--once` 처럼 순수 함수로 분리" 구조를 재사용, 단 폴링 루프 자체는
  이번 Phase 범위에 포함하지 않음 — 아래 "제외" 참조)

### 제외
- `data-monitor` 스킬에 언급된 독립 CLI(`python -m datamonitor.cli --interval N` 폴링 루프)는
  이식하지 않는다. 본 프로젝트는 단일 콘솔 메뉴 애플리케이션(`main.py`)이므로, 모니터링 화면은
  `[4]` 메뉴 진입 시 1회 스냅숏을 출력하는 형태로 구현한다 (스킬의 `--once` 모드에 해당하는 부분만
  채용). 실시간 자동 갱신(폴링) UX는 SCREEN_SPEC.md §5에 명시되어 있지 않으므로 이번 Phase에서
  구현하지 않는다.
- 메인 메뉴 요약 정보(`등록 시료 종수`/`총 재고`/`전체 주문 건수`/`생산라인 대기 건수`) 갱신은
  이미 Phase 1에서 `MainView.build_summary()`로 구현되어 있으며, Phase 8에서 최종 통합 예정이다.
  이번 Phase에서는 손대지 않는다.
- 생산 큐 상세 조회(대기 목록, 진행률 등)는 Phase 5 `production_controller`/`production_view`의
  책임이며 본 Phase에서 재구현하지 않는다.

## 3. 관련 SPEC.md / SCREEN_SPEC.md 조항

- SPEC.md §3.5 (모니터링 기능 요구사항, 여유/부족/고갈 판정 기준, 잔여율 계산식)
- SPEC.md §5 규칙 4 (`REJECTED`는 이후 모든 집계·모니터링에서 제외)
- SCREEN_SPEC.md §5 (모니터링 화면: 서브메뉴, 상태별 건수 출력 포맷, 재고 현황 표 포맷)

## 4. 계산식 / 판정 기준 (SPEC.md §3.5 원문)

- **주문 총합**: 해당 시료에 대해 아직 출고되지 않은 유효 주문(`RESERVED` + `PRODUCING` +
  `CONFIRMED`) 수량의 합
- 재고 == 0 → 무조건 **고갈** (주문 총합과 무관)
- 0 < 재고 < 주문 총합 → **부족**
- 재고 ≥ 주문 총합 → **여유**
- **잔여율(%)** = 재고 수량 / `max(500, 주문 총합)` × 100

- 주문량 확인 집계 대상 상태: `RESERVED`, `CONFIRMED`, `PRODUCING`, `RELEASE` (이 4개 고정 순서로
  표시, `REJECTED`는 카운트에도 표시에도 포함하지 않음 — 0건 상태도 표시는 유지)

### 화면 표시 규칙 (유저 확정, §8 Open Questions 답변 반영)

- **막대 그래프 채움 칸 수**: `filled = min(10, round(remaining_pct / 10))` — 10칸 만점 기준
  반올림, 100%를 넘는 값은 10칸으로 clamp. 빈 칸은 `10 - filled`.
- **잔여율 100% 초과 시**: `remaining_pct` 값 자체(내부 계산/반환값)는 클램핑하지 않고 실제
  계산값(예: 182.0)을 그대로 유지한다. 화면에 출력하는 퍼센트 숫자도 실제 값(예: `182%`)을
  그대로 표시하되, **막대 그래프만** 위 규칙대로 10칸으로 clamp한다.
- **표시 자릿수**: `remaining_pct()` 함수 자체는 `round(x, 1)`로 소수 1자리 값을 반환한다.
  화면 출력(`show_stock_report`) 시에는 SCREEN_SPEC §5 예시와 동일하게 정수로 반올림해
  표시한다 (예: 내부값 `95.9` → 화면 표시 `96%`).

## 5. data-monitor 스킬 재사용/교체 매핑

| 스킬 원본 | 처리 |
|---|---|
| `order_counts_by_status` (`TRACKED_ORDER_STATUSES` 고정 리스트, REJECTED 제외) | **그대로 재사용** — SPEC §3.5 규칙과 정확히 일치 |
| `--once` / 폴링 루프 CLI 구조 | **부분 재사용**: "이미 로드된 데이터에 대한 순수 함수" 아이디어만 채용, 별도 CLI/폴링 루프는 미구현 (§2 제외 참조) |
| `summary_dashboard` (메인 화면 요약용) | 이번 Phase 범위 아님 (Phase 8에서 필요시 `MainView.build_summary()`와 통합 검토) |
| `STOCK_CAPACITY = 100`, `LOW_STOCK_RATIO = 0.2` 기반 `_stock_status`/`remaining_pct` | **전량 교체** — SPEC.md §3.5 공식(`order_total_for_sample` 기반, 분모 하한 500)으로 대체 |
| 스킬 문서의 `stock_status`/`remaining_pct`/`order_total_for_sample` 참조 구현 | 그대로 채용 (스킬 문서 자체가 이미 SPEC 공식으로 교체된 버전을 제시하고 있음) |

## 6. 예상 변경 파일 목록

### 신규
- `src/sample_order_system/models/monitoring_stats.py`
  - `TRACKED_ORDER_STATUSES = ["RESERVED", "CONFIRMED", "PRODUCING", "RELEASE"]`
  - `order_counts_by_status(orders) -> dict[str, int]`
  - `order_total_for_sample(sample_id, orders) -> int`
  - `stock_status(stock: int, order_total: int) -> str` (`"여유"`/`"부족"`/`"고갈"`)
  - `remaining_pct(stock: int, order_total: int) -> float`
  - `stock_report(samples, orders) -> list[dict]` (시료별 `{sample, stock, status, remaining_pct}`
    조합, `samples` 순서를 그대로 유지)
- `tests/test_monitoring_stats.py`
- `tests/test_monitoring_controller.py`
- `tests/test_monitoring_view.py`

### 수정 (기존 스텁 대체)
- `src/sample_order_system/controllers/monitoring_controller.py`
  - `PAGE_SIZE = 5` (Phase 2 `SampleController.PAGE_SIZE`와 동일한 페이지 크기 관례)
  - `run()`: `[1]`/`[2]`/`[0]` 서브메뉴 루프 (기존 `SampleController.run()` 패턴과 동일 구조)
  - `_order_count_flow()`: `order_counts_by_status` 호출 → 뷰 전달 (단건 화면, 페이지네이션 없음)
  - `_stock_report_flow()`: `stock_report` 호출 → `SampleController._paginate()`와 동일한
    페이지네이션 루프(`view.show_stock_report(report, page, PAGE_SIZE)` 반복 호출,
    `view.prompt_list_navigation()`으로 `n`/`N` 입력 시 다음 페이지, 그 외 입력 시 서브메뉴로
    복귀)로 재고량 확인 목록을 출력
- `src/sample_order_system/views/monitoring_view.py`
  - `show_submenu() -> str`
  - `show_order_counts(counts: dict) -> None` (SCREEN_SPEC §5 포맷, `PRODUCING` 행에
    "← 생산라인 대기" 주석)
  - `show_stock_report(report: list[dict], page: int, page_size: int) -> None` (시료명/재고/상태/
    잔여율 막대 그래프, `SampleView._print_sample_table`과 동일한 슬라이싱 방식으로 `page`/
    `page_size`에 해당하는 구간만 출력하고 남은 건수가 있으면 `...외 N종   [N] 다음페이지` 표시)
  - `prompt_list_navigation() -> str` (`SampleView.prompt_list_navigation()`과 동일 시그니처 재사용)
  - `show_invalid()` 등 기존 다른 뷰와 동일한 보조 메서드

## 7. 테스트 개요 (TDD RED 단계에서 작성)

### `tests/test_monitoring_stats.py`
- `order_counts_by_status`
  - RESERVED/CONFIRMED/PRODUCING/RELEASE 각 상태가 섞인 주문 목록 → 각 카운트 정확히 집계
  - `REJECTED` 주문이 섞여 있어도 집계에 영향 없음 (제외됨을 확인)
  - 특정 상태의 주문이 0건이어도 결과 dict에 해당 키가 `0`으로 존재 (누락 아님)
  - 빈 주문 목록 → 모든 상태 0건
- `order_total_for_sample`
  - `RESERVED` + `PRODUCING` + `CONFIRMED` 상태의 동일 sample_id 주문 수량만 합산
  - `RELEASE`, `REJECTED` 상태 주문은 합산에서 제외
  - 다른 sample_id 주문은 합산에서 제외
  - 해당 시료에 대한 유효 주문이 없으면 0
- `stock_status` 경계값
  - 재고 0, 주문 총합 0 → "고갈" (재고 0 우선 규칙)
  - 재고 0, 주문 총합 > 0 → "고갈"
  - 재고 1, 주문 총합 0 → "여유" (재고 ≥ 주문 총합)
  - 재고 == 주문 총합(둘 다 양수) → "여유" (경계 포함)
  - 재고 == 주문 총합 - 1 (재고 < 주문 총합) → "부족"
  - 재고 > 주문 총합 → "여유"
- `remaining_pct`
  - 주문 총합이 500 미만인 경우 분모는 500으로 고정 (예: 재고 480, 주문 총합 200 → 480/500*100=96.0)
  - 주문 총합이 500 이상인 경우 분모는 주문 총합 그대로 (예: 재고 250, 주문 총합 1000 → 25.0)
  - 재고 0 → 0.0
  - 잔여율이 100%를 초과할 수 있는 경우(재고가 분모보다 큰 경우) 클램핑 없이 실제 값 반환 검증
    (예: 재고 910, 주문 총합 200 → 910/500*100=182.0, 함수 반환값은 182.0 그대로)
- `stock_report`
  - 여러 시료 + 여러 주문 조합에서 시료별 `{sample_id/name, stock, status, remaining_pct}`가
    정확히 산출되고, 입력 `samples` 리스트 순서를 그대로 보존

### `tests/test_monitoring_controller.py`
- `[1]` 선택 → `order_repo.list_all()` 기반으로 `order_counts_by_status` 계산 후
  `view.show_order_counts(counts)` 호출 검증
- `[2]` 선택 → `sample_repo.list_all()` + `order_repo.list_all()` 기반으로 `stock_report` 계산 후
  첫 페이지(`page=0`)에 대해 `view.show_stock_report(report, 0, PAGE_SIZE)` 호출 검증
- `[2]` 선택 후 페이지네이션
  - 시료 수가 `PAGE_SIZE`(5) 이하일 때: `view.prompt_list_navigation()`에서 어떤 입력을 받아도
    다음 페이지 없이 서브메뉴로 복귀 (다음 페이지 존재 여부 판단 로직 검증)
  - 시료 수가 `PAGE_SIZE` 초과일 때: `prompt_list_navigation()`이 `"n"`/`"N"`을 반환하면
    `show_stock_report(report, 1, PAGE_SIZE)`로 다음 페이지 호출, 그 외 입력이면 루프 종료 후
    서브메뉴로 복귀 (Phase 4 `ApprovalController`/Phase 2 `SampleController`의 페이지네이션
    테스트와 동일한 케이스 구성)
  - 마지막 페이지에서는 `"n"`을 받아도 더 이상 다음 페이지로 진행하지 않음(범위 밖 페이지 방지)
- `[0]` 선택 → 서브메뉴 루프 종료 (`run()` 반환)
- 잘못된 입력 선택 시 루프 유지(다른 컨트롤러와 동일하게 재프롬프트 또는 안내 후 재루프)

### `tests/test_monitoring_view.py`
- `show_order_counts`: SCREEN_SPEC §5 포맷대로 4개 상태 라인 출력, `PRODUCING` 행에 "← 생산라인
  대기" 문자열 포함 여부
- `show_stock_report`: 시료명/재고/상태 라벨(`[여유]`/`[부족]`/`[고갈]`)/막대 그래프/퍼센트 포맷
  검증, 상태별 라벨 문자열 정확성
- `show_stock_report` 페이지네이션
  - `page`/`page_size` 인자에 따라 해당 구간의 시료만 출력됨을 검증 (`SampleView._print_sample_table`
    슬라이싱과 동일한 방식)
  - 남은 시료가 있을 때 `...외 N종   [N] 다음페이지` 문구 출력, 없을 때 미출력
  - 빈 목록일 때 "등록된 시료가 없습니다" 류의 안내 문구 출력 (다른 뷰와 동일한 관례)
- 막대 그래프 렌더링: `filled = min(10, round(pct/10))` 규칙에 따른 채움/빈 블록 개수 검증
  - 경계값: 0%, 50%(5칸), 80%(8칸), 44%(반올림 4칸), 6%(반올림 1칸), 100%(10칸),
    100% 초과(182% 등, 10칸으로 clamp, 퍼센트 숫자 표시는 182% 그대로)

## 8. Open Questions — 유저 확정 결과 (2026-07-15)

모든 항목 유저 확인 완료. 아래 결정 사항은 §4 "화면 표시 규칙"과 §2/§6/§7에 반영되어 있다.

1. **막대 그래프 채움 칸 수**: `round(pct / 10)`, 10칸으로 clamp — 제안대로 확정.
2. **잔여율 100% 초과 시 표시**: `remaining_pct` 반환값/화면 퍼센트 숫자는 클램핑 없이 그대로
   표시, 막대 그래프만 10칸으로 clamp — 제안대로 확정.
3. **소수점 표시 자릿수**: 내부 계산 함수는 소수 1자리(`round(x, 1)`) 유지, 화면 출력은 정수로
   반올림 표시 — 제안대로 확정.
4. **재고량 확인 목록 페이지네이션**: (기본 제안이었던 "페이지네이션 없이 전체 출력"과 다르게)
   **구현한다.** Phase 2 `SampleController`/`SampleView` 시료 목록 및 Phase 4 승인 대기 목록과
   동일한 페이지네이션 패턴(`PAGE_SIZE = 5`, `prompt_list_navigation()`으로 `n`/`N` 처리,
   `...외 N종   [N] 다음페이지` 문구)을 `[2] 재고량 확인` 화면에도 실제로 적용 — §2/§6/§7에
   구체 반영됨.

## 9. 참고: 기존 스텁 파일

- `src/sample_order_system/controllers/monitoring_controller.py` (현재 `>> 모니터링 기능은 아직
  구현되지 않았습니다.` 메시지만 출력하는 스텁)
- `src/sample_order_system/views/monitoring_view.py` (현재 `show_message`만 존재하는 스텁)

두 파일 모두 이번 Phase에서 실제 구현으로 대체된다.
