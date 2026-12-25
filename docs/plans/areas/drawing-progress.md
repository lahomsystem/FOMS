# 도면(drawing) 진행 글

구역 총괄이 적는다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다. 가지는 `clean/drawing` 하나다.

## 덩이마다 어디까지 왔나

끝난 덩이는 아직 없다. 켜는 차례는 `drawing_agent · drawing_pen · drawing_as · drawing_fix · drawing_wizard · drawing_handoff · drawing_confirm · drawing_workbench · drawing_detail` 이고, `drawing_base` 는 스위치가 없는 바탕이다.

## 작업마다 상태

| 작업 | 상태 | 메모 |
|---|---|---|
| R19-a1 경계 | 됨 | 전체 총괄이 `tools/qa/areas.py` 를 고쳤다 |
| R19-c0 빈 틀 | 됨 | 파이썬 폴더 열 개와 스위치 아홉. 화면 틀은 화면 작업마다 넣는다 |
| R19-m0 파이썬 옮기기 | 됨 | 새 파일 145개. 주소 62개가 모두 새 함수와 이어졌다 |
| R19-n1 그림 판 서버 | 됨 | 저장 함수를 다섯으로 나눴다. 끝 확인이 남았다 |
| R19-b1 · b2 · b3 바닥 서버 | 됨 | `drawing_base` |
| R19-g1 · g2 AI 도면팀원 | 됨 | 서버와 화면. 견주기 끝, 틀린 사본과 검토가 남았다 |
| R19-s1 AS 도면 서버 | 됨 | 새 준비물로 다시 견주는 중 |
| R19-f1 도면 고치기 서버 | 됨 | 견주기 셋 모두 다름 0. 끝 확인이 남았다 |
| R19-x1 · x3 · x4 바닥 화면 | 됨 | x3 는 표 둘(`R19-x3a` · `R19-x3b`)로 나눴다 |
| R19-x2 요청 서랍 화면 | 하는 중 | |
| R19-w3 마법사 규칙 · 기억 · 양식 | 하는 중 | |
| R19-p1 준비물 | 됨 | 주문 43개. 새 주문은 맨 뒤에 넣는다 |
| R19-p2 시험 표 | 넷 됨 | agent · pen · as · fix. 나머지 다섯 덩이는 제 차례에 |
| 나머지 | 아직 | w1 · w2 · k1 · k2 · h1 · h2 · r1 · r2 · d1(서버), w4~w11 · r3 · d2 · d3(화면), e1, z1~z4 |

## 정한 것과 까닭

- `owners.md` 를 따라 도면 한 장 주소(`erp_orders_blueprint.py` · `blueprint_projection.py`)는 `drawing_detail` 에, 여백 자르기(`image_margin_trim.py`)는 `drawing_wizard` 에 넣었다.
- 화면마다 값을 넣는 등록 둘(`drawing_final_pen_on` · `drawing_request_drawer_on`)과 수령 확인 명령 등록은 옮기지 않고 옛 등록을 쓴다. 두 번 등록하면 앱이 구역을 달지 못한다. **옛 코드를 지울 때 새 자리로 옮겨야 한다.**
- 주문을 쓰는 새 파일 가운데 옛 파일이 명단에 있는 것은 같은 갈래로 저장 길 명단에 올렸다. 옛 자리도 명단에 없던 여섯은 올리지 않고 `test_rev_99.py` 의 기준값을 34에서 40으로 올렸다. **주문 구역도 같은 줄을 34에서 47로 올렸다. 합칠 때는 40과 47 가운데 고르지 말고 늘어난 수를 더한다(34 + 6 + 13 = 53).**
- `tests/domains/test_new_areas.py` 의 고침은 상담 AI 가지(`clean/assistant`)의 것과 글자까지 같다. 요청 횟수 제한이 스위치를 감싼 주소가 있어서 필요하다.
- `as_drawing.py` 와 `final_drawing_gate.py` 의 `__all__` 에서 남의 이름 하나씩(`as_drawing_keys` · `DRAWING_GATED_COMMANDS`)을 뺐다. `same_code.py` 의 상수 '다름 2'가 이것이다. 새 코드는 그 이름을 주인 파일에서 바로 부른다.

- `templates/drawing/layout.html` 은 옮기지 않는다. 틀 구역이 옮길 것이다. 새 도면 템플릿은 이 파일을 물려받는다.
- 마법사 화면(`wizard.js`)은 가장 어려워 맨 나중에 한다. 작은 덩이부터 끝낸다.

## 갈림 줄을 넣은 곳

아직 없다.

## 옛 코드를 지울 때 할 일

- 단계 쓰기 고리 `STAGE_WRITE_HOOKS` 는 생산 구역도 함께 쓰는 목록이라 새 코드가 옛 모듈의 것을 그대로 쓴다. 생산 구역과 함께 옮긴다.
- 밤 작업 `tools/cron/drawing_agent_note.py` 는 옛 `foms.services.drawing_agent_notes` 를 부른다. 스위치를 켜도 옛 코드로 돈다.

- `foms/services/drawing_agent_changes.json` 은 새 코드도 그 자리에서 읽는다. 옛 코드를 지울 때 새 폴더로 옮기고 길을 고친다.
- `tests/domains/test_production_back_sheet_no_tag_1202.py` 는 옛 자리를 글자로 바꿔 끼운다. `drawing_fix` 를 켤 때 함께 고친다.

## 구역을 마무리할 때 할 일

- 새 코드 설명글의 옛 작업 번호를 지우고, 영어 설명글과 '정본 · 등재 · 물질화 · SSOT' 같은 말을 쉬운 말로 고친다.
- 코드 · 시험 · 준비물 · 설명글의 사람 이름을 지어낸 이름으로 바꾼다.
- 프로그램 자체를 돌보는 화면은 `operator_required` 로 막는다. 도면에는 아직 해당하는 화면이 보이지 않는다.

## 옛 코드에서 본 것(고치지 않음)

- AI 도면팀원 노트에 두 사람이 한꺼번에 답하면 나중 것이 앞의 답을 덮을 수 있다. 읽고 저장하는 사이에 잠금이 없다.
- 공장 지정과 AS 도면 명령은 `If-Match` 머리글에 `²` 같은 위첨자 숫자가 오면 500을 낸다.
- 마법사에서 AS 도면을 보낸 요청이 같은 열쇠로 다시 오면 답에 "AS 도면 0장을 보냈어요"라고 적힌다. 두 번 보내지는 않는다.
- 도면을 모두 바꿔 보내다 막히면 안내 글 뒤에 빈칸이 하나 붙는다. 보내는 중에 인터넷이 끊기면 안내가 뜨지 않고, 되묻는 창을 닫아도 안내 없이 끝난다.

- `foms.api.drawing.as_drawing` 만 먼저 불러오면 `foms.services.channel_send` 와 서로 물고 돌아 넘어진다. 앱으로 띄우면 괜찮다. 옮긴 새 파일 셋도 똑같다.

## 전체 총괄에게 부탁

- 미리 데울 새 템플릿 넷을 넣어 달라. 이름은 `drawing-needs.tsv` 맨 아래에 있다.

## 새 코드가 옛 코드와 일부러 다른 것

- 예외를 삼키던 여섯 곳에 기록 한 줄을 더했다(주고받기 다섯 · 그림 판 하나). 기록 없는 예외를 더 늘리지 못하게 막는 시험 때문이다. 답과 저장은 그대로다.

## 확인 결과

- `same_code.py R19-m0.json`: 옛 함수 · 클래스 999개 가운데 같음 718 · 주석만 다름 173 · 표대로만 다름 42 · 부르는 것이 다름 53 · 다름 13. 상수 573개 가운데 같음 522 · 주석만 다름 48 · 다름 2 · 없어짐 1(`STAGE_WRITE_HOOKS`, 위에 적었다)
  - '부르는 것이 다름'의 뿌리는 `logger` 하나다. 바뀌는 것은 기록에 찍히는 모듈 이름뿐이다.
  - '다름' 13은 함수 안의 import 를 파일 위로 올린 것, 위에 적은 기록 한 줄, 환경 값을 `env_text` 로 읽게 한 것 하나, 나눈 저장 함수 하나다.
- `in_step.py`: 옛 코드와 새 코드가 맞습니다
- `clean_area.py` 에 걸린 줄: base 0 · agent 0 · pen 0 · as 0 · fix 0. 나머지는 손보는 작업에서 없앤다
- `drawing_agent` 견주기: API 세 갈래에서 다른 것은 화면 HTML 뿐이고, 화면 세 갈래(PC · 태블릿 · 휴대폰)는 모두 같다
- `ruff check .`: All checks passed / `import app`: APP_OK
- `smoke_select.py --run`: 14 failed, 14058 passed, 146 skipped. 실패를 하나씩 살폈다.
  - 바탕에서도 똑같이 나는 것 5: `test_settlement_channel_export_scope.py::test_stopping_partway_closes_the_database_cursor`, `test_mockup_compare_fill.py::test_outside_lets_only_look_files_through` 넷
  - 고쳐서 이제 지나가는 것 4: 알림 종류 명단, AS 기록 명단, 기록 없는 예외, 도면 알림 규칙의 자리. 앞의 둘과 마지막은 명단에 새 자리 한 줄씩을 더했다
  - 다시 돌리니 지나가는 것 2: `test_new_areas.py` · `test_drawing_workbench_production_tab.py`
  - 아직 빨간 것 3: 깨끗한 코드 기준, 100줄 넘는 함수 14개, 500줄 넘는 파일 4개. 손보는 작업(h1 · h2 · k1 · w1 · w2 · b3 · r1 · d1)에서 나누면 없어진다. 기준선은 올리지 않는다
