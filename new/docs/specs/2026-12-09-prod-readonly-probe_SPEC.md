# 운영 읽기 전용 확인 도구 — railway ssh 질문 줄이기 (2026-12-09)

상태: 사장님 승인(2026-12-09) · 만드는 중. 운영 DB 에 역할 만들기도 허락받음. 결과 200줄 상한 승인.

## 1. 왜 만드나

- 사장님 말씀(2026-12-09): "bypassmermission 인데도 물어 보는게 너무 많은데 왜 그런지 검토 해 봐" → 고칠 것으로 "읽기만 하는 railway ssh 는 안 묻게"를 고르셨다.
- 안전 훅 기록(`docs/harness/logs/SHELL_GUARD_LOG.md`)을 세어 보니 11월 25일 뒤로 가장 많이 물은 것이 `railway ssh` 115번이다. 묻는 횟수 전체(하루 40~50번)에서 가장 큰 몫이다.
- 그런데 이 명령은 대부분 운영 서버에서 `python scripts/...` 나 `python -c` 를 돌린다. python 은 운영 DB 를 고칠 수도 있고 알림톡 · 네이버 같은 바깥 서비스를 부를 수도 있다. 그래서 명령 글자만 보고 "읽기만 한다"고 가려낼 수가 없다. 지금처럼 모든 `railway ssh` 를 묻는 것은 그래서 맞는 판단이었다.
- 해법은 하나다. 읽기만 할 수밖에 없는 길을 따로 만들고, 그 길만 묻지 않고 통과시킨다.

## 2. 무엇을 만드나

### 2.1 DB 읽기 전용 역할 (진짜 안전장치)

- PostgreSQL 에 `foms_ro` 역할을 만든다. 할 수 있는 일은 `SELECT` 하나뿐이다(public 스키마 모든 표 + 앞으로 생길 표).
- 이 역할은 **로그인하지 못한다(NOLOGIN) · 비밀번호가 없다.** 비밀번호를 만들면 Railway 환경변수에 넣는 명령 줄에 그 값이 드러나고, 안전 훅이 묻는 명령을 글자 그대로 `SHELL_GUARD_LOG.md` 에 적기 때문이다(git 에는 안 올라가지만 비밀번호가 디스크 기록에 남는 것 자체를 피한다). 그래서 새 비밀을 아예 만들지 않는다.
- 도구는 원래 `DATABASE_URL` 로 붙은 뒤, 한 거래(트랜잭션) 안에서만 이 역할로 바꿔 물음을 돌린다(2.2).

역할을 만드는 SQL(스테이징 먼저, 운영은 한 번만 — 사장님 허락 2026-12-09 받음):

```sql
CREATE ROLE foms_ro NOLOGIN;
GRANT USAGE ON SCHEMA public TO foms_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO foms_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO foms_ro;
```

### 2.2 확인 도구 `scripts/maintenance/readonly_probe.py`

- 받는 것은 `--sql "<물음 한 개>"` 또는 같은 물음을 UTF-8 base64 로 바꾼 `--sql-b64 <값>` 하나다.
- 12-09 스테이징에서 해 보니 `railway ssh` 는 따옴표를 한 겹 벗겨 원격 셸에 넘긴다. 그래서 `--sql` 은 원격용 따옴표를 한 겹 더 싸서 `--sql "'SELECT count(*) FROM orders'"` 처럼 쓴다. 이렇게 싸면 물음 안에 홑따옴표(글자 값)를 넣을 수 없으므로, 글자 값이 든 물음은 `--sql-b64` 로 보낸다(사장님 승인, 12-09). 풀어낸 물음도 똑같이 검사한다.
- 받아 주는 물음은 `SELECT` · `WITH ... SELECT` · `EXPLAIN`(ANALYZE 없이)으로 시작하는 한 문장이다. 그 밖은 실행하지 않고 끝낸다.
- 돌리는 순서: `BEGIN READ ONLY` → `SET LOCAL ROLE foms_ro` → `SET LOCAL statement_timeout = '15s'` → 물음 → `ROLLBACK`.
  - 읽기 전용 거래라 표에 쓰는 일은 DB 가 거절한다. 거래가 시작된 뒤에는 읽기 · 쓰기 방식을 바꿀 수 없다.
  - 역할을 바꿨으므로 권한도 `foms_ro` 기준이다. 관리자 전용 함수도 거절된다.
  - 다시 관리자 역할로 돌아가는 길(`set_config` · `RESET` · `SET ROLE`)과 바깥으로 나가는 함수(`dblink` · `lo_` · `pg_read` · `pg_terminate` · `pg_cancel` · `COPY`)가 물음 글자에 들어 있으면 실행하지 않는다.
- `foms_ro` 역할이 없으면 원래 권한으로 돌리지 않고 오류를 내고 끝낸다.
- 결과는 최대 200줄까지 표로 찍는다. 200줄이 넘으면 "200줄에서 끊음"이라고 알린다.
- 앱(`app.py`)을 불러오지 않는다. 그래서 알림 · 큐 · 바깥 API 가 깨어날 일이 없다.

### 2.3 안전 훅 바꾸기 (`tools/harness/guard_policy.py` `_classify_railway`)

다음 모양과 글자 그대로 맞을 때만 묻지 않고 통과시킨다.

```
railway ssh [-s <서비스>] [-e <환경>] [-p <프로젝트>] -- python scripts/maintenance/readonly_probe.py --sql "<물음>"
```

- 명령 한 덩어리 전체가 이 모양이어야 한다. 앞뒤에 `&&` · `;` · `|` · 넘겨쓰기(`>`)가 붙으면 지금처럼 묻는다.
- 물음 글자 안에 `$` · 역따옴표 · 역슬래시 · `;` · 줄바꿈이 있으면 묻는다. 운영 서버 셸이 이 글자를 명령으로 읽을 수 있어서다.
- `--sql` 대신 `--sql-b64 <값>` 도 같은 모양으로 통과한다. 값은 base64 글자(영문 · 숫자 · `+` · `/` · 끝의 `=`)만 된다.
- 다른 스크립트, `python -c`, 대화형 `railway ssh` 는 지금처럼 묻는다.

## 3. 시험

- `tests/harness/test_guard_policy.py`: 통과해야 하는 모양 1개와 물어야 하는 모양들(뒤에 `&&` 붙임 · 파이프 · 다른 스크립트 · `python -c` · `--` 빠짐 · 물음 안에 `$` · `;` · 역따옴표)을 넣는다.
- `readonly_probe.py` 시험: `INSERT` · `UPDATE` · `DELETE` · 두 문장 · `EXPLAIN ANALYZE` 를 거절하는지, 환경변수가 없을 때 `DATABASE_URL` 로 넘어가지 않는지 본다.
- 스테이징 실제 확인: 도구 순서 그대로(읽기 전용 거래 + `foms_ro`) `UPDATE` 를 보내면 DB 가 거절하는지 한 번 본다.

## 4. 순서

1. 이 설계서 승인
2. 스테이징 DB 에 `foms_ro` 만들기
3. 도구 · 훅 · 시험 만들기 → deploy push
4. 운영 DB 에 `foms_ro` 만들기(한 번)
5. 운영 승격(이 세션 커밋만)

## 5. 하지 않는 것

- `python -c` 나 다른 스크립트를 통과시키는 일. DB 가 읽기 전용이어도 바깥 서비스를 부를 수 있어서 하지 않는다.
- 묻는 횟수 2위 `checkout --`(45번)와 3위 DB 쓰기 SQL(21번)은 이번 범위가 아니다.

## 6. 사장님 답 (2026-12-09)

- 운영 DB 에 읽기 전용 역할 만들기: "만들어도 돼요"
- 결과 200줄 상한: 위 물음에 함께 넣어 승인받음.

## 7. 남는 위험

- `foms_ro` 도 고객 개인정보를 읽을 수 있다. 지금 `railway ssh` 로 읽던 범위와 같고, 늘어나는 것은 없다.
- 정확히 몇 번이 줄어들지는 미리 잴 수 없다. 기록에 남은 명령 글자가 표 칸 때문에 잘려 있기 때문이다. 만든 뒤 한 주 동안 기록을 다시 세어 본다.
