# CLAUDE.md

이 파일은 이 저장소에서 작업하는 Claude Code(claude.ai/code)를 위한 가이드입니다.

## 프로젝트 개요

**SampleOrderSystem**은 가상의 반도체 회사 "S-Semi"를 위한 콘솔(CLI) 기반 시료
생산주문관리 시스템입니다. 시료 등록 → 주문 접수(예약) → 승인/거절(FIFO 재고 배분)
→ 생산(단일 라인 FIFO 큐) → 출고까지의 전체 흐름을 관리하며, 상태별 주문 집계와
재고 상태를 모니터링하는 기능을 제공합니다.

사용자는 **주문 담당자**(고객 요청을 받아 주문 입력)와 **생산 담당자**(시료 등록,
주문 승인/거절)로 한정되며, 별도의 인증/권한 관리는 두지 않습니다. 다중 생산 라인,
부분 출고/취소, 수율에 따른 불량 처리 등은 범위에서 제외됩니다.

## 필독 문서

작업 전 아래 문서를 목적에 맞게 참조하십시오.

| 문서 | 용도 |
|---|---|
| [`docs/PRD.md`](./docs/PRD.md) | 배경/목표/사용자 역할/범위 제외/기술 스택 개요 |
| [`docs/SPEC.md`](./docs/SPEC.md) | 기능/데이터 상세 명세 (상태 전이도, 비즈니스 규칙, 계산식 — **기능 구현 시 최우선 참조**) |
| [`docs/SCREEN_SPEC.md`](./docs/SCREEN_SPEC.md) | 화면 단위 콘솔 UI 명세 (출력 포맷을 문자 그대로 따라야 함) |
| [`docs/PLAN.md`](./docs/PLAN.md) | 8개 Phase 로드맵과 각 Phase의 브랜치명/범위/의존관계 |
| [`docs/COMMIT_CONVENTION.md`](./docs/COMMIT_CONVENTION.md) | 커밋 메시지 타입/순서(TDD: test→feat→docs)/단위 규칙 |
| `docs/Phase{N}-PLAN-*.md` | 각 Phase 착수 시 작성되는 상세 실행 계획(테스트 목록, 변경 파일, Open Questions) |
| `.claude/skills/*/SKILL.md` | PoC에서 검증된 재사용 패턴 (mvc-scaffold, json-persistence, data-monitor, dummy-data-generator) |

## 기술 스택 및 실행 명령

- Python 3.11+, 패키지/가상환경 관리는 `uv` 사용 (`pyproject.toml` PEP 621 형식이라
  uv 없이 `python -m pytest` 등으로도 동작 가능).
- 테스트: `pytest`, `pytest-mock`(시간 의존 로직의 `now_fn` 모킹에 사용)

```bash
uv sync                          # 의존성 설치 (.venv, uv.lock 생성)
uv run pytest -q                 # 전체 테스트 실행
uv run pytest tests/test_x.py -q # 특정 테스트 파일만 실행
uv run python main.py            # 콘솔 앱 실행 (메인 메뉴)
uv run dummydatagen --samples 5 --orders 40 --seed 1   # 더미 데이터 생성 CLI
```

## 아키텍처

`src/sample_order_system/` 아래 MVC 계층 구조 (`.claude/skills/mvc-scaffold/SKILL.md`
패턴 기반):

- `models/` — 데이터 모델(Sample, Order, ProductionQueueEntry)과 순수 로직
  (`order_id.py` 채번, `fifo_allocation.py` FIFO 재고 배분 판단,
  `production_line_service.py` 생산 큐 처리, `monitoring_stats.py` 집계/재고 판정식)
- `storage/` — `json_store.py`: 원자적(atomic) JSON 파일 저장소 (`.claude/skills/json-persistence/SKILL.md`)
  기반. `SampleRepository`/`OrderRepository`/`ProductionQueueRepository`가 CRUD와
  상태 전이(`transition_status`) 검증을 담당
- `views/` — 콘솔 출력 포맷 (docs/SCREEN_SPEC.md 문구를 그대로 구현해야 함)
- `controllers/` — 메뉴 라우팅과 플로우 제어. `MainController`가 최상위 디스패치
- `dummydata/` — 재현 가능한 더미 Sample/Order/생산큐 데이터 생성기(`generator.py`
  순수 함수 + `cli.py` argparse, `--seed`로 재현성 보장)
- 루트 `main.py`가 composition root (의존성 조립)

### 핵심 도메인 규칙 (docs/SPEC.md 요약, 상세는 반드시 docs/SPEC.md 원문 확인)

- **주문 상태 전이**: `RESERVED → {CONFIRMED, PRODUCING, REJECTED}` /
  `PRODUCING → {CONFIRMED}` / `CONFIRMED → {RELEASE}`. `REJECTED`/`RELEASE`는 종단
  상태이며, `PRODUCING` 전이 이후에는 거절 불가.
- **FIFO 재고 배분** (승인 시): 가용 재고로 즉시 충당 가능하면 `CONFIRMED`, 부족하면
  부족분만큼 생산 큐에 등록하고 `PRODUCING`.
- **생산 큐 처리**: 단일 생산 라인, FIFO. 실 생산량 = `ceil(부족분/수율)`, 단위
  하나당 평균 생산시간(`avg_production_time_min`)만큼 소요되며 단위가 완성될 때마다
  즉시 재고 반영 + 같은 시료의 `PRODUCING` 주문을 승인 순서(`Order.approved_at`)대로
  순회하며 충당 가능한 만큼만 순차 `CONFIRMED` 전환(캐스케이드, 중간에 부족하면 중단
  — 건너뛰기 금지).
- **출고**: `CONFIRMED` → `RELEASE` 전이 시점에 `Sample.stock`을 `order.quantity`만큼
  차감 (전량 출고만 지원, 부분 출고 없음).
- **모니터링**: 주문 총건수 집계 시 `REJECTED` 제외. 재고==0이면 무조건 "고갈".
  잔여율 = 재고 / max(500, 주문총합) × 100.

## 개발 워크플로우 (TDD + 다중 에이전트)

이 저장소는 `.claude/agents/`에 정의된 전용 서브에이전트 체인으로 Phase 단위
개발을 진행합니다: `orchestrator`(docs/PLAN.md 기반 Phase 브랜치 생성/배정) →
`project-manager`(단일 Phase 관리) → `plan-manager`(docs/Phase{N}-PLAN 초안 작성,
유저 승인 필수) → `implementer`(RED→GREEN) → `test-verifier`/`compliance-verifier`
(독립 검증) → 유저 리뷰 → 커밋.

- 각 Phase는 `phase-{N}-{slug}` 브랜치에서 진행되며 이전 Phase 브랜치 위에 순차
  누적됩니다(docs/PLAN.md 참조).
- 커밋은 항상 `test:` → `feat:` 순서(docs/COMMIT_CONVENTION.md 준수), 하나의 커밋은
  하나의 논리적 변경만 포함.
- 새 기능 구현 전 반드시 실패하는 테스트를 먼저 작성하고 실패를 확인한 뒤
  최소 구현으로 통과시킵니다 (`.claude/skills/test-driven-development/SKILL.md`).
