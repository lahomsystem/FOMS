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
| R15-p1 준비물 · 주소 목록 · 장면 | 하는 중(일꾼) |
| R15-a1 · a2 · a3 배정 서버 | 하는 중(일꾼) |
| R15-r1 · r2 AS 추천 서버 | 하는 중(일꾼) |
| R15-s1 · d1 설정 · 휴무 서버 | 하는 중(총괄) |
| 나머지 | 아직 |

## 새 코드로 돌린 옛 시험(다듬기 전)

옛 코드로는 출고와 얽힌 시험 156파일이 2,648개 통과, 4개 실패였다. 실패 넷은 바깥 주소에 닿아야 하는 `test_mockup_compare_fill.py` 라 출고와 상관없다.
새 코드로는 dayoff 189 · ship_setup 337 모두 통과, ship_recommend 11 · ship_assign 3 · ship_board 10 개가 빨갛다. 이름으로 보아 옛 모듈을 바꿔치기하는 시험들로 짐작하며, 까닭을 하나씩 확인하고 자리표(`tests/support/*_paths.py`)로 푼다.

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
