# SIDEFX-WORKER-01 운영 런북 — domain side-effect outbox worker

SIDEFX-00 이 만든 `domain_side_effect_outbox` / `side_effect_worker_heartbeats` 스키마를
소비하는 delivery/expiry/retention worker + readiness checker 운영 절차. 스키마·마이그레이션은
SIDEFX-00 소관이며 이 packet 은 consumer mechanics 만 소유한다.

## 구성 요소

| 파일 | 역할 |
|---|---|
| `tools/ops/run_domain_side_effect_outbox.py` | worker: delivery(claim/lease/dispatch/DONE·retry·DEAD) + expiry scan(만료 lease 회수) + retention scan(purge) + heartbeat |
| `tools/ops/check_sidefx_readiness.py` | readiness: heartbeat 신선도·scan lag·PENDING lag·DEAD count fail-closed 판정 |
| `tools/ops/railway_service_settings.py` | Railway 서비스 설정 정본 표 · 비교 · 넣기 |
| `foms/services/sidefx_worker.py` | mechanics + handler registry(하류가 채움) + readiness 평가 |

## 배포 (오케스트레이터)

1. Railway 대시보드 > 새 service > 시작 명령과 배포 전 명령은 `python tools/ops/railway_service_settings.py --target <staging|production> --service sidefx --apply` 로 넣는다.
2. env: 이 service 에 `DATABASE_URL` 를 web 과 동일 인스턴스로 연결.
   `STORAGE_DELETE` 는 `R2_*`, `ALIMTALK_SEND` 는 web 과 같은 `SOLAPI_*`(발신번호·브랜드
   프로필 포함)가 필요하다. 키가 없으면 알림톡 행은 재시도 후 DEAD 가 된다.

   > **운영 현황 (2026-09-01 기준 — 사용자 결정)**: 운영 web 에
   > `FOMS_ALIMTALK_AUTO_ENABLED` 를 **설정하지 않았다(=off)**. 따라서 운영에서 나가는
   > 알림톡·문자는 **전부 web 요청 스레드가 동기로** 보낸다 — 실측 수동 버튼
   > (`POST /api/kakao/alimtalk/send-manual/<id>`), 공유 링크 알림톡·문자
   > (`foms/api/share.py`, payload 가 `sync_only: True` 라 워커로 옮길 수 없다).
   > `ALIMTALK_SEND` outbox 행은 **한 건도 생기지 않는다**(생산자 게이트가 web 에 있다 —
   > `kakao_alimtalk.maybe_send_measure_alimtalk`). 그래서 운영 SIDEFX 에 `SOLAPI_*` 를
   > 복사하지 않았고, 지금은 없어도 무해하다.
   >
   > 자동 발송을 켤 때의 **선결 순서**(어기면 그 일정의 멱등 슬롯이 소각된다):
   > ① 운영 SIDEFX 에 `SOLAPI_*` 복사 → ② SIDEFX 재배포 후 handler 등록 확인
   > (`register_handler("ALIMTALK_SEND", ...)`) → ③ 그 다음에야 web 에
   > `FOMS_ALIMTALK_AUTO_ENABLED=1`. 웹을 먼저 켜면 handler 없는 행이 약 43분 뒤 DEAD 가
   > 되고, DEAD 도 `(effect_type, dedupe_key)` UNIQUE 를 180일간 점유한다.
3. start command(정본 표와 같다):
   ```
   python tools/ops/run_domain_side_effect_outbox.py --loop --interval 5 --expiry-scan-interval 300 --retention-scan-interval 86400
   ```
4. web/rq-worker/cron service 에는 이 command·import 등록이 **0** 이어야 한다.

> **경계**: 이 packet 은 registry **인터페이스만** 제공한다. 실 도메인 handler
> (NOTIFICATION/STORAGE_DELETE/GEOCODE 등)는 하류 CHANNEL-WRITER-01·URGENT-CALL-01·
> NOTIFICATION packet 이 `foms.services.sidefx_worker.register_handler(effect_type, handler)`
> 로 등록한다. handler 미배포 상태에서 delivery 를 켜면 해당 effect 는 NoHandler 로
> 재시도되다 `--max-attempts`(기본 10) 소진 시 DEAD 가 되므로, handler 배포 전에는
> 관련 `FOMS_*_MODE` 를 ENFORCED/TICKET 으로 올리지 않는다(§8.2 line 1548).

## readiness 확인 (§8.2 registry command template)

```
python tools/ops/check_sidefx_readiness.py --max-heartbeat-age 30 \
    --max-oldest-pending-lag 60 --max-expiry-scan-lag 360 \
    --max-retention-scan-lag 90000 --max-dead 0
```

- exit 0 = ready, exit 1 = not-ready(판정 실패), exit 2 = 조회 불가(역시 fail-closed).
- `--json` 으로 관측치/실패 목록을 기계 판독 형식 출력.
- 세 heartbeat(DELIVERY/EXPIRY_SCAN/RETENTION) 중 하나라도 없거나 stale 이면 not-ready
  (worker 미기동 신호).

### outbox 밖 loop 도 같은 표로 본다 (2026-09-08)

워커 컨테이너의 다른 백그라운드 루프도 같은 `side_effect_worker_heartbeats` 표에 tick 마다
하트비트를 쓴다. 기본 판정에는 **안 들어간다**(release gate 의 뜻을 바꾸지 않으려고) —
`--kinds` 로 골라서 본다.

```
python tools/ops/check_sidefx_readiness.py --kinds NAVER_AUTO_DISPATCH,GEOCODE_SWEEP,NOTIFICATION_ESCALATION,NAVER_ORDER_SYNC,NAVER_SETTLE_SYNC,RQ_WORKER
```

| worker_kind | 쓰는 곳 | 신선도 예산 | 멎으면 무슨 일이 안 일어나나 |
|---|---|---|---|
| `NAVER_AUTO_DISPATCH` | `run_naver_auto_dispatch.py --loop` (tick 60s) | 180초 | 평일 16:50 자동 발송처리가 조용히 안 나간다 |
| `GEOCODE_SWEEP` | `run_geocode_sweep.py --loop` (interval 60s) | 180초 | 좌표 없는 주문이 지도에서 계속 빠진다 |
| `NOTIFICATION_ESCALATION` | `run_notification_escalation.py --loop` (interval 60s) | 180초 | 늦어진 긴급 알림이 아무에게도 안 올라간다 |
| `NAVER_ORDER_SYNC` | `run_naver_order_sync.py --loop` (interval 300s) | 900초 | 스마트스토어 신규 주문이 FOMS 에 안 들어온다 |
| `NAVER_SETTLE_SYNC` | `run_naver_settle_sync.py --loop` (tick 60s, 05:30 창) | 180초 | 정산 데이터가 갱신되지 않는다 |
| `RQ_WORKER` | `tools/ops/run_rq_worker.py` (start.sh exec) | 900초 | 큐 소비가 멎는다 — 썸네일·지오코딩·푸시·채널톡 전부 |

- `RQ_WORKER` 예산이 큰 이유: 놀고 있는 rq 워커는 `worker_ttl - 15` = 405초마다만
  하트비트를 부른다(rq 기본값). 2주기 + 여유로 900초를 잡았다.
- **예산은 루프가 신고한 간격을 따른다.** 각 루프는 하트비트 metadata 에
  `interval_seconds` 를 싣고, 판정은 `max(등록부 값, 신고 x 3)` 를 쓴다. 그래서 간격을 env 로
  바꿔도(스테이징 수집 루프 실측 1800초) 판정이 따라온다. 위 표의 값은 신고가 없을 때의
  바닥이다.
- 그래도 손으로 덮어야 하면 `--max-heartbeat-age` 가 대상 kind 전부에 적용된다.

- 예산이 outbox 3종(30초)과 다른 이유: 두 루프는 tick 이 60초라 30초 예산이면 살아 있는
  루프를 죽었다고 판정한다. 3틱(180초) 동안 소식이 없으면 죽은 것으로 본다.
- `--kinds` 에 outbox kind 를 하나도 안 넣으면 PENDING lag·DEAD 는 **안 센다**(그 루프와
  무관한 이유로 not-ready 가 되지 않게).
- 등록되지 않은 kind 이름이나 빈 목록은 exit 2 (fail-closed). 판정 대상 정본은
  `foms/services/sidefx_worker.py` 의 `WORKER_KIND_SPECS` 다 — 새 루프에 하트비트를 붙이면
  여기 등록해야 누가 읽는다.
- 자동 조회는 아직 없다(운영 DB 자격증명이 GitHub 에 없다 — 드리프트 감사처럼 admin HTTP
  경로가 생겨야 매일 자동으로 볼 수 있다).

## 배포 (필독 — 2026-09-08 실측)

**이 서비스는 web·WORKER 와 따로 배포된다.** 그리고 2026-09-08 까지 **저장소 브랜치 트리거가
아예 없었다** — production 에 머지해도 SIDEFX 는 영원히 안 떴다. 9월 2일 코드가 6일간 그대로
돌았고, 그 사이 올린 outbox 관련 수정은 저장소에만 있었다.

* 원인: 서비스 생성 시 repo trigger 미연결(web·WORKER·FOMS-cron 은 `branch=production` 트리거
  보유, SIDEFX 만 `triggers=[]`). 2026-09-08 에 `serviceConnect(repo, branch=production)` 로 연결.
* **대시보드 `Redeploy` 로는 새 코드가 안 올라간다** — 직전 배포와 **같은 커밋**을 다시 실행한다
  (2026-09-08 실측: Redeploy 결과 sha 가 9월 2일 커밋 그대로).
* 최신 커밋 강제 배포(CLI 에 명령 없음, GraphQL)::

      mutation { serviceInstanceDeploy(serviceId:"<svc>", environmentId:"<env>", latestCommit:true) }

  토큰은 `~/.railway/config.json` 의 `user.token` 을 `Authorization: Bearer` 로 보내되
  **`User-Agent: railwayapp/<ver>` 헤더를 반드시 넣는다**(없으면 403).
* **판정은 로그 문구가 아니라 배포의 `meta.commitHash`** 로 한다. 컨테이너가 재기동돼도 커밋이
  같으면 옛 코드다.

## 장애 대응

| 증상 | 원인 후보 | 조치 |
|---|---|---|
| readiness heartbeat 미존재 | worker service 미기동/크래시 | Railway service 로그 확인, 재기동. env `DATABASE_URL` 확인 |
| PENDING lag 초과 | delivery 정체(handler 느림/예외 폭주, 배치 부족) | 로그의 `delivery step failed` 확인, handler 상태 점검. `--batch-size` 상향 검토 |
| scan lag 초과 | expiry/retention loop 정체 또는 advisory lock 경합 | 다른 replica/수동 실행이 lock 을 오래 잡는지 확인 |
| DEAD > 0 | handler 반복 실패 또는 NoHandler(handler 미배포) | `domain_side_effect_outbox` 의 `last_error` 조회로 원인 분류. handler 배포/수정 후 필요 시 해당 행을 PENDING 으로 수동 재큐 |
| lease 만료 누적 | worker 크래시 중 PROCESSING 잔류 | expiry scan 이 회수(만료 lease → PENDING backoff, attempts 소진 시 DEAD). scan 이 도는지 heartbeat 로 확인 |

## 단발 실행 (검증/수동)

`--loop` 없이 실행하면 delivery+expiry+retention 을 한 번씩 돌고 종료한다(cron·smoke 용):

```
python tools/ops/run_domain_side_effect_outbox.py --once
```

## graceful shutdown

worker 는 SIGTERM/SIGINT 에 현재 loop step 을 마치고 종료(exit 0)한다. Railway
redeploy 시 in-flight 처리를 안전하게 마감하며, 처리 중이던 PROCESSING 행은 lease 만료 뒤
다음 worker 의 expiry scan 이 회수한다(at-least-once — idempotency 는 handler 의
`provider_idempotency_key` 로 보장).
