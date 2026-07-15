# PLAN: 반도체 시료 생산주문관리 시스템 (SampleOrderSystem)

> 본 문서는 전체 개발 로드맵을 Phase 단위로 정의한 최상위 계획 문서입니다. `orchestrator` 에이전트가
> 이 문서를 읽어 Phase별 브랜치를 생성하고 `project-manager`를 배정합니다.
> 각 Phase의 상세 실행 계획(테스트 개요, 변경 파일 목록 등)은 Phase 시작 시 `plan-manager`가
> `Phase{N}-PLAN-*.md` 네이밍으로 별도 작성하며, 유저 승인 후 확정됩니다. **이 문서는 Phase의 목표와
> 범위, 순서, 브랜치명만 정의하며, 세부 구현 계획을 담지 않습니다.**
>
> 관련 문서: [`SPEC.md`](./SPEC.md) (기능/데이터 명세), [`SCREEN_SPEC.md`](./SCREEN_SPEC.md) (화면 명세),
> [`COMMIT_CONVENTION.md`](./COMMIT_CONVENTION.md) (커밋 규칙)

## 진행 원칙

- Phase는 **순차 진행**을 기본으로 한다. 각 Phase는 이전 Phase의 산출물(모델/저장소/화면 구조) 위에
  누적된다.
- 모든 Phase는 `test-driven-development` 스킬의 RED → GREEN → (검증) → user review → commit 순서를
  따른다.
- 각 Phase 완료 시 상태를 아래 표의 **상태** 열에 기록한다 (`대기` / `진행중` / `완료`).
- Phase 범위는 [`SPEC.md`](./SPEC.md)의 해당 섹션을 그대로 따른다. 이 문서에서 요구사항을 재정의하지
  않는다.

## Phase 로드맵

| # | Phase 이름 | 브랜치명 | 상태 | 의존 Phase |
|---|---|---|---|---|
| 1 | 프로젝트 스캐폴딩 + 데이터 계층 | `phase-1-scaffold-persistence` | 대기 | - |
| 2 | 시료 관리 | `phase-2-sample-management` | 대기 | 1 |
| 3 | 시료 주문 (예약) | `phase-3-order-reservation` | 대기 | 2 |
| 4 | 주문 승인/거절 (FIFO 재고 배분) | `phase-4-order-approval` | 대기 | 3 |
| 5 | 생산 라인 (생산 큐 처리 + FIFO 전환) | `phase-5-production-line` | 대기 | 4 |
| 6 | 출고 처리 | `phase-6-release` | 대기 | 5 |
| 7 | 모니터링 | `phase-7-monitoring` | 대기 | 6 |
| 8 | 메인 메뉴 통합 + 더미 데이터 생성기 | `phase-8-integration-dummy-data` | 완료 | 7 |

---

## Phase 1. 프로젝트 스캐폴딩 + 데이터 계층

**목표**: 콘솔 MVC 골격과 JSON 파일 기반 원자적 저장소를 구성해 이후 모든 Phase가 의존할 기반을
마련한다.

**범위**:
- `mvc-scaffold` 스킬 기반 패키지 구조, `main.py` 컨트롤러 디스패치 골격 (메뉴 항목은 껍데기만—실제
  기능은 각 Phase에서 채움)
- `json-persistence` 스킬 기반 원자적 JSON 저장, `SampleRepository`/`OrderRepository` CRUD,
  `transition_status` 상태 전이 검증 (SPEC.md §2 상태 전이도 / §5 비즈니스 규칙 반영)
- Sample/Order 데이터 모델 정의 (SPEC.md §4)

**제외**: 실제 메뉴 로직(시료 등록/주문/승인 등)의 비즈니스 규칙 구현은 각 해당 Phase에서 진행.

**관련 문서**: SPEC.md §2, §4, §5 / `.claude/skills/mvc-scaffold/SKILL.md` / `.claude/skills/json-persistence/SKILL.md`

---

## Phase 2. 시료 관리

**목표**: 시료 등록/목록 조회/검색 기능을 구현한다.

**범위**: SPEC.md §3.2 (시료 등록, 시료 목록 조회, 시료 검색), 관련 화면(SCREEN_SPEC.md §2)

**관련 문서**: SPEC.md §3.2 / SCREEN_SPEC.md §2

---

## Phase 3. 시료 주문 (예약)

**목표**: 주문 담당자가 시료·수량·고객명으로 주문을 등록하는 기능을 구현한다.

**범위**: SPEC.md §3.3 (주문번호 `ORD-YYYYMMDD-XXXX` 발급, 등록 즉시 `RESERVED` 상태, 이 단계에서는
재고 확인 없음), 관련 화면(SCREEN_SPEC.md §3)

**관련 문서**: SPEC.md §3.3 / SCREEN_SPEC.md §3

---

## Phase 4. 주문 승인/거절 (FIFO 재고 배분)

**목표**: `RESERVED` 주문에 대한 승인/거절 처리와, 승인 시 SPEC.md §3.4.1의 FIFO 재고 배분 원칙에
따른 `CONFIRMED`/`PRODUCING` 자동 분기를 구현한다.

**범위**: SPEC.md §3.4, §3.4.1 (가용 재고/선행 미출고 수요 계산, 실 생산량 산출은 Phase 5 생산 큐
등록과 연동), 거절 처리 및 `PRODUCING` 전이 후 거절 불가 규칙, 관련 화면(SCREEN_SPEC.md §4)

**주의**: 이 Phase에서 "생산 큐 등록"까지는 구현하되(승인 시 부족분만큼 큐에 등록), 큐의 FIFO
소비/생산 완료 처리 자체는 Phase 5에서 구현한다. Phase 경계가 애매하면 plan-manager가 초안 작성 시
Open questions로 명시하고 유저 확인을 받는다.

**관련 문서**: SPEC.md §3.4, §3.4.1 / SCREEN_SPEC.md §4

---

## Phase 5. 생산 라인 (생산 큐 처리 + FIFO 전환)

**목표**: 단일 생산 라인의 FIFO 생산 큐 처리, 실 생산량/총 생산 시간 계산, 생산 완료 시 재고 반영과
SPEC.md §3.4.1 원칙에 따른 `PRODUCING → CONFIRMED` 순차 전환을 구현한다.

**범위**: SPEC.md §3.6 (계산식: 실 생산량 = `ceil(부족분/수율)`, 총 생산 시간 = `평균 생산시간 * 실
생산량`), 현재 처리 중 작업 표시, 대기 큐 목록(FIFO 순) 표시, 관련 화면(SCREEN_SPEC.md §6)

**관련 문서**: SPEC.md §3.6, §3.4.1 / SCREEN_SPEC.md §6

---

## Phase 6. 출고 처리

**목표**: `CONFIRMED` 상태 주문에 대한 출고 처리(전량 출고, 부분 출고 없음)를 구현한다.

**범위**: SPEC.md §3.7 (출고 시 `RELEASE` 전환, 출고 수량/처리 일시 기록), 관련 화면(SCREEN_SPEC.md §7)

**관련 문서**: SPEC.md §3.7 / SCREEN_SPEC.md §7

---

## Phase 7. 모니터링

**목표**: 상태별 주문 건수 집계와 시료별 재고 상태(여유/부족/고갈) 판정, 잔여율 계산을 구현한다.

**범위**: SPEC.md §3.5 (REJECTED 집계 제외, 재고==0→고갈 무조건, 잔여율 = 재고/max(500,주문총합)×100),
`data-monitor` 스킬의 재사용 가능 부분(주문 집계, 폴링 CLI 형태) 활용 + 스킬 문서에 명시된 대로
재고 판정식은 PoC placeholder 대신 SPEC.md 공식으로 대체, 관련 화면(SCREEN_SPEC.md §5)

**관련 문서**: SPEC.md §3.5 / SCREEN_SPEC.md §5 / `.claude/skills/data-monitor/SKILL.md`

---

## Phase 8. 메인 메뉴 통합 + 더미 데이터 생성기

**목표**: 메인 메뉴 요약 정보(전체 시료 종수/총 재고/전체 주문 건수/생산 대기 건수)를 완성하고, 모든
하위 메뉴 진입점을 실제 기능과 연결한다. 수동/통합 테스트를 위한 더미 데이터 생성 CLI를 추가한다.

**범위**: SPEC.md §3.1 (메인 메뉴 요약 및 진입점), `dummy-data-generator` 스킬 기반 재현 가능한
더미 Sample/Order 데이터 생성 CLI, 전체 화면 간 흐름에 대한 통합 테스트(주문 등록 → 승인 →
(필요 시)생산 → 출고까지의 end-to-end 시나리오)

**관련 문서**: SPEC.md §3.1 / `.claude/skills/dummy-data-generator/SKILL.md`

---

## 변경 이력

- 최초 작성: 8개 Phase로 SPEC.md §3 기능 요구사항을 순차 매핑. Phase 4/5 경계(승인 시 큐 등록 vs
  큐 소비/생산완료 처리)는 Phase 4 plan-manager 초안 단계에서 유저 확인 필요.
