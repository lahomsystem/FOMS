# 화면 주소 쪽 작업에 함께 쓰는 글 (common.md 다음에 읽는다)
답을 옛 코드와 견주는 명령(`<스위치>` 는 naver_desk · naver_act · naver_dock · naver, 목록은 `tools/qa/urls/<스위치>_{read,write,off}.txt` 가운데 있는 것):
```
. /tmp/foms-env.sh; python -X utf8 tools/qa/before_after.py --old . --new . --data naver_ingest --as admin --clock 2026-12-16T14:00:00+09:00 --new-env FOMS_NEW_AREAS=<스위치> --new-env FOMS_NEW_AREAS_PARTIAL=1 --must-run foms/areas/<스위치> --urls tools/qa/urls/<스위치>_read.txt --show 10 2>&1 | tail -40 | cut -c1-250
```
- 한 번에 1분 반쯤 걸린다. 함수를 두셋 고칠 때마다, 그리고 끝날 때 돌린다. 끝날 때는 `--db pg` 와 `_off`(그 기능 스위치를 끈 값은 `tools/qa/profiles/<스위치>.py` 의 `env`)도 한 번씩 돌린다. 도는 동안 그 폴더 파일을 고치지 않는다.
- 끝에 '안 돎' 줄이 나온다. **손으로 나눈 함수에서 안 돈 줄은 견줌 시험(`tests/areas/naver/test_twin_<id>.py`)으로 채운다.** 주소 답이 이미 지나는 갈래는 견줌 시험을 또 만들지 않는다. 손보지 않은 함수의 안 돈 줄은 그대로 둔다.
- SQL 횟수가 늘면 안 된다. 줄어드는 것은 괜찮다.
- 층: routes 는 요청 읽기 → service 부르기 → 답 만들기만. service · queries 는 Flask(`request` · `g` · `current_user`)와 routes 를 부르지 않는다. 필요한 값은 인자로 받는다.
- 주소 이름(endpoint), 답의 칸 이름과 차례, 글, 상태 번호, 템플릿 이름과 템플릿에 넘기는 값 이름은 그대로다. 템플릿 안에서 부르는 함수 이름도 그대로다.
- 큰 dict 는 덩이별 함수로 나누고 `{**가(...), **나(...)}` 로 이어 차례를 지킨다. 큰 고리는 한 건 처리 함수로 뺀다.
- `*_write` 목록이 있는 스위치는 저장한 줄까지 견준다.
끝났다는 기준: `clean_area.py <스위치>` 에 제 파일 줄 0(남으면 까닭) · 위 견주기 다름 0(결과 끝줄을 그대로 붙인다) · `same_code.py <제 표>` 의 다름이 손으로 나눈 함수뿐 · 옛 시험 `tools/qa/test_lists/<스위치>.txt` 를 새 코드로 돌려 초록 · `test_new_areas.py` 초록 · APP_OK. 틀린 사본은 손으로 나눈 함수 가운데 `판정`(막기 · 돈 · 저장)이 든 줄만 돌린다.
