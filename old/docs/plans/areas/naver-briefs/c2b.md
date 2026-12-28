# R18-c2 둘째 몫: 네이버 API 문의 남은 것
먼저 `/tmp/naver-briefs/common.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-c2b`.
고칠 파일: `foms/areas/naver/service/{client_base,client_settle,app_expiry}.py` 와 거기서 나누는 새 파일(service · queries 아래) · 시험 `tests/areas/naver/test_twin_c2b.py`. `client.py` 와 다른 `client_*` 는 끝났으니 읽기만 한다.
- `client_settle.py`: 같은 코드 셋(89 · 144 · 169줄 둘레)을 한 함수로 모은다. 나가는 요청의 주소 · 칸 차례 · 쪽 넘김이 같아야 한다. 고르는 값(기간 종류 · 정산 종류 등)의 갈래마다 견준다.
- `client_base.py`: `_header_text` 깊이 4 를 풀고, 설명글 날짜와 `noqa` 꼴을 고치고, 함수 안 redis import 를 위로 올린다. Redis 와 `threading` 잠금은 `foms.core` 문이 옛 동작(보관 이름 · 시간 · 끊겼을 때)과 똑같을 때만 바꾸고, 아니면 그대로 두고 까닭을 적는다. `REDIS_URL` 도 같다.
- `app_expiry.py`: `check_and_notify`(72줄)를 나눈다. 알림을 보내는 조건 · 받는 사람 · 글 · 한 번만 보내는 표시(설정 저장)를 그대로 둔다.
끝났다는 기준: `clean_area.py naver` 에 제 파일 줄 0(남으면 까닭) · 옛 시험(`naver.txt` · `naver_act.txt`) 초록.
