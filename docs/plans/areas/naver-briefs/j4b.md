# R18-j4 둘째 몫: 저절로 발송과 짝 없는 주문 찾기
먼저 `/tmp/naver-briefs/common.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-j4b`.
고칠 파일: `foms/areas/naver/service/{auto_dispatch,auto_dispatch_state,unlinked_matches}.py` 와 거기서 나누는 새 파일(SQL 은 queries 아래) · 시험 `tests/areas/naver/test_twin_j4b.py`.
까닭: 저절로 발송은 정한 시각에 사람 없이 돈다. 두 번 돌거나 안 돌면 바로 사고다.
- 나눌 함수: `find_unlinked_matches`(168, 갈래 20) · `run_auto_dispatch`(90).
- 오늘 이미 돌았는지 적는 설정의 이름과 값 모양, 언제 적는지, 대기열에 넣는 일의 이름과 받는 값은 그대로다. 설정은 `foms.core.settings` 로(common.md 끝), 대기열은 `foms.core.jobs` 에 같은 일을 하는 것이 있으면 그것으로 바꾼다. 일 이름이나 시간 제한이 달라지면 그대로 두고 까닭을 적는다.
- 스위치가 꺼진 때 · 오늘 이미 돈 때 · 대상이 없는 때 · 일부가 막힌 때 · 넣다가 실패한 때를 견준다.
- `dispatch_day.py` · `dispatch_preview.py` · `dispatch_targets.py` 는 다른 일꾼 몫이다. 읽기만 하고 이름을 그대로 부른다.
끝났다는 기준: `clean_area.py naver` 에 제 파일 줄 0(남으면 까닭) · 옛 시험(`naver.txt` · `naver_act.txt`)을 새 코드로 돌려 초록 · 돈 · 저장 · 막는 규칙의 틀린 사본이 살아남지 않음 · `test_new_areas.py` 초록 · APP_OK.
- 상태는 `foms.areas.naver.queries.job_state.saved_state` 로 읽고 `foms.core.settings.write_setting(..., description="네이버 발송처리 자동 실행 상태 (NAVER-AUTODISPATCH-01)")` 로 쓴다(`app_expiry.py` 가 본보기). `read_setting` 은 쓰지 않는다.
- 로거는 옛 모듈 이름 그대로 둔다. 대기열은 `foms.core.jobs`, 알림 받는 사람 붙이기는 `foms.core.notify.fan_out_new_notification` 으로 부른다.
