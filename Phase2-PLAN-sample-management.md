# Phase 2 PLAN: 시료 관리 (Sample Management)

> 상태: **확정 (유저 승인 완료)**
> 관련 문서: `PLAN.md` §Phase 2 / `SPEC.md` §3.2 / `SCREEN_SPEC.md` §2 / `COMMIT_CONVENTION.md`
> 브랜치: `phase-2-sample-management`
>
> 유저 답변 반영 이력: (1) 시료 검색은 이름 부분일치만 지원(ID 검색 미포함), (2) 목록
> 페이지네이션은 실제로 구현한다(SCREEN_SPEC.md §2 "...외 N종 [N] 다음페이지" 내비게이션),
> (3) 등록 입력값 오류 시 단순 에러 메시지 후 서브메뉴 복귀(재입력 반복 없음), (4) 시료 ID는
> 자유 형식 문자열로 별도 포맷 검증 없음.

## 1. Phase 목표

시료 등록 / 시료 목록 조회 / 시료 검색 3개 기능을 콘솔 화면(SCREEN_SPEC.md §2 포맷)으로 완성한다.
Phase 1에서 이미 구현된 `SampleRepository`(CRUD, `search_by_name`, `adjust_stock`)는 그대로
재사용하고, 이번 Phase에서는 `SampleController`/`SampleView`의 스텁을 실제 동작으로 채운다.

## 2. 현재 상태 확인 (Phase 1 산출물)

- `src/sample_order_system/models/sample.py`: `Sample` dataclass + `SampleRepository`가 **이미
  완전히 구현되어 있음** (create/list_all/get_by_id/search_by_name/update/adjust_stock/delete,
  `tests/test_sample_repository.py`로 검증됨). 이번 Phase에서 리포지토리 자체를 수정할 계획은
  없음(필요 시에만 최소 변경).
- `src/sample_order_system/controllers/sample_controller.py`: 스텁. `run()`이 "구현되지
  않았습니다" 메시지만 출력.
- `src/sample_order_system/views/sample_view.py`: 스텁. `show_message()`만 존재.
- `main.py`(`build_main_controller`)는 이미 `SampleController(sample_repo, SampleView())`
  형태로 배선되어 있어 생성자 시그니처를 바꾸지 않는 한 추가 배선 변경 불필요.
- `tests/test_main_controller.py`에 스텁 동작을 검증하는
  `test_stub_sample_controller_run_shows_placeholder_message` 테스트가 있음 — 이번 Phase에서
  `SampleController.run()`이 실제 메뉴 루프를 갖게 되므로 이 테스트는 더 이상 유효하지 않아
  제거/대체 필요.

## 3. 구현 범위

### 포함
1. **시료 등록** (SPEC.md §3.2, SCREEN_SPEC.md §2 하위 메뉴 [1])
   - 입력: 시료 ID, 이름, 평균 생산시간, 수율 (재고는 0으로 초기화 — SPEC에 등록 시 재고 입력
     언급 없음)
   - `SampleRepository.create()` 호출 → 성공 시 등록 결과 표시, 중복 ID 등 오류 시 에러 메시지
     표시 후 메뉴로 복귀
2. **시료 목록 조회** (SCREEN_SPEC.md §2 하위 메뉴 [2])
   - `SampleRepository.list_all()` 결과를 ID/시료명/평균 생산시간/수율/현재 재고 컬럼으로 표시,
     상단에 "총 N종" 표시
   - **페이지네이션 구현** (유저 확정): SCREEN_SPEC.md §2 예시("...외 7종  [N] 다음페이지")를
     실제 동작으로 구현한다. 상세 설계는 §3-1(페이지네이션 설계) 참조
3. **시료 검색** (SCREEN_SPEC.md §2 하위 메뉴 [3])
   - 이름 키워드 입력 → `SampleRepository.search_by_name()` 결과를 목록과 동일한 포맷(페이지네이션
     포함)으로 표시, 결과 없을 시 안내 메시지
4. 시료 관리 서브메뉴 루프: `[1] 시료 등록 [2] 시료 목록 [3] 시료 검색 [0] 뒤로`
   (SCREEN_SPEC.md §2 포맷 그대로)

### 제외
- 시료 수정/삭제 UI (SPEC.md §3.2에 없음; 리포지토리 메서드는 이미 있지만 이번 Phase 화면에서는
  노출하지 않음)
- `adjust_stock` 사용 (재고 증감은 Phase 4/5/6에서 주문 승인/생산/출고 로직이 호출)
- 시료 주문/승인/생산/출고/모니터링 등 다른 메뉴 (Phase 3 이후)
- 페이지 크기 변경 옵션, 이전 페이지("[P] 이전페이지") 이동, 페이지 번호 직접 점프 등은 이번
  Phase 범위 밖(SCREEN_SPEC.md §2 예시에 없는 기능이므로 추가하지 않음). "다음페이지"만 지원

### 3-1. 페이지네이션 설계 (유저 확정 사항 반영)

SCREEN_SPEC.md §2 예시 화면은 5건을 표시한 뒤 "...외 7종  [N] 다음페이지"를 보여준다. 이를 다음과
같이 구현한다.

- **페이지 크기(PAGE_SIZE)**: 5건 (SCREEN_SPEC.md §2 예시가 5행을 보여준 뒤 다음 페이지 안내를
  표시하므로 이 값을 그대로 채택). `SampleView`에 상수로 정의
- **페이지 상태 관리**: 목록/검색 결과 리스트 자체는 컨트롤러가 매 진입 시 리포지토리에서 새로
  가져오고(등록 등으로 갱신될 수 있으므로), 현재 페이지 인덱스(0-base `page`)는
  `SampleController`의 목록/검색 플로우 메서드 내부 로컬 변수로만 관리한다(별도 세션 상태를
  객체 필드로 유지하지 않음 — 화면을 나갔다가 다시 들어오면 항상 1페이지부터 시작)
- **화면 출력**: `SampleView.show_sample_list(samples, page, page_size)` 형태로 전체 리스트와
  현재 페이지 번호를 넘기면, view가 해당 페이지 슬라이스만 표시하고 "총 N종" 헤더를 출력.
  다음 페이지가 존재하면(`(page + 1) * page_size < len(samples)`) 하단에
  "...외 M종  [N] 다음페이지"를 표시(M = 남은 건수), 마지막 페이지면 해당 안내를 생략
- **입력 처리**: 목록/검색 화면 출력 후 `SampleView.prompt_list_navigation()`으로 사용자 입력을
  받는다.
  - 입력값이 `"n"`/`"N"`이고 다음 페이지가 존재하면 → `page += 1` 후 같은 화면 다시 출력(같은
    루프 반복)
  - 그 외 모든 입력(빈 문자열 포함, 마지막 페이지에서의 `"n"` 포함 — 이 경우 안내 문구 자체가
    표시되지 않았으므로 유효한 다음 동작이 없다고 보고) → 시료 관리 서브메뉴로 복귀(루프 종료)
  - 페이지 번호 직접 입력, 이전 페이지 이동은 지원하지 않음(§3 "제외" 참조)
- **검색 결과 페이지네이션**: 시료 목록과 동일한 `show_sample_list`/`prompt_list_navigation`을
  재사용해 검색 결과에도 동일한 페이지네이션을 적용한다

## 4. 예상 변경 파일

| 파일 | 변경 유형 | 내용 |
|---|---|---|
| `src/sample_order_system/views/sample_view.py` | 전면 재작성 | 등록/목록/검색 화면 출력(페이지네이션 포함) + 입력 수집 |
| `src/sample_order_system/controllers/sample_controller.py` | 전면 재작성 | 서브메뉴 루프 + 등록/목록/검색 플로우 + 페이지 인덱스 관리 |
| `tests/test_sample_view.py` | 신규 | 화면 출력 포맷 테스트 |
| `tests/test_sample_controller.py` | 신규 | 컨트롤러 플로우(리포지토리 연동 + Fake View) 테스트 |
| `tests/test_main_controller.py` | 수정 | 스텁 전용 테스트(`test_stub_sample_controller_run_shows_placeholder_message`) 제거 |
| `src/sample_order_system/models/sample.py` | 변경 없음(예정) | 기존 리포지토리 재사용 |
| `src/sample_order_system/main.py` | 변경 없음(예정) | 기존 배선 그대로 유지 |

## 5. 테스트 계획 (TDD RED → GREEN)

### 5-1. `tests/test_sample_view.py` (RED 1)
- `test_show_sample_list_prints_header_and_rows`: 시료 여러 개 → ID/이름/평균생산시간/수율/재고
  컬럼과 "총 N종" 헤더가 출력에 포함되는지 (capsys)
- `test_show_sample_list_prints_placeholder_when_empty`: 빈 목록일 때 안내 메시지
- `test_show_sample_list_shows_only_page_size_rows_and_next_page_hint`: 시료 6개 이상(PAGE_SIZE=5
  초과) 전달 시 1페이지에는 처음 5건만 표시되고, "...외 N종  [N] 다음페이지" 문구가 출력되는지
- `test_show_sample_list_omits_next_page_hint_on_last_page`: 마지막 페이지(더 이상 남은 건이 없는
  경우) 호출 시 "다음페이지" 문구가 출력되지 않는지
- `test_show_sample_list_shows_second_page_rows_when_page_index_1`: `page=1`로 호출 시 6~10번째
  항목이 표시되는지
- `test_show_registration_result_prints_confirmation`: 등록 성공 결과 출력 포맷 검증
- `test_show_registration_error_prints_message`: 중복 ID 등 에러 메시지 출력 검증
- `test_show_search_results_prints_matches`: 검색 결과 출력이 목록 포맷(페이지네이션 포함)과
  동일한지
- `test_show_search_results_prints_no_match_message`: 검색 결과 없음 안내
- `test_prompt_registration_input_collects_fields`: `monkeypatch`로 `input()` 시퀀스를 주입해
  시료 ID/이름/평균생산시간/수율 입력값을 dict로 수집하는지 검증
- `test_prompt_search_keyword_returns_keyword`: 검색 키워드 입력 수집
- `test_prompt_list_navigation_returns_raw_choice`: 목록/검색 화면 하단 입력을 그대로 반환하는지
  (`"n"`, `""`, 기타 값 모두 그대로 반환 — 해석은 컨트롤러 책임)
- `test_show_submenu_returns_choice`: 서브메뉴 출력 후 선택값 반환

### 5-2. `tests/test_sample_controller.py` (RED 2, GREEN 1 이후)
- `test_register_flow_creates_sample_and_shows_result`: 실제 `SampleRepository`(tmp_path) +
  `FakeSampleView`로 등록 플로우 실행 → 리포지토리에 저장되고 view에 결과 전달되는지
- `test_register_flow_shows_error_on_duplicate_id`: 중복 ID 등록 시 리포지토리 예외를 잡아
  view 에러 메시지 호출로 변환하는지 (예외가 컨트롤러 밖으로 전파되지 않음)
- `test_list_flow_passes_all_samples_and_page_0_to_view_initially`: 목록 조회 진입 시 `list_all()`
  결과 전체와 `page=0`이 view에 전달되는지
- `test_list_flow_advances_page_when_navigation_input_is_n_and_next_page_exists`: 시료가
  PAGE_SIZE보다 많고 view의 다음 입력이 `"n"`일 때, 다음 호출에서 `page=1`로 다시 표시되는지
  (`FakeSampleView.prompt_list_navigation`이 순차적으로 `["n", "0"]` 등을 반환하도록 스텁)
- `test_list_flow_returns_to_submenu_on_non_n_navigation_input`: 다음 입력이 `"n"`이 아니면
  즉시 서브메뉴로 복귀(추가 페이지 표시 호출 없음)하는지
- `test_list_flow_returns_to_submenu_when_n_pressed_on_last_page`: 마지막 페이지 상태에서 `"n"`
  입력이 와도 다음 페이지로 진행하지 않고 복귀하는지 (더 표시할 페이지 없음 가드)
- `test_search_flow_passes_matching_samples_and_page_0_to_view`: 키워드 검색 결과와 초기 페이지
  전달 확인
- `test_search_flow_passes_empty_list_when_no_match`: 결과 없음 케이스
- `test_search_flow_paginates_like_list_flow`: 검색 결과가 PAGE_SIZE보다 많을 때도 목록과 동일한
  페이지네이션 내비게이션이 동작하는지
- `test_run_loop_dispatches_submenu_choices_and_returns_on_0`: `[1]/[2]/[3]/[0]` 선택에 따라
  올바른 내부 메서드 호출 후 `[0]`에서 루프 종료

### 5-3. `tests/test_main_controller.py` (수정)
- `test_stub_sample_controller_run_shows_placeholder_message` 제거 (더 이상 유효하지 않은 스텁
  동작 검증). 나머지 디스패치 테스트(`RecordingSubController` 기반)는 Fake를 사용하므로 영향
  없음 — 그대로 유지.

## 6. 화면/CLI 인터랙션 흐름 (SCREEN_SPEC.md §2 기준)

```
[1] 시료 관리
 [1] 시료 등록   [2] 시료 목록   [3] 시료 검색   [0] 뒤로
 선택 > 1
---------------------------------------------------------------------
 시료 ID   > S-006
 시료명    > ...
 평균 생산시간(min/ea) > ...
 수율(0~1) > ...
---------------------------------------------------------------------
 등록 완료. (또는 오류 시 "이미 존재하는 시료 ID입니다" 등 메시지 후 서브메뉴로 복귀)
```

목록/검색 화면은 SCREEN_SPEC.md §2에 제시된 표 포맷(ID / 시료명 / 평균 생산시간 / 수율 / 현재
재고)을 그대로 따르며, 페이지네이션 흐름은 다음과 같다.

```
[1] 시료 관리
 [1] 시료 등록   [2] 시료 목록   [3] 시료 검색   [0] 뒤로
 선택 > 2
---------------------------------------------------------------------
 등록 시료 목록  (총 12종)

 ID      시료명                평균 생산시간   수율    현재 재고
 S-001   ...                   0.5 min/ea     0.92    480 ea
 ... (총 5행)

 ...외 7종   [N] 다음페이지
 선택 > N
---------------------------------------------------------------------
 (2페이지: 6~10번째 항목 표시)

 ...외 2종   [N] 다음페이지
 선택 > (아무 값, 예: 엔터 또는 0)
---------------------------------------------------------------------
 (시료 관리 서브메뉴로 복귀)
```

검색 화면([3])도 동일한 목록 렌더링/페이지네이션 로직을 재사용하며, 결과가 없을 경우 안내
메시지만 출력하고 페이지네이션 프롬프트 없이 바로 서브메뉴로 복귀한다.

## 7. 커밋 계획 (COMMIT_CONVENTION.md 순서)

1. `test: add SampleView console screen tests for register/list/search (SCREEN_SPEC §2)`
2. `feat: implement SampleView register/list/search console screens`
3. `test: add SampleController flow tests for register/list/search; drop obsolete stub assertion`
4. `feat: implement SampleController register/list/search flow (SPEC §3.2)`
5. (선택) `docs: mark Phase 2 완료 in PLAN.md`

## 8. Open Questions — 유저 답변 반영 결과 (해결됨)

1. **시료 검색 범위**: 이름 부분일치(`search_by_name`)만 지원. ID 검색은 포함하지 않음 — **확정**
2. **목록 페이지네이션**: 실제로 구현한다 — **확정**. 세부 설계는 §3-1 참조
   (PAGE_SIZE=5, `"n"` 입력으로만 다음 페이지 이동, 그 외 입력은 서브메뉴 복귀). PAGE_SIZE=5는
   SCREEN_SPEC.md §2 예시 화면(5행 표시 후 안내 문구)에서 그대로 도출한 값이며, 별도 유저 확인
   없이 합리적 기본값으로 채택함. 만약 다른 값을 원한다면 구현 전 알려주시기 바람
3. **등록 입력값 검증 수준**: 단순 에러 메시지 후 서브메뉴로 복귀(재입력 반복 없음) — **확정**
4. **시료 ID 형식 강제 여부**: 자유 형식 문자열, 별도 포맷 검증 없음 — **확정**

---

본 문서는 위 유저 답변을 모두 반영해 확정되었습니다. 구현(implementer)은 본 계획을 그대로 따르되,
PAGE_SIZE 등 세부 값에 대한 이견이 있으면 구현 착수 전 다시 확인 바랍니다.
