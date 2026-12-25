# 출고(shipment) 진행 글

가지는 `clean/shipment`, 계획서는 `docs/plans/2026-12-25-r15-shipment-plan.md`, 작업표는 `shipment-tasks.json` 이다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다.

## 덩이마다 어디까지 왔나

켜는 차례는 `dayoff` → `ship_setup` → `ship_recommend` → `ship_assign` → `ship_board` 다. 끝난 덩이는 아직 없다.

## 작업마다 상태

| 작업 | 상태 |
|---|---|
| R15-a0 옮길 표 | 끝. 표 열 장, `same_code.py` 종료 0 |
| R15-c0 빈 틀 · 서버 코드 옮기기 | 끝. 서버 약 12,300줄을 글자 그대로 옮겼고 주소 25개가 스위치에 달렸다. 일정판과 설정 화면의 빈 틀이 빌드된다. 휴무 창의 틀은 d2 에서 만든다 |
| R15-p2 시험 목록 · 저장 모양 시험 | 끝. `tests/areas/shipment/`(62개 초록), 목록 다섯 |
| R15-p1 준비물 · 주소 목록 · 장면 | 준비물과 주소 목록 여섯은 끝. 구역 표 · 화면 목록 · 장면이 남았다 |
| R15-a1 · a2 · a3 배정 서버 | 코드는 끝(`clean_area` 모두 지킴). 확인 주소와 날짜 요약의 견줌 시험을 쓰는 중 |
| R15-r1 · r2 AS 추천 서버 | 코드는 끝(`clean_area` 모두 지킴). 견줌 시험도 끝 |
| R15-s1 · d1 설정 · 휴무 서버 | 코드와 견줌 시험 끝. 틀린 사본을 돌리며 시험을 채우는 중 |
| 나머지 | 아직 |

## 새 코드로 돌린 옛 시험(다듬기 전)

옛 코드로는 출고와 얽힌 시험 156파일이 2,648개 통과, 4개 실패였다. 실패 넷은 바깥 주소에 닿아야 하는 `test_mockup_compare_fill.py` 라 출고와 상관없다.
새 코드로는 dayoff 189 · ship_setup 337 모두 통과, ship_recommend 11 · ship_assign 3 · ship_board 10 개가 빨갛다. 까닭은 시험이 옛 모듈을 바꿔치기한 것이었다. ship_board 말고 네 구역은 자리표(`tests/support/*_paths.py`)로 풀었다. 고친 시험 파일들은 옛 코드 816 · 새 코드 816 통과(PG 시험 셋은 35 · 35), ship_board 의 10개는 서버를 다 나눈 뒤 같은 방법으로 푼다.

## 옛것과 새것 견주기(`before_after.py`, SQLite, 스위치 켬)

- dayoff 비교 52 · 다름 1, ship_setup 비교 67 · 다름 27, ship_recommend 비교 45 · 다름 0, ship_assign 비교 59 · 다름 0.
- 답이 달라진 것은 없다. 다른 것은 둘이다. 설정을 저장할 때 바탕의 설정 문이 판 번호를 한 번 더 읽어 SQL 이 1~2번 는다. 로고 줄의 설명 칸이 빈다(바탕의 문이 못 적는다. `shipment-needs.tsv` 에 적었다).

## 일정판 CSS

- 옛 CSS 열둘(5,300줄쯤)을 `frontend/ship_board/styles/` 의 스무 파일로 나눠 옮겼다. 나눈 직후 규칙과 선언의 차례 목록이 옛것과 모두 같았다(3,809줄). 그 뒤 똑같은 선언이 되풀이되던 네 곳(PC · 태블릿 이름판, 세부 창 단추, 휴대폰 단추, 태블릿 펼침 판)만 한 번씩 적게 합쳤다. 이 넷은 화면에서 계산된 값으로 다시 견준다.
- 태블릿 이름판의 함께 쓰는 모양은 앞에 붙던 `body.erp-mobile-v2-layout` 이 빠져 세기가 낮아졌다. 화면 견주기에서 꼭 볼 곳이다.
- 묶음은 여섯이다. 늘 싣는 `ship-board.css` 와, 필요한 화면에서만 싣는 load · ready · phone · table · partner. 공용 `foms-tablet-day-strip.css` 는 `ship-board.css` 앞에 싣는다.

## 고치지 않고 적어 두는 옛 동작

- 배정 저장 주소에 본문을 목록으로 보내면 500 이다. 시공자를 `construction_workers` 로 11명 보내면 받지만 품목 칸으로 보내면 422 다.
- 새 코드에서 달라질 수 있는 것: AS 추천에서 실패 경고가 여러 개일 때 로그가 적히는 차례.

- 로고를 한 번도 저장한 적이 없는 회사에서 두 사람이 똑같은 순간에 첫 로고를 저장하면 한쪽이 덮일 수 있다. 옛 코드도 이때는 잠글 줄이 없어 같았다.

## 정한 것과 까닭

- 바탕 `f2061df8a` 에서 시작했다. `cloud_ready.sh` 는 종료 0, `APP_OK`, 선반은 못 찾은 파일 0 이다.
- 계획서와 안내서가 다르면 안내서를, 계획서와 `owners.md` 가 다르면 `owners.md` 를 따른다.
- 협력사 요청 판 여덟 파일은 `ship_board` 가 맡는다. `remake-board.css` 는 생산 것이라 뺀다.
- R15-x1 · x2 는 다섯 스위치를 모두 켜고 한 주가 지난 뒤의 일이라 이번에 하지 않는다.

## 갈림 줄을 넣은 옛 파일

아직 없다.

## 안내서에서 막히거나 모호했던 것 (2026-12-25)

막힌 것

1. `tools/qa/in_step.py` · `tools/qa/leave_names.py` · `tests/support/moved_in_place.py` 가 바탕에 없다. 덩이 끝 기준 가운데 `in_step.py` 줄은 채울 수 없고 장부도 만들지 못한다. 도구가 올라올 때까지는 옮길 때의 커밋과 `origin/clean/base` 사이에서 옛 파일이 바뀌었는지 `git diff` 로 본다.

모호한 것

2. 계획서는 공용 셸 · `template_warm.py` · `vite.config.mjs` · `new_areas.py` 를 고치라고 하고 안내서는 건드리지 말라고 한다. 안내서대로 하고, 셸에는 갈림 줄만 넣는다. 템플릿 데우기에 더할 이름은 `shipment-needs.tsv` 에 적는다.
3. 협력사 요청 판을 계획서는 협력사 구역으로, `owners.md` 는 출고로 적었다. 안내서에 `owners.md` 의 순서가 없어 더 나중에 정한 `owners.md` 를 따랐다.
4. 작업표에 적힌 일꾼과 안내서의 배정이 다르다. 안내서를 따른다. 함께 돌리는 수도 안내서의 셋을 지킨다.
5. `shipment-needs.tsv` 에 적힌 것 가운데 여럿은 `AREA_BASE_NAMES.md` 에 이미 답이 있다. 풀린 줄을 누가 지우는지 안내서에 없다. 실제로 써 보고 풀린 줄은 우리가 지운다.
6. 묶음 이름은 `shipment` 인데 스위치는 다섯이다. 명령의 `<스위치>` 자리에는 다섯 이름을 쓴다.

## 바탕에서 받은 답(12-25 16:24)과 반영

- 반영함: 기본 발주사는 `current_company().default_orderer`, 주소 변환기는 `foms.core.address`, 두 표가 나눠 옮긴 `settings.py` 는 `R15-a3` 에 `after`, 새 파일의 로거는 옛 모듈 이름.
- 그대로 둠: 판 번호 읽기 · 연결 놓아주기 · `SimpleQueue`. 태블릿 옆 창은 생산, 엑셀은 수당 구역이 내놓을 때까지 옛 이름으로 부른다.
- 화면 작업에서 쓸 것: `saveImage`(그림 내보내기), `TTL_PANEL_ROWS`(일정판 화면 주소를 나눈 뒤).
- `shipment-needs.tsv` 에 적은 나머지는 옛 이름을 그대로 부르는 것으로 답을 받았으니 기다리는 것이 없다.
- 도구 이야기: `wrong_copies.py` 는 사본마다 앱을 처음부터 띄워 한 곳에 30초쯤 걸린다. 사본을 미리 컴파일하고 fork 한 뒤 고친 함수를 지나는 시험만 돌리면 4초쯤이다. 앞 여덟 곳의 판정은 서로 같았다.
