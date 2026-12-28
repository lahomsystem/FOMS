# Railway 운영 위험 고치기 — 묶음 셋 (2026-12-21)

상태: 승인(2026-12-21) — 셋 다 시작
관련: 점검 원장(저장소가 공개라 커밋하지 않는다) · `docs/specs/2026-09-29-nightly-cron-single-runner-spec.md` · `docs/specs/2026-09-29-worker-loop-supervisor-spec.md` · `docs/incidents/2026-09-09-worker-watchdog-false-stall-flap.md` · `docs/specs/2026-12-19-image-work-off-web_SPEC.md`
범위: 원장 M3(묶음 A) · H1 · H2 · M11 · M12(묶음 B) · H3 · H4 · H5 · M16 · M6(묶음 C). 나머지 항목은 이번에 고치지 않는다.

## 0. 한눈에

| 묶음 | 근본 원인 | 고치는 길 | 운영 env를 먼저 넣어야 하나 |
|---|---|---|---|
| A 밤 작업 실패 알림 | 밤 작업은 결과를 로그에만 남기고, 그 로그를 읽는 장치가 없다 | 실패하면 Sentry로 알리고, 시작 · 끝을 하트비트 표에 적어 매일 새벽 점검이 읽는다 | 예 (cron에 Sentry · R2 · 주소) |
| B 배포 때 멈춤 막기 | 스키마를 바꾸는 쪽(web predeploy)과 새 코드로 뜨는 쪽(배경 서비스 셋)이 서로 기다리지 않고, 마이그레이션에 기다림 상한이 없다 | 배경 서비스는 배포 전에 스키마가 최신이 될 때까지 기다린다. 마이그레이션에는 잠금 · 실행 상한과 다시 시도를 넣는다. 옛 코드를 깨는 스키마 변경은 시험이 막는다 | 아니요 |
| C 나머지 | 기본값이 "없음"이거나 "운영 실제 값"이라, 빠뜨려도 조용히 넘어간다 | web DB 연결 상한, 연결을 놓고 R2 부르기, 합본 사진 메모리 · CPU 묶기, 운영 기본값 없애기, R2 없으면 배포 막기, 멈춤 감시 빈틈 메우기 | 일부 (채널톡 방 · 주소) |

## 1. 묶음 A — 밤 작업 실패 알림 (M3)

### 1.1 근본 원인
`tools/cron/nightly.py:127-140`은 단계별 결과를 로그 한 줄로만 남기고 exit 1로 끝난다. cron 서비스에는 `SENTRY_DSN`이 없고 재시작도 없어서, 그 exit 1을 보는 사람도 장치도 없다. 밤 작업이 아예 돌지 않은 날도 같다.

### 1.2 고른 길과 버린 길
- **고른 길 — 두 길로 알린다.** 둘이 서로 기대지 않게 한다.
  1. 바로 알림: 단계가 실패하면 `nightly.py`가 Sentry에 한 건 올린다. 이미 있는 `foms/services/loop_heartbeat.py`의 `init_sentry_once` · `capture_exception(message)`을 쓴다.
  2. 다음 새벽 확인: `nightly.py`가 시작할 때와 끝날 때 하트비트 표에 `NIGHTLY_CRON` 행을 적는다. 이미 있는 03:50 점검(`.github/workflows/worker-heartbeat-daily.yml` → `/api/foms/ops/worker-heartbeats`)이 그 행을 읽어 빨강을 낸다. cron env가 잘못돼 Sentry가 안 가도 이 길은 산다. 필요한 것은 `DATABASE_URL`뿐이다.
- **버린 길**
  - 직원 폰 알림: 새벽 2시에 관리자 폰이 울린다. 사람이 손쓸 일이 아니라 개발 쪽이 볼 일이다.
  - 실패하면 Railway가 다시 돌리게 하기: 단계가 서로 독립이고 다음 밤이 곧 복구라, 다시 돌려도 얻는 것이 없다.
  - 새 점검 워크플로 만들기: 있는 것에 한 축만 더하면 된다.
- **`purge_cs_edit_photos` — R2 키를 cron에 넣는 쪽을 추천한다.**
  - 이유: 코드 변경이 0이다. 이 단계는 처음부터 R2를 전제로 쓰였다(`tools/cron/purge_cs_edit_photos.py:4`). 지울 줄이 없으면 저장소를 열지 않고 exit 0이라, 지금 매일 실패하고 있다고 볼 근거는 없다.
  - 옮기는 쪽을 버린 이유: cron에는 Redis가 없어 큐에 넣을 수 없다. WORKER에 하루 한 번 도는 루프를 새로 만들면 프로세스 하나와 하트비트 종류 하나가 늘어난다.
  - 넣는 방법: 값을 복사하지 말고 Railway의 참조 변수로 web 값을 가리키게 한다(키를 돌릴 때 같이 바뀐다).

### 1.3 코드 쪽 변경
| 파일 · 함수 | 바꾸는 것 |
|---|---|
| `tools/cron/nightly.py:127 main` | ① 맨 앞에서 `init_sentry_once()` ② 시작 하트비트(`phase=running`) ③ 스키마 확인(2.2절 — 뒤처졌으면 단계를 건너뛰고 실패로 끝낸다) ④ 끝 하트비트(`phase=done`, 실패한 단계 이름, 단계 수, 걸린 시간) ⑤ 실패가 있으면 Sentry 한 건 — 단계 이름과 종료 코드만 싣고 손님 정보는 싣지 않는다 ⑥ 끝나기 전에 Sentry를 비운다. 하트비트 쓰기가 실패해도 단계는 돈다(경고 로그 + Sentry). |
| `foms/services/sidefx_worker.py:43-63, 87` | `WORKER_KIND_NIGHTLY_CRON = "NIGHTLY_CRON"`을 등록한다. 신선도 예산은 25시간(90000초)이고, 간격은 신고하지 않는다. 종류마다 "어느 서비스 것인가"(worker / sidefx / cron) 표시를 더한다 — 3.5절이 같이 쓴다. |
| `foms/api/ops_worker_heartbeat.py:61 summarize_heartbeats` | 밤 작업 축을 더한다. 행이 없거나, 25시간 넘게 묵었거나, 실패한 단계가 있거나, 90분 넘게 `running`이면 not-ready로 보고 까닭을 `failures`에 싣는다. |
| `tools/ops/heartbeat_report_http.py:84 render_summary` | 요약 표에 밤 작업 줄(끝난 시각 · 실패한 단계)을 넣는다. |

시작 때도 적는 까닭: 끝에만 적으면 하루 거른 날을 하루 늦게 안다. 시작에 적으면 정상일 때 약 1시간 50분, 거른 날 약 25시간 50분으로 갈린다.

### 1.4 운영 env에 넣을 키 (사람 승인 뒤 총괄이 넣는다)
FOMS-cron(운영 · 스테이징 둘 다): `SENTRY_DSN` · R2 4종 · `FOMS_BASE_URL`(3.3절에서 기본값을 없애기 때문에 필요하다).

### 1.5 나가는 순서 · 스위치
env 넣기 → 코드. 스위치는 없다. 코드가 먼저 나가도 탈은 없다(Sentry는 DSN이 없으면 아무것도 안 하고, 하트비트는 DB만 쓴다).

### 1.6 막는 시험
- `tests/domains/test_nightly_cron_runner.py`: 실패한 단계가 있으면 Sentry 호출 1번 + 끝 하트비트에 그 이름이 실린다 / 다 성공이면 호출 0번 / 하트비트 쓰기가 터져도 단계는 다 돈다 / 스키마가 뒤처졌으면 단계를 하나도 안 돌리고 실패한다.
- `ops_worker_heartbeat` 시험: 행 없음 · 묵음 · 실패 있음 · 안 끝남이 각각 not-ready, 정상은 ready(음성 대조군).
- `tests/domains/test_loop_heartbeat_wiring.py`: 새 종류가 등록부에 있다.

### 1.7 위험 · 되돌리기
- 운영 승격 날 첫 밤 작업 전에 03:50 점검이 돌면 "행 없음"으로 한 번 빨개질 수 있다.
- Railway cron이 50분 넘게 늦게 뜨면 헛빨강이 난다.
- 되돌리기: 커밋을 되돌린다. 하트비트 행은 남아도 해가 없다.

## 2. 묶음 B — 배포 때 멈춤 막기 (H1 · H2 · M11 · M12)

### 2.1 근본 원인
- H1: 마이그레이션은 web의 predeploy에서만 돈다. `railway-worker.toml` · `railway-domain-sidefx.toml` · `railway-cron.toml`에는 `preDeployCommand`가 없어서 셋은 스키마를 기다리지 않고 새 코드로 뜬다. `railway.toml`의 "worker/cron도 이 파일을 상속" 주석은 실제와 다르다.
- H2: `migrations/env.py`의 advisory lock은 끝없이 기다린다. 연결에 `lock_timeout` · `statement_timeout`이 없고, 한 배포의 마이그레이션 전부를 한 트랜잭션으로 묶는다. 그래서 한 마이그레이션의 `SET LOCAL lock_timeout`이 뒤 마이그레이션에 새어 든다.
- M11: 옛 코드가 새 스키마로 도는 창을 깨는 변경(칸 지우기 · NOT NULL · 이름 바꾸기)을 막는 시험이 없다.
- M12: `tools/ops/ensure_schema.py`가 alembic 밖에서 ALTER를 하고 버전 표를 손으로 고친다. 같은 칸을 사슬 안의 `designer_wdplanner_v2_fix`가 이미 만든다.

### 2.2 H1 — 배경 서비스가 스키마를 기다리게
- **고른 길: 배포 전 검사(preDeployCommand)에서 기다린다.**
  - 새 파일 `tools/ops/wait_for_schema.py`: 코드의 head를 `ScriptDirectory`로 읽고, DB의 `alembic_version`을 3초마다 읽는다. 같으면 exit 0. DB가 더 앞서면(롤백 등) 경고 후 exit 0. 뒤처져 있으면 기다리고, 상한 `FOMS_SCHEMA_WAIT_SECONDS`(처음 값 900초)를 넘으면 exit 1. `0`이면 건너뛴다.
  - `predeploy.sh`에 갈래를 만든다. `sh predeploy.sh`(web, 지금처럼 마이그레이션) / `sh predeploy.sh wait <worker|sidefx|cron>`(env 검사 → 스키마 기다리기).
  - toml 셋에 `preDeployCommand = "sh predeploy.sh wait <이름>"`을 넣고 `railway.toml`의 틀린 주석을 고친다.
  - cron은 02:00에 돌므로 `nightly.py` 맨 앞에서도 스키마 확인을 0번째 단계로 돌린다.
- **900초인 까닭**: 네 서비스 빌드가 따로 돌아, web 빌드가 늦는 만큼과 마이그레이션 시간을 다 덮어야 한다.
- **전제**: predeploy가 실패하면 Railway가 옛 배포를 그대로 둔다. 배경 서비스에서도 그런지는 스테이징에서 확인한다.
- **버린 길: 부팅 때 기다리기.** 상태 확인이 없는 서비스는 컨테이너가 뜨는 순간 옛 것이 내려갈 수 있다. 배경 서비스에서 predeploy가 안 도는 것으로 확인되면 이 길로 바꾼다(상한을 넘겨도 죽지 않고 Sentry로 알린다).

### 2.3 H2 — 마이그레이션 상한과 다시 시도
| 파일 | 바꾸는 것 |
|---|---|
| `migrations/env.py` | ① advisory lock을 `pg_try_advisory_lock`으로 2초마다 시도, 상한 `FOMS_ALEMBIC_LOCK_WAIT_SECONDS`(600초), 넘으면 쥔 쪽을 찍고 실패 ② 연결 `options`로 `lock_timeout`(`FOMS_MIGRATION_LOCK_TIMEOUT_MS`, 5000)과 `statement_timeout`(`FOMS_MIGRATION_STATEMENT_TIMEOUT_MS`, 120000), PostgreSQL에서만 ③ `transaction_per_migration=True` |
| `tools/ops/run_migrations.py` (새) | `alembic upgrade head`를 부르고, 잠금 실패(55P03)일 때만 5 · 10 · 20 · 30 · 30초 쉬고 모두 6번 시도. 다른 오류는 다시 하지 않는다. 끝내 실패하면 Sentry + exit 1(되돌린 배포는 예외로 통과한다: `2026-12-23-web-rollback-across-migration_SPEC.md`) |
| `predeploy.sh` | `alembic upgrade head` → `python tools/ops/run_migrations.py` |
| `migrations/ddl_helpers.py` (새) | `CONCURRENTLY`용 묶음: `autocommit_block` 안에서 두 상한을 0으로 풀고 끝나면 `RESET` |

- `options`로 주는 까닭: `SET`은 트랜잭션이 되돌려지면 같이 사라진다. `options` 값은 `RESET`의 기준값이 된다.
- `CONCURRENTLY`만 상한을 푸는 까닭: 끊기면 INVALID 인덱스가 남고 다음 시도의 `IF NOT EXISTS`가 지나친다. 쓰기를 막지 않으니 풀어도 된다.
- 잠금 5초 · 6번인 까닭: ALTER가 줄을 서는 동안 그 표 요청도 뒤에 선다. 한 번에 길어야 5초 멈칫한다.
- 실행 120초인 까닭: 표를 통째로 다시 쓰는 변경이 주문 표를 잠근 채 끝없이 도는 것을 막는다.
- 실패하면: 앞선 마이그레이션은 커밋된 채 남고, web · 배경 서비스는 옛 코드로 남는다. 다시 올리면 멈춘 데서 이어 간다.

### 2.4 M11 — 옛 코드를 깨는 변경을 시험이 막는다
새 시험 `tests/contracts/runtime/test_migration_backward_compat.py`. `migrations/versions/*.py`의 `upgrade()`만 읽는다.
- 잡는 것: 칸 · 표 지우기, 이름 바꾸기, NOT NULL로 조이기, 서버 기본값 없는 NOT NULL 칸, 형 바꾸기, `op.execute` 안의 같은 SQL.
- 통과 조건: `# compat: old-code-safe — <까닭>` 줄.
- `autocommit_block` · `CONCURRENTLY`를 쓰는 파일은 2.3의 묶음을 써야 한다.
- 지금 파일은 기준 목록에 얼려 두고 새 파일만 본다. `autocommit_block`을 쓰는 14개 가운데 운영에 아직 안 나간 것은 묶음을 쓰게 고친다.
- AGENTS.md Database 줄: "지우기 · 이름 바꾸기 · NOT NULL은 두 번에 나눠 낸다 — 먼저 코드, 다음 배포에 스키마".

### 2.5 M12 — `ensure_schema.py` 걷어내기
운영 · 스테이징에서 그 칸 5개와 `alembic_version`을 읽어 확인한 뒤 `predeploy.sh` 호출과 파일을 지운다. 확인 전에는 지우지 않는다.

### 2.6 나가는 순서 · 스위치
스테이징에서: ① 2.3 · 2.4 → predeploy 로그 확인 ② 2.2 → 배경 서비스 배포 로그에 "기다림" 줄, 상한 5초로 옛 배포가 남는지 확인 ③ 2.5.
끄는 스위치: `FOMS_SCHEMA_WAIT_SECONDS=0`, 두 상한 env `0`.

### 2.7 막는 시험
- `tests/postgres/test_migration_chain.py` 사슬 왕복.
- PG 레인: 잠긴 표 → 5초 안에 55P03 / 되돌린 뒤에도 `SHOW lock_timeout` 유지 / 묶음 안에서는 0, 나오면 복귀 / advisory lock 상한 뒤 실패 / 둘째 실패해도 첫째 남음.
- `run_migrations.py`: 55P03만 다시.
- `wait_for_schema.py`: 같음 · 뒤처짐 · 앞섬 · 상한 초과 · 접속 오류.
- 계약 시험: toml 셋에 `preDeployCommand`, `predeploy.sh`에 맨몸 `alembic upgrade` 없음.

### 2.8 위험 · 되돌리기
- "잠금 못 잡음"으로 배포가 실패하는 일이 새로 생긴다. 지금은 조용히 멈춰 서는 것이니 더 나은 실패다.
- 배경 서비스 배포가 길면 15분 늦어진다. 마이그레이션이 없으면 몇 초다.
- 되돌리기: toml 줄 지우기 또는 스위치 0, `env.py`는 커밋 되돌리기.

## 3. 묶음 C — 나머지 (H3 · H4 · H5 · M16 · M6)

### 3.1 H3 — web DB 연결 상한 · 연결을 쥔 채 R2 부르기
- 근본 원인: web 연결에 실행 상한과 트랜잭션 안 놀기 상한이 없다(`db.py`). 공유 내려받기 두 길과 주문 첨부 올리기가 트랜잭션을 연 채 R2를 부른다.
- 상한: `db.py`가 `FOMS_DB_STATEMENT_TIMEOUT_MS` · `FOMS_DB_IDLE_IN_TX_TIMEOUT_MS`를 `options`로 준다. 없거나 0이면 지금처럼. 처음 값은 `start.sh` web 갈래에서만(60초 · 300초). WORKER · cron · predeploy · 손 스크립트는 그대로.
- 연결 놓기: 필요한 값을 꺼낸 뒤 트랜잭션을 끝내고 R2를 부르고, 기록은 새 트랜잭션으로. 첨부 올리기는 적다가 실패하면 올린 파일을 지운다.
- 순서: 연결 놓기 먼저, 상한은 스테이징에서 며칠 본 뒤.
- 시험: 저장소를 부르는 순간 세션이 트랜잭션 밖인가(세 길, 지금 코드는 빨강) / `db.py` options 글자 / `start.sh` 계약 / PG 레인에서 상한 넘는 `pg_sleep`이 끊김.
- 위험: web에서 60초 넘는 조회나 트랜잭션을 연 채 오래 걸리는 바깥 호출이 더 있으면 끊긴다 — 먼저 훑는다(U0).

### 3.2 H4 — 공유 합본 사진의 메모리 · CPU
- 근본 원인: 합본이 모든 장을 원본 크기로 한꺼번에 풀어 들고, 줄이기가 web 일꾼 안에서 그대로 돈다.
- 바꾸는 법: 첫 바퀴는 머리만 읽어 배치 → 둘째 바퀴는 한 장씩 풀고 닫기 → 전체를 `run_cpu`로 → 프로세스마다 한 번에 하나, 20초 넘게 기다리면 "잠시 후 다시" 503 → 받은 원본 바이트 합계에 zip과 같은 상한 → 요청 한도 세는 기준 바로잡기.
- 결과 그림은 지금과 같다(폭 1400 · 1,600만 화소 · LANCZOS). 미리 줄여 읽기는 도면 가는 선 화질 때문에 쓰지 않는다.
- 시험: 동시에 열린 원본 1장 이하 / 결과 PNG가 고치기 전과 같음 / `run_cpu` 거침 / 둘째 요청 503.

### 3.3 H5 — 운영 실제 값이 기본값
- 근본 원인: `foms/services/channel_policy.py`의 방 번호 7개 기본값이 운영 실제 방이고, 서버 주소 기본값이 파일마다 다르다(운영 · 스테이징 섞임).
- 바꾸는 법: 방 번호 기본값을 없애고, env가 없으면 "방이 정해지지 않음" 오류(`ChannelGroupRetiredError`와 같은 부모 — 부르는 곳 네 군데가 지금처럼 "안 보냄 + 기록"). 주소는 도우미 하나에서만 읽고 기본값을 없앤다. 없으면 링크가 든 글을 보내지 않고 기록한다.
- 운영 env(코드보다 먼저, 있는지부터 본다): web · WORKER 등에 `CHANNEL_GROUP_*` 7개 · `FOMS_BASE_URL`. 값은 지금 코드 기본값 그대로.
- 빠뜨림 막기: 3.4의 배포 전 env 검사가 운영에서 이 키가 없으면 배포를 막는다. 스테이징은 방 번호가 없어도 통과(안 나가는 것이 바라는 모습), 주소는 꼭 있어야 한다.
- 시험: env 없으면 오류 · 있으면 그 값 / 코드에 숫자 방 번호 · 서버 주소 기본값이 남지 않았는지 훑기.
- 위험: env 전에 코드가 나가면 채널톡 알림이 멈춘다 — 배포 전 검사와 같은 배포로 낸다.

### 3.4 M16 — R2가 없으면 조용히 컨테이너 디스크에 저장
- 근본 원인: `foms/services/storage.py`가 Railway에서 R2 키가 빠져도 경고만 찍고 `local`을 돌려준다.
- 바꾸는 법: ① Railway에서 R2 키가 없으면 오류(`FOMS_ALLOW_LOCAL_STORAGE=1`일 때만 예외, 로컬 개발은 그대로) ② 새 `tools/ops/preflight_env.py`: 서비스별 꼭 있어야 할 키 목록, 빠진 키 이름만 찍고 exit 1(값은 안 찍는다). `predeploy.sh` 두 갈래 맨 앞에서 부른다 — 기동이 아니라 배포를 막아 옛 배포가 산 채로 실패한다.
- 목록: web · worker = R2 4종 + 주소 + (운영만) 방 번호 7개 / cron = R2 4종 + 주소 / sidefx = 조사 결과에 따른다.
- 순서: ② 먼저, ①은 SIDEFX · cron 저장소 길 조사 뒤.
- 시험: 서비스 · 환경별 빠진 키 / Railway+키 없음 → 오류, 예외 스위치 → local, 로컬 → local / 기존 저장소 시험 통과.
- 위험: 스테이징에 R2 키가 없으면 스테이징 배포가 막힌다(먼저 확인).

### 3.5 M6 — 멈춤 감시 빈틈
- 근본 원인: 감시가 기본으로 꺼져 있고(`foms/services/worker_watchdog.py`), 감시 목록을 손으로 적어 4종이 빠졌고, 감독자는 죽은 자식만 다시 띄우고 매달린 자식은 둔다(`tools/ops/worker_supervisor.py`).
- 바꾸는 법: ① 감시 목록을 등록부(1.3의 "어느 서비스" 표시)에서 뽑는다 ② 기본값을 켬으로(`0`이어야 꺼짐) ③ `emit_heartbeat`가 "살아 있음" 파일을 건드리고, 감독자는 `max(예산 × 2, 600초)` 넘게 묵으면 TERM → KILL. 동작 `FOMS_SUPERVISOR_STALL_ACTION` = `log`(처음 값) | `kill` | `off`. 감독자는 DB를 열지 않는다.
- 순서: ① ② → 운영 SIDEFX env 확인 → ③ `log`로 한 주 → 헛잡힘 없으면 `kill`(사람 승인).
- 시험: 목록 = 등록부, 기본 켬 / 묵은 파일 → log는 기록만, kill은 TERM→KILL→다시 띄움, 막 뜬 자식은 봐줌 / DB 쓰기 실패해도 파일은 건드림.
- 위험: 관리자 폰에 "자동 처리가 멈췄습니다"가 다시 갈 수 있다(9월 헛알림 원인은 이미 고쳐짐). `kill`은 도는 큐 작업을 끊을 수 있어 `log`부터 한다.

## 4. 일꾼 단위 (같은 파일을 둘이 고치지 않는다)

| 단위 | 누구 · 크기 | 파일 | 완료 기준 |
|---|---|---|---|
| U0 조사 | Explore · low | (읽기만) | SIDEFX · cron 저장소 길 / 방 번호 · 주소 쓰는 서비스 / web에서 트랜잭션 연 채 바깥 부르는 길 · 60초 넘을 조회 / `autocommit_block` 14개 |
| U1 배포 전 검사 | fixer · high | `predeploy.sh` · `railway*.toml` · `wait_for_schema.py` · `preflight_env.py` · (확인 뒤) `ensure_schema.py` 지우기 | 2.2 · 2.5 · 3.4 ② 시험 |
| U2 마이그레이션 상한 | Opus · high | `migrations/env.py` · `run_migrations.py` · `ddl_helpers.py` · PG 시험 | 2.7 PG 시험 다섯 |
| U3 스키마 변경 지킴이 | fixer · medium | `test_migration_backward_compat.py` · 기준 목록 | 지금 파일 통과, 일부러 만든 위반 여섯 빨강 |
| U4 하트비트 · 감시 | fixer · high | `sidefx_worker.py` · `ops_worker_heartbeat.py` · `heartbeat_report_http.py` · `worker_watchdog.py` · `run_domain_side_effect_outbox.py` | 1.6 · 3.5 ① ② 시험 |
| U5 밤 작업 | fixer · medium (U4 뒤) | `tools/cron/nightly.py` · 시험 | 1.6 밤 작업 시험 |
| U6 매달린 자식 | Opus · high | `worker_supervisor.py` · `loop_heartbeat.py` | 3.5 ③ 시험 |
| U7 web 연결 상한 | Opus · high | `db.py` · `start.sh` | 3.1 상한 시험 |
| U8 공유 길 | Opus · high | `foms/api/share.py` | 3.1 연결 놓기 · 3.2 시험 |
| U9 첨부 올리기 | fixer · high | `foms/api/files/order_routes.py` | 올리는 순간 트랜잭션 밖, 실패 시 파일 지움 |
| U10 운영 기본값 | fixer · medium | `channel_policy.py` · `channel_client.py` · `share_consult.py` · 주소 도우미 | 3.3 시험 |
| U11 저장소 | fixer · medium (U0 뒤) | `foms/services/storage.py` | 3.4 ① 시험 |
| 검토 | reviewer(Opus) · high, U2 · U7은 Fable 한 번 더 | 단위별 diff | 설계서와 어긋난 곳 · 음성 대조군 빠진 곳 |

## 5. 운영에 나가는 순서
1. 운영 · 스테이징 읽기 확인(7절).
2. 사장님 승인 뒤 env를 넣는다(1.4 · 3.3).
3. B를 스테이징에서 2.6 순서대로 보고 운영에 낸다.
4. A.
5. C의 연결 놓기 · 합본(3.1 앞부분 · 3.2).
6. C의 기본값 · 배포 전 검사 · 저장소(3.3 · 3.4).
7. C의 감시(3.5 ① ②).
8. web 연결 상한(3.1 뒷부분).
9. 한 주 뒤 매달린 자식 `kill`.

## 6. 사장님께 여쭐 것
1. 밤 작업 실패 알림은 개발 쪽(Sentry 메일 · 새벽 점검)만 — 직원 폰은 안 보낸다.
2. 운영 설정에 값 넣기(cron: 오류 알림 주소 · 파일 저장소 열쇠 · 서버 주소 / web · WORKER: 채널톡 방 번호 7개, 지금 값 그대로).
3. 스테이징에서 실제 직원 채널톡 방으로 글이 나가는 것을 막기.
4. "자동 처리가 멈췄습니다" 폰 알림을 기본으로 켜기.
5. 멈춘 배경 작업 자동 재시작 — 첫 한 주는 기록만.
6. 배포 때 잠금을 못 잡으면 배포를 실패로 끝내고 다시 올리기.
7. 합본 사진을 동시에 여럿이 받으면 "잠시 후 다시" 안내가 뜰 수 있음.

### 6.1 사장님 답 (2026-12-21, 질문 창 원문)
- 설계 승인: "셋 다 시작 (추천)"
- 운영 설정 값 넣기: "넣어도 됨 (추천)"
- 스테이징에서 실제 직원 채널톡 방 막기: "지금처럼 둔다" → 스테이징도 실제 방으로 계속 보낸다. 3.3에서 기본값을 없애므로 스테이징 web · WORKER에도 방 번호 7개를 넣어 지금 동작을 지킨다. 배포 전 검사는 스테이징에서도 방 번호를 요구한다.
- 멈춤 폰 알림 기본 켜기: "켠다 (추천)" — 자동 다시 켜기는 첫 한 주 `log`.

## 7. 확인 못 한 것 · 먼저 읽어 볼 것
- Railway 동작: 배경 · cron 서비스에서 `preDeployCommand`가 도는지, 실패하면 옛 배포가 남는지, predeploy 시간 상한, `drainingSeconds` — 스테이징 배포 로그로 본다.
- 운영 DB(읽기만): `SHOW statement_timeout` · `SHOW idle_in_transaction_session_timeout`, `DATABASE_URL`의 `options`, `alembic_version`, designer 칸 5개(스테이징도).
- 운영 env(키 이름만): web · WORKER의 방 번호 7개 · `FOMS_BASE_URL`, SIDEFX의 `FOMS_WORKER_WATCHDOG_ENABLED` · R2 키, 스테이징 web · WORKER · cron의 R2 · 주소.
- 지난 밤 작업의 실제 결과, web에서 60초 넘는 조회, 밤 단계 가운데 Redis · 문자 발송 열쇠가 필요한 것.

## 8. 하지 않는 것
- 원장의 나머지 항목(M1 · M2 · M4 · M5 · M7~M10 · M13~M15 · M17 · 낮음 전부)
- web 연결 수 늘리기(증상만 덮는다)
- `CHANNEL_PUSH_ENABLED`를 스위치로 만들기
- 직원 화면 바꾸기
- DB 연결 `application_name` 달기(원장 L15) — U7에 한 줄로 넣을지는 총괄이 정한다
