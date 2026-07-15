# SampleOrderSystem

반도체 시료 생산주문관리 시스템 — 가상의 반도체 회사 "S-Semi"를 위한 콘솔(CLI) 기반
시료 등록/주문/승인/생산/출고/모니터링 관리 애플리케이션입니다.

## 1. 체크리스트

본 프로젝트가 아래 5가지 주안점을 충족하는지에 대한 체크리스트입니다.

- [x] **1. `CLAUDE.md`, `PRD.md` 등의 문서 관리**
  - 루트 [`CLAUDE.md`](./CLAUDE.md): Claude Code 세션을 위한 저장소 가이드(개요/아키텍처/명령어/워크플로우)
  - [`docs/`](./docs) 디렉토리: [`PRD.md`](./docs/PRD.md)(제품 개요), [`SPEC.md`](./docs/SPEC.md)(기능/데이터 명세),
    [`SCREEN_SPEC.md`](./docs/SCREEN_SPEC.md)(화면 명세), [`PLAN.md`](./docs/PLAN.md)(Phase 로드맵),
    [`COMMIT_CONVENTION.md`](./docs/COMMIT_CONVENTION.md)(커밋 규칙), `Phase{N}-PLAN-*.md`(Phase별 상세 실행 계획,
    8개 전 Phase 작성 완료), `BUGFIX-*-PLAN.md`(Phase 완료 후 발견된 버그의 원인 분석/수정 계획) 8종+ 문서를
    체계적으로 관리
- [x] **2. Harness 도입**
  - `.claude/agents/` 아래 `orchestrator → project-manager → plan-manager → implementer → test-verifier
    /compliance-verifier`로 이어지는 전용 서브에이전트 하네스를 구성해, PLAN.md 기반 Phase 단위 개발
    (계획 승인 → RED/GREEN 구현 → 독립 검증 → 유저 리뷰 → 커밋)을 8개 Phase 전체에 일관되게 적용
  - `.claude/skills/`에 PoC에서 검증된 재사용 패턴(mvc-scaffold, json-persistence, data-monitor,
    dummy-data-generator, test-driven-development)을 스킬 문서로 정리해 재사용
- [x] **3. Test**
  - `pytest` 기반 단위/통합/E2E 테스트 **269개 전부 통과** (`uv run pytest -q`)
  - RED(실패 확인) → GREEN(최소 구현) TDD 절차를 모든 기능에 적용, 계산식/상태 전이/화면 포맷 등
    경계값까지 포함해 검증
  - `test-verifier` 서브에이전트가 매 Phase마다 독립적으로 테스트 스위트 통과 여부를 재확인
- [x] **4. Clean Code**
  - MVC 계층 분리(`models`/`views`/`controllers`/`storage`)로 관심사 분리, 순수 함수(FIFO 배분,
    생산 큐 계산, 모니터링 집계 등)를 별도 모듈로 분리해 부작용 없이 단위 테스트 가능하도록 설계
  - `compliance-verifier` 서브에이전트가 매 Phase마다 구현이 계획/명세 범위를 벗어나지 않는지
    (임의 기능 추가, 과도한 일반화 등) 별도로 검증
- [x] **5. Commit 이력**
  - [`COMMIT_CONVENTION.md`](./docs/COMMIT_CONVENTION.md)에 정의된 `test:` → `feat:`/`fix:` → `docs:` 순서를
    전 커밋에 일관 적용 (총 70개 커밋: `test` 24 / `feat` 19 / `docs` 18 / `fix` 4 / `chore` 4)
  - Phase별 전용 브랜치(`phase-{N}-{slug}`)에서 작업 후 순차적으로 `master`에 누적 병합, Phase 완료
    이후 발견된 버그는 `fix/{slug}` 브랜치에서 동일한 TDD 워크플로우로 수정 후 병합

## 2. 설치 방법 (Installation)

### 요구 사항

- Python 3.11 이상
- [`uv`](https://docs.astral.sh/uv/) (권장) — 없어도 `pyproject.toml`이 표준 PEP 621 형식이라
  시스템 Python + `pip install pytest pytest-mock` 조합으로도 동작합니다.

### uv 사용 (권장)

```bash
git clone <repository-url>
cd SampleOrderSystem
uv sync            # .venv 생성 및 의존성(pytest, pytest-mock) 설치, uv.lock 기준
```

### uv 없이 시스템 Python 사용

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install pytest pytest-mock
```

## 3. 사용 방법 (Usage)

### 콘솔 애플리케이션 실행

```bash
uv run python main.py
```

메인 메뉴에서 다음 하위 메뉴로 진입합니다.

| 메뉴 | 기능 |
|---|---|
| [1] 시료 관리 | 시료 등록 / 목록 조회 / 검색 |
| [2] 시료 주문 | 주문 등록 (예약, `RESERVED`) |
| [3] 주문 승인/거절 | FIFO 재고 배분에 따른 승인(`CONFIRMED`/`PRODUCING`) / 거절 |
| [4] 모니터링 | 상태별 주문 건수 집계, 시료별 재고 상태/잔여율 |
| [5] 생산 라인 | 생산 큐(FIFO) 현황, 현재 처리 중 작업/대기열 조회 |
| [6] 출고 처리 | `CONFIRMED` 주문 전량 출고(`RELEASE`) |
| [0] 종료 | 애플리케이션 종료 |

### 더미 데이터 생성 (수동/통합 테스트용)

재현 가능한 더미 Sample/Order/생산 큐 데이터를 생성합니다 (`--seed`로 동일 결과 재현 가능).

```bash
uv run dummydatagen --samples 5 --orders 40 --seed 1
```

주요 옵션: `--samples`(생성할 시료 종수), `--orders`(생성할 주문 건수), `--seed`(재현용 시드),
`--data-dir`(데이터 저장 경로, 기본 `./data`).

### 테스트 실행

```bash
uv run pytest -q            # 전체 테스트 실행 (269 passed)
uv run pytest tests/test_x.py -q   # 특정 테스트 파일만 실행
```

## 참고 문서

더 자세한 내용은 [`docs/`](./docs) 디렉토리와 [`CLAUDE.md`](./CLAUDE.md)를 참조하십시오.
