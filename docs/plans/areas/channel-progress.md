# 채널톡 구역 진행 글

- **지금 하는 것**: 없다. 날마다 쓰는 화면을 먼저 하기로 해서 2026-12-25 에 멈췄다. 전체 총괄이 깨우면 이어서 한다.
- **다음에 할 것**:
  1. `git fetch origin && git merge origin/clean/base` 를 하고, 새 컴퓨터면 `bash tools/qa/cloud_ready.sh` 를 돌린다.
  2. `tools/qa/moves/channel/R9-m1.json` 과 `R9-m2.json` 의 `keep_calling` 에 바탕 문을 더 적는다(아래 '이어서 할 때 볼 것').
  3. 두 표를 `move_code.py … --write` 로 옮기고 `same_code.py` 로 견준다.
  4. 큰 함수를 나누고(R9-p1 ~ i2), 견주기에 쓸 가짜 채널톡과 준비물을 만든다(R9-f1 · f2).

새 코드는 아직 한 줄도 없다. 시험과 견주기도 아직 돌리지 않았다.

시작 커밋은 `123bc64b0` 이다.

## 작업

| 작업 | 상태 |
|---|---|
| R9-m1 · m2 도구로 옮기기 | 미리 보기만 했다. 둘 다 종료 0 이고, 아직 옮기지 않았다 |
| R9-p1 · p2 · p3 보내기 손보기 | 아직 |
| R9-i1 · i2 받기 손보기 | 아직 |
| R9-f1 · f2 준비물 | 아직 |
| R9-s1 스위치 달기 | 아직 |
| R9-c1 · c2 견주기 | 아직 |

## 정한 것과 까닭

- R9-w1(워커가 새 코드를 부르게 하기)과 R9-x1(옛 코드 지우기)은 스위치를 켠 뒤의 일이라 이번에 하지 않는다.
- R9-o1(`channel_order`)은 옮기지 않기로 이미 정해져 있다.
- 채널톡 통로 넷은 옛 자리에 두고 `foms/core/channeltalk.py` 로 부른다.

## 이어서 할 때 볼 것

- 지금 두 표의 `keep_calling` 에는 `get_db` · `login_required` · `log_access` 셋뿐이다. 옛 코드가 부르는 것 가운데 채널톡 통로(`channel_client`), 대기열(`jobs.queue`), 시각(`datetime_kst`), 파일(`storage`), 주문 고치기(`execute_order_mutation`), `role_required`, `db_session` 은 `foms/core/` 에 문이 있으니 이름을 맞춰 보고 더한다.
- 환경 값은 `env_text` 로 읽고 옛 셈을 그대로 옮긴다. `channel_security.py` 는 `false` 만 아니면 켜지고, `channel_integration.py` 는 `true` 일 때만 켜진다.
- `channel_functions.py` 와 `channel_webhooks.py` 는 파일을 읽을 때 설정 검사(`validate_function_config` · `validate_webhook_config`)를 부른다. 도구가 옮기지 않으니 새 주소 모듈에 직접 적는다.
- 웹훅 서명 확인(`verify_webhooks_signature`)도 표에 없다. 새 주소 함수가 스스로 서명을 보게 한다.
- 가짜 채널톡 응답기는 `tools/qa/fixtures/` 에 없어서 새로 만들어야 한다.
