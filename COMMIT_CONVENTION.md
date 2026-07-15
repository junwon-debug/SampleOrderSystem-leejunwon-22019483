# 커밋 컨벤션 (Commit Convention)

> 본 문서는 4개 PoC(`consolemvc-poc`, `datamonitor-poc`, `datapersistence-poc`,
> `dummydatagenerator-poc`)에서 실제로 사용되어 검증된 커밋 관행을 표준화한
> 것입니다. 본 프로젝트(SampleOrderSystem) 및 향후 PoC/기능 개발에 동일하게
> 적용합니다. ([CRA_AI] Day3 과제 미션2 주안점 "5. Commit 이력" 대응)

## 1. 커밋 메시지 형식

```
<type>: <subject>

<body (선택)>
```

- **type**: 아래 §2 표에서 정의한 타입 중 하나. 소문자.
- **subject**: 무엇을 했는지 한 줄로 요약. 명령형(imperative)으로 작성
  (예: "add", "implement", "fix" — "added", "implements" 아님). 마침표 없이
  끝맺음. 50자 내외 권장.
- **body**: 필요한 경우에만 작성. "왜" 이 변경이 필요했는지, 어떤 트레이드오프를
  선택했는지를 설명. 한 줄당 72자 내외로 줄바꿈.
- **scope**: 현재까지의 PoC 커밋 이력에는 scope(`type(scope): ...`)가 사용되지
  않았음. 본 프로젝트에서도 scope는 선택 사항이며, 특정 화면/모듈로 범위를
  좁혀 표현하고 싶을 때만 사용한다 (예: `feat(order): ...`).
- **언어**: type/subject는 영어로 작성한다 (4개 PoC 모두 영어 커밋 메시지
  사용). 필요시 body에 한국어 설명을 덧붙이는 것은 허용한다.

## 2. 타입 (Type) 정의

| type | 의미 | 사용 예 (실제 PoC 커밋 이력) |
|---|---|---|
| `test` | 신규 테스트 추가 (TDD 원칙상 구현보다 먼저 커밋) | `test: add MVC layer tests for sample/order models, controllers, and main dispatch` |
| `feat` | 새로운 기능/코드 구현 | `feat: implement JSON file-backed persistence for Sample and Order (atomic writes + CRUD repositories)` |
| `fix` | 버그 수정 | `fix: guard adjust_stock against negative resulting stock` |
| `refactor` | 동작 변경 없는 코드 구조 개선 | `refactor: extract stock-status thresholds into constants` |
| `docs` | 문서 추가/수정 (README, PRD, SCREEN_SPEC 등) | `docs: add README` |
| `chore` | 빌드 설정, 의존성, gitignore 등 잡무성 변경 | `chore: add gitignore and uv lockfile` |
| `style` | 포맷팅 등 동작에 영향 없는 스타일 변경 | `style: apply consistent import ordering` |

> 참고: PoC 이력 중 `test-run: verify pytest suite passes (7/7); add gitignore
> and uv lockfile`처럼 `test`와 `chore` 성격이 섞인 커밋이 있었으나, 이는
> 되돌아보면 두 개의 커밋(`test: ...`, `chore: ...`)으로 분리했어야 한다.
> 본 프로젝트부터는 하나의 커밋이 하나의 관심사만 담도록 분리한다.

## 3. 커밋 순서: TDD 원칙 반영

4개 PoC 모두 아래 순서로 커밋되었으며, 본 프로젝트에서도 이 순서를 표준으로
따른다 (Claude Code의 `test-driven-development` skill과 정합):

```
1. test:  실패하는 테스트를 먼저 커밋 (구현 코드 없이 테스트만)
2. feat:  테스트를 통과시키는 최소 구현을 커밋
3. docs:  (해당 기능/모듈이 완결된 시점에) README 등 문서 커밋
```

기능 단위(예: "승인/거절 처리", "FIFO 재고 배분 로직")로 위 3단계를 반복한다.
하나의 거대한 커밋에 테스트와 구현을 함께 담지 않는다 — 리뷰 시 "왜 이 테스트가
필요했는가"와 "어떻게 구현했는가"를 분리해서 볼 수 있어야 한다.

## 4. 커밋 단위 (Granularity)

- 하나의 커밋은 하나의 논리적 변경만 포함한다 (한 화면, 한 기능, 한 버그 수정).
- 여러 화면/기능을 한 커밋에 묶지 않는다. 예를 들어 "주문 승인/거절"과
  "생산라인 조회"는 각각 별도의 test/feat 커밋 쌍으로 나눈다.
- 리팩터링은 기능 변경과 분리한다 (같은 커밋에 `feat`과 `refactor`를 섞지 않음).

## 5. 예시 (본 프로젝트 기준 시나리오)

```
test: define FIFO stock-reservation rules for order approval
feat: implement FIFO reservation logic in ApprovalController
test: define stock-status thresholds per SPEC.md §3.5
feat: replace placeholder stock-status formula with PRD-defined thresholds
docs: update SCREEN_SPEC.md monitoring screen with remaining-pct formula
fix: correct off-by-one in next_order_seq_for_date for cross-midnight orders
chore: pin pytest-cov version in pyproject.toml
```

## 6. 금지 사항

- `--no-verify`, `--no-gpg-sign` 등으로 커밋 훅/서명을 건너뛰지 않는다.
- `git commit --amend`는 아직 원격에 반영되지 않은 로컬 커밋을 정리할 때만
  사용하고, 이미 공유된(push된) 커밋은 새 커밋으로 이어서 수정한다.
- 의미 없는 커밋 메시지("fix", "update", "wip" 등 단독 사용)는 지양한다. 항상
  `<type>: <구체적인 내용>` 형식을 지킨다.
