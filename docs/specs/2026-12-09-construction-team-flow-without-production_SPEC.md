# 공장 없이 시공팀이 쓰는 흐름 — 생산 자동 넘김 · 자동 완료 여유 (2026-12-09)

상태: 승인(2026-12-09 사장님 "이대로 만들기") · 구현 `foms/services/production/auto_advance.py` · `tools/cron/auto_advance_production.py`
관련: `docs/specs/2026-11-23-daily-backlog-auto-complete_SPEC.md` (밤 2시 자동 완료)

## 1. 왜

사장님 결정(2026-12-09):

- 공장(생산)은 아직 ERP 를 쓰지 않는다. 출고와 시공은 ERP 를 쓴다.
- 주문은 "생산" 단계에 머물러 있어도 괜찮다. 그래도 시공팀은 자기 시공 건을 보고 직접 [시공 완료]를 눌러야 한다.

지금 막히는 곳:

1. 시공 화면(`foms/services/construction_read_model.py`)에는 단계가 `CONSTRUCTION`(시공)인 주문만 나온다.
2. 생산에서 시공으로 넘어가려면 [제작 완료]를 눌러야 한다. 이 단추는 공정 칸이 다 차 있어야 지나가는데
   (`foms/services/production/complete_move.py`, `complete_order._complete_gates`), 공장이 ERP 를 안 쓰니 공정 칸은 늘 비어 있다.
3. 밤 2시 자동 완료(`tools/cron/auto_complete_past_construction.py`)는 시공일이 어제까지인 주문을 다음 날 밤에 바로 "완료"로 바꾼다.
   그래서 시공팀이 직접 완료를 누를 틈이 거의 없다.

## 2. 바꿀 것 (사장님이 고른 두 가지)

### 2-1. 시공일이 다가오면 생산 → 시공 자동 넘김 (새 밤 단계)

- 새 밤 단계 `auto_advance_production_to_construction`. FOMS-cron 의 nightly 에서 자동 완료 **앞**에 돈다.
- 대상은 다음을 모두 만족하는 주문이다.
  - ERP 주문이고 단계가 `PRODUCTION`(생산)이다.
  - 시공일(`erp_construction_date`)이 **오늘 + N일 이하**다. 처음 값은 N = 2이고, 이틀 뒤 시공 건이 그날 밤에 시공 화면으로 넘어간다. env `FOMS_AUTO_ADVANCE_DAYS`(0~14)로 바꾼다.
  - 시공일이 이미 지난 주문도 포함한다. 생산에 묶여 있던 건이 시공 화면에 떠서 시공팀이 완료를 누를 수 있게 하기 위해서다.
- 다음 주문은 **넘기지 않고** 건너뛰며, 그 수를 로그에 남긴다.
  - 보류 중인 주문(보류 축이 켜져 있음).
  - 도면을 고치는 중인 주문.
  - AS 주문.
- 쓰는 길:
  - 사람이 [제작 완료]를 누를 때와 같은 전이 엔진 `transition_order(PRODUCTION_COMPLETE)` 을 시스템 행위자로 부른다.
    그래야 단계 이력, 이벤트, 버전, 평면 칸 맞추기가 그대로 같다.
  - 공정 칸 검사(`STEPS_INCOMPLETE`)와 생산 단계 할 일 검사(`QUEST_INCOMPLETE`)만 건너뛴다.
    이 둘은 공장이 ERP 를 써야만 채워지는 칸이다.
  - 이벤트(`PRODUCTION_COMPLETED`) payload 에 `auto_advance=true`, `batch`·`source_screen` = `advance-<오늘>`, `change_method=AUTO` 를 싣는다.
    [제작 완료] 곁일의 이벤트 보강이 화면 이름을 덮어쓰므로 그 뒤에 다시 합친다. 되돌리기와 감사에 쓴다.
  - Flask 앱은 띄우지 않는다(밤 단계 Heartbeat 시간 초과 규칙). 그래서 도면 고치는 중 판정은 jsonify 를 쓰는 응답 함수 대신
    같은 판정 함수(`drawing_fix.blocked` · `complete_blocked`)를 직접 부른다.
  - 주문마다 따로 커밋한다. 한 건이 실패해도 나머지는 넘어가고, 실패가 있으면 exit 1.
- 안전장치:
  - **스위치**: FOMS-cron env `FOMS_AUTO_ADVANCE_PRODUCTION=1` 일 때만 쓴다. 없으면 대상 수만 세고 exit 0.
    공장이 ERP 를 쓰기 시작하면 이 env 하나만 지우면 된다.
  - **상한**: 대상이 200건을 넘으면 하나도 안 바꾸고 exit 3. 자동 완료와 같은 규칙이다.
  - **행위자**: 자동 완료와 같은 `FOMS_AUTO_COMPLETE_ACTOR_ID` 를 쓴다. 없으면 exit 3.
  - **되돌리기**: 한 건씩은 시공 → 생산 [완료 취소]가 이미 있다. 일괄 되돌리기 도구는 이번에 만들지 않았다 — 필요하면 배치 이름으로 이벤트를 찾아 [완료 취소]를 돌리는 손 도구를 따로 만든다.
- 첫날 대상 수(지금 생산에 있는 주문 중 시공일이 이틀 안이거나 지난 것)는 **운영 켜기 전에 dry-run 으로 세어 보고드린다.**

### 2-2. 자동 완료에 여유 날짜 두기

- 자동 완료 기준을 "시공일 < 오늘"에서 **"시공일 < 오늘 − M일"**로 바꾼다. 처음 값은 M = 7이다.
  시공일에서 일주일이 지나도록 아무도 완료를 누르지 않은 건만 밤에 정리한다.
- 여유 날짜는 FOMS-cron env `FOMS_AUTO_COMPLETE_GRACE_DAYS` 로 바꿀 수 있다(처음 값 7, 0~60만 받는다).
  core 의 `cutoff_iso(today, cutoff_days)` 에 그대로 넘기기만 하면 된다(이미 있는 인자).
- 시공팀이 [시공 완료]를 누르면 주문은 `CS`(마무리 확인)로 간다(`foms/api/construction/orders.py`). 지금 자동 완료는 `CS` 도 미종결로 보고 완료로 바꾼다.
  여유 날짜가 지나면 `CS` 건도 같이 정리된다. 이 동작은 바꾸지 않는다.
- "완료 뒤 시공일을 미래로 옮기면 다시 열기" 규칙은 그대로 둔다(시공일 ≥ 오늘).

## 3. 바꾸지 않는 것

- [제작 완료] 단추와 공정 칸 검사 자체는 그대로 둔다. 공장이 나중에 ERP 를 쓰면 스위치만 끄면 된다.
- 시공 화면, 출고 화면, [시공 완료] 단추.

## 4. 확인할 것 (구현 전에 재고 보고)

1. 시공팀 계정은 "내 것만" 강제가 걸려 있다(`erp_mine_only_for_construction`). 시공 담당이 비어 있는 주문은 넘어가도 시공팀 화면에 안 뜰 수 있다.
   운영에서 생산 단계 주문 중 시공 담당이 빈 비율을 세어 보고드린다.
2. 첫날 넘어갈 주문 수와 여유 7일 때문에 완료가 늦춰지는 주문 수를 dry-run 으로 센다.

## 5. 시험

- PG 시험 `tests/postgres/`:
  - 생산 + 시공일이 이틀 안 → 시공으로 넘어간다.
  - 사흘 뒤 → 그대로다.
  - 보류, 도면 고치는 중, AS 주문 → 건너뛴다.
  - 스위치가 꺼져 있으면 아무것도 안 쓴다.
  - 상한을 넘으면 exit 3.
- 자동 완료 여유:
  - 시공일이 3일 전 → 완료 안 함.
  - 8일 전 → 완료.
  - env 값이 이상하면 처음 값 7.
- nightly 단계 순서 시험: 넘김이 자동 완료 앞에 돈다.

## 6. 배포

1. deploy(스테이징)에 올리고 스테이징에서 dry-run 한다.
2. 운영 승격은 사장님 요청이 있을 때만 한다.
3. 승격한 뒤 FOMS-cron 에 `FOMS_AUTO_ADVANCE_PRODUCTION=1` 을 넣는 것도 사장님 확인을 받고 한다.
