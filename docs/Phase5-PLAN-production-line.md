# Phase 5 PLAN: 생산 라인 (생산 큐 처리 + FIFO 전환)

> 상태: **확정 (유저 승인 완료) + 구현 후 편차 1건 반영·재승인 완료(v2.1)** — v1 대비 유저
> 피드백 4건 반영(§0), 구현 중 발견된 §5-1 cursor 편차 유저 재승인 완료(§5-1 노트 참조)
> 관련 문서: `PLAN.md` §Phase 5 / `SPEC.md` §3.6, §3.4.1, §4.3, §5(규칙 3,5,6) / `SCREEN_SPEC.md` §6 /
> `COMMIT_CONVENTION.md`
> 브랜치: `phase-5-production-line` (Phase 4 산출물 위에서 생성됨)
>
> 유저 답변 반영 이력: (1) 틱(process) 호출은 MainController.run() 루프마다 수행(기본안 채택),
> (2) 배속 옵션 없이 실제 분 단위 그대로 사용, 테스트는 pytest-mock의 mocker로 now_fn을 모킹,
> (3) 완료된 큐 항목은 DONE 보존이 아니라 즉시 삭제하고 대신 Order.approved_at 신규 필드로 승인
> 순서를 보존, (4) 큐 항목 완료는 실 생산량 전체가 한 번에 끝나는 것이 아니라 평균생산시간마다
> 단위(unit) 1개씩 완성되며 단위 완성마다 즉시 재고 반영 + FIFO 캐스케이드 확인을 수행하는 단위별
> (incremental) 모델로 확정. 이에 따른 파생 수정으로 ApprovalController의 queued_production_qty
> 계산을 잔여 수량 기준으로 수정하는 것도 포함해 승인됨.

## 0. v1 → v2 변경 이력 (유저 피드백 반영)

1. **틱(process) 호출 위치**: v1 기본안 그대로 확정 — `MainController.run()` 루프마다 매번
   `production_line_service.process()` 호출.
2. **진행 시간 스케일**: 배속 옵션 없이 실제 시간(분 단위) 그대로 사용. 테스트에서는 `now_fn`을
   `pytest-mock`의 `mocker` fixture로 모킹해 즉각 검증(§8, §10 참조). `pytest-mock`을 dev
   dependency로 추가.
3. **완료된 큐 항목 보존 방식**: v1의 "`status=DONE`으로 보존" 방식을 **폐기**하고 "완료 즉시 삭제"로
   변경. FIFO 캐스케이드 판단에 필요한 "동일 시료의 `PRODUCING` 주문 승인 순서"는 큐 항목이 아니라
   **`Order`에 신규 필드 `approved_at`을 추가**해 그 순서를 직접 보존하는 방식으로 재설계(§4-2, §5-3
   참조).
4. **캐스케이드 확인 시점**: v1의 "큐 항목(실 생산량 전체) 완료 시 한 번에 재고 반영 + 캐스케이드"
   모델을 **폐기**하고, "실 생산량을 구성하는 개별 단위(unit)가 `평균 생산시간`마다 하나씩 완성되며,
   단위 하나가 완성될 때마다 즉시 재고 +1 반영 + FIFO 캐스케이드 확인을 수행"하는 **단위별(incremental)
   생산 모델**로 전면 재설계(§4-1, §5 참조). 이에 따라 큐 항목 스키마에 `units_produced`(진행
   개수) 필드가 추가되고, 반대로 `status`는 `WAITING`/`IN_PROGRESS` 두 값으로 단순화된다(entry가
   완전히 소진되면 삭제되므로 `DONE` 상태 자체가 필요 없어짐).
5. **(파생 수정, Phase 4 코드 영향)**: 단위별 생산 모델에서는 큐 항목의 `actual_production_qty`가
   "이미 생산되어 재고에 반영된 단위"를 포함한 고정값이므로, Phase 4의
   `ApprovalController._process_order()`가 사용하는 `queued_production_qty`(해당 시료의 "앞으로
   추가될" 예정 생산량 합) 계산은 `actual_production_qty` 전체가 아니라 **아직 생산되지 않은 잔여
   수량**(`actual_production_qty - units_produced`)으로 고쳐야 정확하다. 이 수정은 Phase 5가 도입한
   단위별 모델이 유발하는 부작용이므로 이번 Phase 범위에 포함한다(§7 참조, `approval_controller.py`
   1개 메서드만 최소 수정).

## 1. Phase 목표

단일 생산 라인이 생산 큐(Phase 4에서 등록된 `ProductionQueueEntry`)를 FIFO로, 그리고 **실 생산량을
구성하는 개별 단위 하나하나를 시간에 맞춰(평균 생산시간마다 1개씩) 순차 생산**하도록 하고, 단위 하나가
완성될 때마다 (1) 재고를 1만큼 즉시 증가시키고 (2) SPEC.md §3.4.1의 FIFO 원칙에 따라 조건을 충족하는
`PRODUCING` 주문을 가장 이른 승인 순번부터 순차적으로 `CONFIRMED`로 전환하며 (3) SCREEN_SPEC.md §6
화면에 "현재 처리 중인 작업"과 "대기 중인 생산 큐 목록(FIFO 순)"을 표시한다.

## 2. 현재 상태 확인 (Phase 1~4 산출물)

- `models/production_queue.py`: `ProductionQueueEntry`가 `order_id`/`sample_id`/`shortage_qty`/
  `actual_production_qty`/`enqueued_at` 최소 필드만 가짐. `list_all()`/`list_by_sample()`은 append
  순서(=전역/시료별 FIFO 순서)를 그대로 보존해 반환한다. 삭제 메서드는 아직 없음.
- `models/fifo_allocation.py`: 승인 시점의 배분 판단(`evaluate_allocation`)만 담당. 생산 단위 완성
  이후의 누적 배분(캐스케이드 확인) 로직은 없음 — 이번 Phase에서 신규 설계.
- `models/order.py`: `Order` dataclass에는 아직 "승인된 시각/순서"를 나타내는 필드가 없다(Phase
  3/4에서 의도적으로 추가하지 않음 — 큐 append 순서로 충분하다고 판단했었음). 이번 Phase는 완료된
  큐 항목을 삭제하는 모델로 바뀌므로 이 가정이 깨진다 → `approved_at` 필드 신규 추가 필요(§4-2).
  `TRANSITIONS`가 `PRODUCING → {CONFIRMED}`만 허용 — 이번 Phase가 수행할 전이는 구조적으로 이미
  안전하게 제한되어 있음. `transition_status()`를 재사용하되 `approved_at` 스탬핑 로직 추가.
- `models/sample.py`: `adjust_stock(sample_id, delta)`로 재고 증가(단위 완성 시 `+1`씩) 그대로
  재사용 가능.
- `controllers/approval_controller.py`: `queued_production_qty` 계산에 단위별 모델 반영 수정 필요
  (§0-5, §7).
- `controllers/production_controller.py`, `views/production_view.py`: 둘 다 스텁(`order_repo`만
  받음, 큐 저장소/재고 저장소 의존성 없음).
- `controllers/main_controller.py`: 단순 while 루프 + 메뉴 분기. **확정**: 루프마다
  `production_line_service.process()` 호출(§6-3).
- `views/main_view.py`: "생산라인 N건 대기" 요약은 현재 `PRODUCING` 상태 주문 건수로 근사 계산 중
  (Phase 1 Open Question 4). 이번 Phase는 이 계산 방식 자체를 바꾸지 않는다(범위 밖) — `PRODUCING`
  주문 수는 캐스케이드로 인한 `CONFIRMED` 전환이 실제로 일어나면 자연히 줄어들므로 정합성은 유지됨.

## 3. 구현 범위

### 포함
1. `ProductionQueueEntry`/`ProductionQueueRepository` 스키마 확장(단위별 진행 상태, 시작/완료
   예정 시각, 총 생산 시간, 완료 시 삭제) — §4-1
2. `Order`에 `approved_at` 필드 추가 + `OrderRepository.transition_status()`가 `RESERVED`를
   벗어나는 첫 전이 시점에 스탬핑 — §4-2
3. `ProductionLineService` 신규: 단일 라인의 FIFO 소비 로직(다음 작업 시작, 단위별 완성 판정, 재고
   반영, FIFO 캐스케이드 확인/전환, 엔트리 소진 시 삭제, 다음 작업 자동 시작)을 캡슐화 — §5
4. `ProductionController`/`ProductionView` 실제 구현으로 교체 (SCREEN_SPEC §6: 현재 처리 중 작업 +
   대기 큐 목록)
5. `main.py`/`main_controller.py` 배선 변경 — §6
6. `ApprovalController._process_order()`의 `queued_production_qty` 계산을 "잔여 생산량" 기준으로
   수정(§0-5, §7)
7. `pyproject.toml`에 `pytest-mock` dev dependency 추가

### 제외
- 출고 처리(Phase 6), 모니터링(Phase 7) 자체 로직/화면
- 생산 큐 등록(승인 시 부족분 큐 등록) 자체는 이미 Phase 4에서 구현 완료 — 재구현하지 않음
- 여러 생산 라인(병렬 처리) — SPEC상 단일 라인만 지원
- 생산 취소/일시정지, 배속(속도 조절) 옵션 등 SPEC/유저 답변에 명시되지 않은 부가 기능
- Phase 4 `evaluate_allocation()` 자체의 판단 로직 변경(승인 시점 배분 알고리즘은 그대로 유지, 오직
  입력값 계산 방식만 수정 — §0-5)

## 4. 데이터 모델 변경

### 4-1. `ProductionQueueEntry` 스키마 (단위별 생산 모델 반영)

| 필드 | 타입 | 비고 |
|---|---|---|
| `order_id` | `str` | (기존) |
| `sample_id` | `str` | (기존) |
| `shortage_qty` | `int` | (기존) |
| `actual_production_qty` | `int` | (기존) — 이 항목이 생산해야 할 총 단위 수(고정값, 진행에 따라 줄어들지 않음) |
| `enqueued_at` | `str` (ISO) | (기존) |
| `status` | `str` | **신규**. `"WAITING"`(기본값) / `"IN_PROGRESS"`. **`DONE`은 없음** — 마지막 단위까지 생산되면 항목 자체를 삭제하므로 별도 완료 상태가 필요 없음 |
| `units_produced` | `int` | **신규**. 기본값 `0`. 이 항목에서 지금까지 완성되어 재고에 반영된 단위 수. `units_produced == actual_production_qty`가 되는 순간 항목이 삭제됨 |
| `started_at` | `str \| None` (ISO) | **신규**. `IN_PROGRESS`로 전환되는 시점(=첫 단위 생산 시작 시점)에 1회만 기록, 이후 불변 |
| `total_production_minutes` | `float \| None` | **신규**. 시작 시점에 `sample.avg_production_time_min * actual_production_qty`로 스냅샷(단위 1개당 `avg_production_time_min` 소요 × 단위 개수와 동일 — SPEC §3.6 공식과 정확히 일치) |
| `estimated_completion_at` | `str \| None` (ISO) | **신규**. `started_at + total_production_minutes분`, 시작 시 1회 계산 후 불변(표시용 ETA) |

- **완료된 항목은 삭제한다.** `units_produced`가 `actual_production_qty`에 도달하면
  `ProductionQueueRepository`에서 해당 레코드를 제거한다. FIFO 캐스케이드 판단에 필요한 "승인 순서"
  정보는 더 이상 큐 항목이 아니라 `Order.approved_at`(§4-2)로 보존하므로, 큐 항목을 남겨둘 필요가
  없다.
- `ProductionQueueRepository` 신규/변경 메서드
  - `create(...)`: 기존 시그니처 유지, `status="WAITING"`, `units_produced=0`, 나머지 신규 필드
    `None`으로 기본 생성(Phase 4 호출부 변경 불필요 — 하위 호환)
  - `mark_in_progress(order_id, started_at, total_production_minutes, estimated_completion_at) -> ProductionQueueEntry`:
    `status="IN_PROGRESS"`로 전환, 타이밍 필드 세팅(`units_produced`는 건드리지 않음, 이미 0)
  - `increment_units_produced(order_id, units_produced: int) -> ProductionQueueEntry`: 단위 완성 시
    카운터 갱신(마지막 단위가 아닐 때만 호출됨 — 마지막 단위면 삭제)
  - `delete_by_order_id(order_id) -> bool`: 항목이 소진되었을 때 큐에서 제거
  - `list_by_sample()`은 계속 유지하되(§7에서 "잔여 생산량 합" 계산에 사용), 반환되는 각 엔트리에서
    "잔여 수량"은 호출부가 `actual_production_qty - units_produced`로 직접 계산한다(리포지토리는
    원본 필드만 제공)

### 4-2. `Order` 스키마 확장: `approved_at` 필드 (신규, 이번 Phase의 핵심 변경)

```python
@dataclass
class Order:
    order_id: str
    sample_id: str
    customer_name: str
    quantity: int
    status: str
    created_at: str
    approved_at: str | None = None  # 신규
```

- **목적**: 완료된 큐 항목을 삭제하기로 하면서(§0-3, §4-1), "이 시료의 `PRODUCING` 주문들을 승인
  순서(FIFO)대로" 조회할 유일한 근거가 사라졌다. 큐 항목 append 순서에 의존하는 대신, 승인이 실제로
  일어난 시각을 `Order` 자체에 기록해 언제든 재구성 가능하게 한다. 이 방식이 "큐 항목을 DONE으로
  남겨 순서 정보를 유지"하는 대안보다 더 근본적으로 올바르다고 판단했다 — FIFO 캐스케이드는 본래
  "주문의 승인 순서"에 대한 규칙(SPEC §3.4.1)이지 "큐 항목의 생존 여부"에 대한 규칙이 아니기 때문에,
  이 정보를 `Order`가 직접 갖는 편이 개념적으로도 더 정확하다.
- **하위 호환**: 기본값 `None`이므로 기존 `create()` 호출부(Phase 3)는 변경 불필요. `to_dict()`는
  `asdict(self)`를 그대로 사용하므로 자동으로 필드가 포함된다. `from_dict(d) -> Order(**d)`는
  dataclass 기본값 매커니즘 덕분에 `approved_at` 키가 없는 기존 JSON 레코드도 문제없이 로드된다
  (Phase 1 방식과 동일한 안전성).
- **스탬핑 위치**: `OrderRepository.transition_status()`를 다음과 같이 수정한다.
  ```python
  def transition_status(self, order_id, new_status):
      ...
      current = OrderStatus(r["status"])
      allowed = TRANSITIONS.get(current, set())
      if new_status not in allowed:
          raise ValueError(...)
      r["status"] = new_status.value
      if (
          current == OrderStatus.RESERVED
          and new_status != OrderStatus.REJECTED
          and r.get("approved_at") is None
      ):
          r["approved_at"] = datetime.now(timezone.utc).isoformat()
      self._store.save(records)
      return Order.from_dict(r)
  ```
  `RESERVED`를 벗어나는 전이 중 "승인"에 해당하는 것(→`CONFIRMED` 즉시 확정 **또는** →`PRODUCING`)만
  스탬핑하고, `RESERVED → REJECTED`는 승인이 아니므로 제외한다. 이후 `PRODUCING → CONFIRMED`(생산
  완료로 인한 전환)에서는 `current != RESERVED`이므로 조건에 걸리지 않아 기존 값을 덮어쓰지 않는다
  (최초 승인 시각을 그대로 유지).
- **영향 범위**: `models/order.py`(Phase 1 산출물) 수정. 기존 테스트(`test_order_repository.py`)에
  회귀가 없는지 확인 필요(신규 필드가 기본값이라 기존 단언에 영향 없을 것으로 예상되나, `to_dict()`
  스냅샷을 비교하는 테스트가 있다면 갱신 필요).

## 5. `ProductionLineService` 설계 (신규 파일 `models/production_line_service.py`)

Phase 3의 `order_id.py`, Phase 4의 `fifo_allocation.py`와 동일한 설계 관례를 따르되, 여러
리포지토리를 조합해야 하므로 서비스 클래스로 설계한다(순수 함수 대신 협력 객체).

```python
class ProductionLineService:
    def __init__(self, queue_repo, order_repo, sample_repo, now_fn=datetime.now):
        ...

    def process(self, now: datetime | None = None) -> None:
        """라인 상태를 갱신한다. 단위별(incremental) 생산 모델:
        (1) 진행 중 작업이 없고 대기 작업이 있으면 다음 항목을 시작(IN_PROGRESS 전환),
        (2) 진행 중 작업의 "다음 단위 완성 예정 시각"이 지났으면 단위 1개를 완성 처리
            (재고 +1 반영 → FIFO 캐스케이드 확인/전환 → units_produced 갱신 또는 항목 소진 시 삭제),
        (3) 위 과정을 now 시점까지 밀린 단위/항목이 남아있는 한 반복한다(한 번의 호출에서 여러 단위
            또는 여러 항목이 연쇄로 완성될 수 있다 — 호출 간격이 길었던 경우)."""

    def current_job_view(self) -> CurrentJobView | None:
        """현재 IN_PROGRESS 항목 + 진행률(%, 시간 기준 elapsed/total) + 예상 완료 시각을 표시용으로
        계산. 없으면 None."""

    def waiting_queue_view(self) -> list[WaitingJobView]:
        """WAITING 상태 항목을 FIFO 순서대로 표시용 데이터(순서, 주문번호, 시료명, 주문량, 부족분,
        실생산량, 예상 완료)로 변환. 각 항목의 예상 완료 시각은 앞선 모든 항목(현재 진행 중 항목 포함)의
        잔여 소요시간 누적으로 계산."""
```

### 5-1. `process(now)` 알고리즘 (단위별 모델)

> **구현 후 반영(v2.1, 유저 승인 완료)**: 아래 의사코드의 `_start_entry(waiting[0], now)`는
> 실제 구현에서 `now`가 아니라 `cursor`라는 보조 변수를 사용한다. `cursor`는 `now`로 초기화되고,
> 단위가 완성될 때마다 그 단위의 `next_unit_due_at`으로 갱신된다. 이유: 문자 그대로 "호출 시점의
> 실제 now"를 다음 엔트리의 시작 시각으로 쓰면, 같은 `process()` 호출 안에서 이미 한 개 이상의
> 엔트리/단위가 완성된 뒤 다음 엔트리를 시작할 때 "라인이 실제로 비게 된 시각"보다 늦은 시각을
> 시작 시각으로 잘못 기록하게 되어, 그 사이의 유휴 시간만큼 완성 시점이 부당하게 늦춰진다(예:
> 단위당 10분, ORD-1이 T0에 시작해 T0+10에 끝나야 하는데 process()가 T0+25에야 호출되면, ORD-1
> 완성 후 라인은 T0+10부터 비어 있었음에도 `now`(T0+25)를 ORD-2의 시작 시각으로 쓰면 ORD-2는
> T0+35에야 끝나는 것으로 계산되어, 실제로는 T0+20에 끝날 수 있었던 작업이 한 번의 `process()`
> 호출로 완성되지 못한다). `cursor`를 사용하면 ORD-2의 시작 시각이 ORD-1의 `next_unit_due_at`
> (T0+10)이 되어 T0+20에 끝나는 것으로 정확히 계산되고, 같은 호출 안에서 연쇄 완성된다. 라인이
> 애초에 유휴 상태에서 첫 엔트리를 시작하는 일반적인 경우에는 `cursor == now`이므로 동작 차이가
> 없다(회귀 없음). 이 보정이 없으면 §10-3의
> `test_process_handles_multiple_entries_completing_in_a_single_call`이 실패한다(test-verifier가
> 직접 재현·확인). 코드: `src/sample_order_system/models/production_line_service.py`
> `process()`의 `cursor` 변수 및 주석 참조.

```
now = now or self.now_fn()
cursor = now  # 실제 구현: 라인이 마지막으로 비게 된 "가상 시각". 위 노트 참조.
loop:
  entries = queue_repo.list_all()  # WAITING/IN_PROGRESS만 존재 (완료 항목은 즉시 삭제되므로)
  in_progress = next((e for e in entries if e.status == "IN_PROGRESS"), None)

  if in_progress is None:
      waiting = [e for e in entries if e.status == "WAITING"]
      if not waiting:
          return  # 더 이상 할 일 없음
      _start_entry(waiting[0], cursor)   # §5-2 — now가 아니라 cursor 사용(위 노트)
      continue  # 다음 loop에서 바로 첫 단위 완성 여부를 검사

  sample = sample_repo.get_by_id(in_progress.sample_id)
  unit_minutes = sample.avg_production_time_min
  next_unit_no = in_progress.units_produced + 1
  next_unit_due_at = in_progress.started_at + timedelta(minutes=unit_minutes * next_unit_no)

  if now < next_unit_due_at:
      return  # 다음 단위가 아직 완성 시점에 도달하지 않음

  _complete_one_unit(in_progress, next_unit_no)  # §5-3
  cursor = next_unit_due_at  # 다음 엔트리를 시작할 때 이 시각을 "라인이 비는 시각"으로 사용
  continue  # now가 여러 단위/항목을 이미 지났을 수 있으므로 반복
```

### 5-2. 작업 시작 (`_start_entry`)

```
sample = sample_repo.get_by_id(entry.sample_id)
total_minutes = sample.avg_production_time_min * entry.actual_production_qty
started_at = now  # 실제 구현에서는 호출부(§5-1)가 now 또는 cursor를 인자로 넘긴다
estimated_completion_at = started_at + timedelta(minutes=total_minutes)
queue_repo.mark_in_progress(entry.order_id, started_at, total_minutes, estimated_completion_at)
```

### 5-3. 단위 1개 완성 처리 + FIFO 캐스케이드 (`_complete_one_unit`, SPEC §3.4.1/§3.6)

```
sample_repo.adjust_stock(entry.sample_id, +1)
_cascade_confirm(entry.sample_id)   # 아래

if next_unit_no >= entry.actual_production_qty:
    queue_repo.delete_by_order_id(entry.order_id)   # 항목 소진 → 큐에서 제거
else:
    queue_repo.increment_units_produced(entry.order_id, next_unit_no)
```

```
def _cascade_confirm(sample_id):
    stock = sample_repo.get_by_id(sample_id).stock
    producing_orders = sorted(
        (o for o in order_repo.list_all()
         if o.sample_id == sample_id and o.status == OrderStatus.PRODUCING.value),
        key=lambda o: o.approved_at or "",
    )
    running_stock = stock
    for order in producing_orders:
        if running_stock >= order.quantity:
            order_repo.transition_status(order.order_id, OrderStatus.CONFIRMED)
            running_stock -= order.quantity
        else:
            break   # 이 주문의 수요가 아직 충족되지 않으면, 그 뒤 주문도 건너뛰어 확정하지 않는다
```

- 단위 1개가 완성될 때마다 이 캐스케이드 전체를 재실행한다(유저 확정 사항 §0-4) — 큐 항목 전체가
  끝나야 확인하는 것이 아니라, 재고가 1 늘어날 때마다 즉시 확인한다.
- 캐스케이드는 "동일 시료" 범위로 한정한다(§3.4.1 정의상 "선행 미출고 수요"는 동일 시료 기준).
- `order.approved_at`이 `None`인 레코드는 이 경로상 정상적으로는 존재할 수 없다(캐스케이드 대상은
  이미 `PRODUCING` 상태 = 반드시 승인 시점에 `approved_at`이 스탬핑된 주문이므로) — 방어적으로
  `or ""`(가장 이른 값 취급) 처리만 안전장치로 둔다.

### 5-4. 표시용 진행률/ETA 계산

- **진행률(%)**: 단위 개수가 아니라 **경과 시간 기준**으로 부드럽게 계산한다 —
  `progress_pct = min(100, (now - started_at) / total_production_minutes 분 * 100)`. (단위
  완성 이벤트는 재고 반영·캐스케이드용 "부작용 트리거"이고, 화면 진행률 표시는 SCREEN_SPEC 예시의
  매끄러운 막대 그래프(`72%` 등)에 맞춰 시간 비례로 계산하는 편이 더 자연스럽다고 판단)
- **대기 큐 각 항목의 예상 완료 시각**: 현재 진행 중 항목의 `estimated_completion_at`부터 시작해,
  그 뒤 대기 항목들의 `total_production_minutes`(각 항목 시작 시점에 알 수 없으므로 `sample.
  avg_production_time_min * actual_production_qty`로 즉석 계산)를 순서대로 누적해 계산

## 6. 컨트롤러/뷰/배선 설계

### 6-1. `ProductionController`

```python
class ProductionController:
    def __init__(self, production_line_service, view):
        ...
    def run(self) -> None:
        self.production_line_service.process()
        current = self.production_line_service.current_job_view()
        waiting = self.production_line_service.waiting_queue_view()
        self.view.show_current_job(current)   # None이면 유휴 상태 메시지
        self.view.show_waiting_queue(waiting)
```

- 화면은 읽기 전용(액션 프롬프트 없음, SCREEN_SPEC §6 예시와 동일 — `선택 > _`는 메인 메뉴 복귀용
  단순 입력으로 취급, 별도 서브메뉴 루프 없이 1회 표시 후 반환)

### 6-2. `ProductionView` (SCREEN_SPEC §6 포맷)

- `show_current_job(job: CurrentJobView | None)`: 주문번호/시료명/주문량/재고/부족/실생산량/수율/
  총생산시간, 진행률(막대 그래프 텍스트), 완료 예정 시각. `None`이면 "현재 처리 중인 작업 없음" 메시지
- `show_waiting_queue(jobs: list[WaitingJobView])`: 순서/주문번호/시료명/주문량/부족분/실생산량/예상
  완료 컬럼 표. 비어 있으면 "대기 중인 주문 없음" 메시지

### 6-3. 배선 변경 (main.py, main_controller.py) — **확정 사항**

`ProductionLineService.process()`를 `MainController.run()`의 매 루프 반복마다(메뉴 출력 직전)
호출해, 사용자가 어느 메뉴를 방문하든 재고/주문 상태가 최신으로 유지되도록 한다.

```python
# main_controller.py
def __init__(self, ..., production_line_service, view):
    ...
    self.production_line_service = production_line_service

def run(self) -> None:
    while True:
        self.production_line_service.process()
        choice = self.view.show_main_menu()
        ...
```

`MainController.__init__`에 `production_line_service` 의존성 추가(기존 6개 컨트롤러 + `view` 인자
외 신규 인자 1개).

## 7. `ApprovalController` 수정 (Phase 4 코드, 단위별 모델 반영 — §0-5)

```python
# 변경 전 (Phase 4)
queued_production_qty = sum(
    e.actual_production_qty for e in self.queue_repo.list_by_sample(order.sample_id)
)

# 변경 후 (Phase 5) — 아직 생산되지 않은 잔여 수량만 "앞으로 추가될 재고"로 계산
queued_production_qty = sum(
    e.actual_production_qty - e.units_produced
    for e in self.queue_repo.list_by_sample(order.sample_id)
)
```

- 근거: 단위별 생산 모델에서는 이미 완성된 단위(`units_produced`)가 즉시 `sample.stock`에 반영되므로,
  `current_stock`에 이미 포함되어 있다. 따라서 "추가로 더 생길 재고"는 잔여분(`actual_production_qty
  - units_produced`)만 계산해야 이중 계산을 피할 수 있다.
- `evaluate_allocation()` 자체(순수 함수, `fifo_allocation.py`)는 변경하지 않는다 — 입력값 계산
  방식만 호출부에서 수정한다.
- 영향받는 기존 테스트: `tests/test_approval_controller.py`의
  `test_approve_flow_treats_existing_queue_production_as_available_stock` 시나리오가 여전히
  올바르게 통과하는지 재확인 필요(해당 테스트가 큐에 미리 등록해 두는 fixture가 `units_produced=0`
  기본값을 쓰므로 로직상 회귀는 없을 것으로 예상되나, Phase 5 구현 시 실행 확인 필요).

## 8. `pytest-mock` 도입

```toml
# pyproject.toml
[dependency-groups]
dev = [
    "pytest>=8.0",
    "pytest-mock>=3.14",
]
```

- `ProductionLineService` 테스트에서 `now_fn`을 실제 `datetime.now` 대신 `mocker.Mock(return_value=...)`
  또는 `mocker.patch(...)`로 대체해, 실제 시간 경과를 기다리지 않고 임의의 시각을 주입해 검증한다
  (예: "시작 후 49분 경과 시점"을 즉시 시뮬레이션).
- `mocker` fixture는 `pytest-mock`이 제공하는 표준 fixture이며 별도 conftest 설정 불필요.

## 9. 예상 변경 파일 목록

| 파일 | 변경 유형 | 내용 |
|---|---|---|
| `src/sample_order_system/models/production_queue.py` | 수정 | `status`(WAITING/IN_PROGRESS)/`units_produced`/`started_at`/`total_production_minutes`/`estimated_completion_at` 필드 추가, `mark_in_progress()`/`increment_units_produced()`/`delete_by_order_id()` 메서드 추가 |
| `src/sample_order_system/models/order.py` | 수정 | `Order`에 `approved_at: str \| None = None` 필드 추가, `transition_status()`가 `RESERVED` 이탈(REJECTED 제외) 시 1회 스탬핑 |
| `src/sample_order_system/models/production_line_service.py` | 신규 | `ProductionLineService`, `CurrentJobView`/`WaitingJobView` 표시용 dataclass, 단위별 생산 + FIFO 캐스케이드 로직 |
| `src/sample_order_system/controllers/approval_controller.py` | 수정 | `queued_production_qty` 계산을 잔여 수량 기준으로 수정 (§7) |
| `src/sample_order_system/views/production_view.py` | 전면 재작성 | 현재 작업/대기 큐 화면 (SCREEN_SPEC §6) |
| `src/sample_order_system/controllers/production_controller.py` | 전면 재작성 | `production_line_service` 의존성으로 교체, `process()` 호출 후 화면 표시 |
| `src/sample_order_system/main.py` | 수정 | `ProductionLineService` 배선, `ProductionController`/`MainController` 생성자 인자 변경 |
| `src/sample_order_system/controllers/main_controller.py` | 수정 | 루프마다 `production_line_service.process()` 호출 |
| `pyproject.toml` | 수정 | `pytest-mock` dev dependency 추가 |
| `tests/test_production_queue_repository.py` | 확장 | 신규 필드 기본값 + `mark_in_progress`/`increment_units_produced`/`delete_by_order_id` 테스트 추가 |
| `tests/test_order_repository.py` | 확장 | `approved_at` 스탬핑 동작(RESERVED→CONFIRMED/PRODUCING 시 기록, REJECTED 시 미기록, 재승인성 전이 시 덮어쓰지 않음) 테스트 추가 |
| `tests/test_production_line_service.py` | 신규 | `process()`/단위별 완성/캐스케이드/FIFO 순서 테스트(`mocker`로 `now_fn` 제어) |
| `tests/test_production_view.py` | 신규 | 화면 출력 포맷 테스트 |
| `tests/test_production_controller.py` | 신규 | 컨트롤러 플로우(Fake service/view) 테스트 |
| `tests/test_main_controller.py` | 수정 | `production_line_service` fixture 배선 + 루프마다 `process()` 호출 검증 |
| `tests/test_approval_controller.py` | 확인/수정 | 잔여 수량 계산 반영 후에도 기존 FIFO 배분 시나리오가 그대로 통과하는지 재확인 |

## 10. 테스트 계획 (TDD RED → GREEN 개요)

### 10-1. `tests/test_production_queue_repository.py` (확장)
- `test_create_defaults_to_waiting_status_zero_units_produced_and_none_timing_fields` (하위호환 확인)
- `test_mark_in_progress_sets_status_and_timing_fields_without_touching_units_produced`
- `test_increment_units_produced_updates_counter_only`
- `test_delete_by_order_id_removes_entry_and_list_all_no_longer_returns_it`
- `test_delete_by_order_id_returns_false_when_order_not_found`

### 10-2. `tests/test_order_repository.py` (확장)
- `test_create_defaults_approved_at_to_none`
- `test_transition_status_stamps_approved_at_on_reserved_to_confirmed`
- `test_transition_status_stamps_approved_at_on_reserved_to_producing`
- `test_transition_status_does_not_stamp_approved_at_on_reserved_to_rejected`
- `test_transition_status_does_not_overwrite_approved_at_on_producing_to_confirmed`

### 10-3. `tests/test_production_line_service.py` (신규, `mocker`로 `now_fn` 제어)
- `test_process_starts_first_waiting_entry_when_line_idle`
- `test_process_does_nothing_when_next_unit_not_yet_due`
- `test_process_completes_one_unit_and_increases_stock_by_one_when_unit_due`
- `test_process_keeps_entry_in_queue_with_incremented_units_produced_when_not_fully_done`
- `test_process_deletes_entry_when_last_unit_completes`
- `test_process_starts_next_waiting_entry_immediately_after_previous_entry_fully_completes`
- `test_process_handles_multiple_units_completing_in_a_single_call_when_now_far_in_future`
- `test_process_handles_multiple_entries_completing_in_a_single_call`
- `test_process_is_noop_when_queue_empty`
- `test_total_production_minutes_and_estimated_completion_at_computed_on_start`
- `test_cascade_confirms_single_producing_order_when_stock_covers_it_after_one_unit`
- `test_cascade_confirms_multiple_producing_orders_in_approved_at_order_when_stock_covers_all`
- `test_cascade_stops_at_first_producing_order_whose_demand_not_yet_covered_no_skip_ahead`
- `test_cascade_only_considers_same_sample_orders`
- `test_cascade_runs_after_every_single_unit_not_only_after_entry_completion`: 실생산량 3개짜리
  항목에서 단위 1개씩 완성될 때마다 캐스케이드가 재실행되어, 앞선 주문이 3개 단위 중 2번째 단위
  완성 시점에 이미 `CONFIRMED`로 전환될 수 있음을 검증(전체 항목 완료를 기다리지 않음 — §0-4 핵심
  회귀 방지 테스트)
- `test_current_job_view_returns_none_when_no_in_progress_entry`
- `test_current_job_view_reports_time_based_progress_percentage_and_eta`
- `test_waiting_queue_view_returns_entries_in_fifo_order_with_expected_fields_and_cumulative_eta`

### 10-4. `tests/test_production_view.py`
- `test_show_current_job_prints_order_sample_progress_and_eta`
- `test_show_current_job_prints_idle_message_when_none`
- `test_show_waiting_queue_prints_rows_in_fifo_order`
- `test_show_waiting_queue_prints_empty_message_when_no_entries`

### 10-5. `tests/test_production_controller.py`
- `test_run_calls_process_before_rendering_screens`
- `test_run_shows_current_job_and_waiting_queue_from_service`

### 10-6. `tests/test_main_controller.py`
- `test_run_calls_production_line_service_process_on_every_loop_iteration`

### 10-7. `tests/test_approval_controller.py` (기존 테스트 재확인 + 신규)
- `test_approve_flow_queued_production_qty_uses_remaining_units_not_full_actual_production_qty`:
  큐 항목이 부분적으로 생산된 상태(`units_produced > 0`)에서 신규 주문을 승인할 때, "가용 재고"
  계산이 잔여 수량만 반영하는지 검증(§7 핵심 회귀 방지 테스트)

## 11. 커밋 계획 (COMMIT_CONVENTION.md 순서, 예상)

1. `test: add approved_at stamping tests to OrderRepository transition_status`
2. `feat: add approved_at field to Order and stamp it on first approval transition`
3. `test: add unit-progress fields and lifecycle method tests to ProductionQueueRepository`
4. `feat: extend ProductionQueueEntry with unit-progress fields and lifecycle methods`
5. `chore: add pytest-mock dev dependency`
6. `test: add ProductionLineService incremental unit production and FIFO cascade tests`
7. `feat: implement ProductionLineService (unit-by-unit production, completion, FIFO cascade)`
8. `test: add remaining-quantity regression test for ApprovalController queued production calc`
9. `fix: use remaining (not full) queued production quantity in FIFO allocation input`
10. `test: add ProductionView console screen tests (SCREEN_SPEC §6)`
11. `feat: implement ProductionView current-job/waiting-queue screens`
12. `test: add ProductionController flow tests`
13. `feat: implement ProductionController; wire ProductionLineService in main.py`
14. `test: verify MainController triggers production line tick every loop`
15. `feat: trigger production line tick on every main menu loop iteration`
16. (선택) `docs: mark Phase 5 완료 in PLAN.md`

---

본 문서는 위 유저 답변을 모두 반영해 확정되었습니다. 구현(implementer)은 본 계획을 그대로 따르되,
세부 값(진행률 계산 방식, 필드명 등)에 대한 이견이 있으면 구현 착수 전 다시 확인 바랍니다.
