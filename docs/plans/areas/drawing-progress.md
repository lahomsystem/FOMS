# 도면(drawing) 진행 글

구역 총괄이 적는다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다. 가지는 `clean/drawing` 하나다.

## 덩이마다 어디까지 왔나

끝난 덩이는 아직 없다. 켜는 차례는 `drawing_agent · drawing_pen · drawing_as · drawing_fix · drawing_wizard · drawing_handoff · drawing_confirm · drawing_workbench · drawing_detail` 이고, `drawing_base` 는 스위치가 없는 바탕이다.

## 작업마다 상태

| 작업 | 상태 | 메모 |
|---|---|---|
| R19-a1 경계 | 부탁으로 넘김 | `tools/qa/areas.py` 는 전체 총괄 파일이라 고치지 않았다. 아래 '전체 총괄에게 부탁'에 적었다 |
| R19-c0 빈 틀 | 파이썬만 됨 | 파이썬 폴더 열 개와 스위치 아홉. 화면 틀(`frontend/drawing_*`)은 화면 작업과 함께 넣는다 |
| R19-m0 파이썬 옮기기 | 됨 | 새 파일 145개. 주소 62개가 모두 새 함수와 이어졌다 |
| 나머지 | 아직 | 옮긴 그대로라 `clean_area.py` 에 걸리는 것이 많다. 손보는 작업에서 없앤다 |

## 정한 것과 까닭

- `owners.md` 를 따라 도면 한 장 주소(`erp_orders_blueprint.py` · `blueprint_projection.py`)는 `drawing_detail` 에, 여백 자르기(`image_margin_trim.py`)는 `drawing_wizard` 에 넣었다.
- 화면마다 값을 넣는 등록 둘(`drawing_final_pen_on` · `drawing_request_drawer_on`)과 수령 확인 명령 등록은 옮기지 않고 옛 등록을 쓴다. 두 번 등록하면 앱이 구역을 달지 못한다. **옛 코드를 지울 때 새 자리로 옮겨야 한다.**
- 주문을 쓰는 새 파일 가운데 옛 파일이 명단에 있는 것은 같은 갈래로 저장 길 명단에 올렸다. 옛 자리도 명단에 없던 여섯은 올리지 않고 `test_rev_99.py` 의 기준값을 34에서 40으로 올렸다. **주문 구역도 같은 줄을 34에서 47로 올렸다. 합칠 때는 40과 47 가운데 고르지 말고 늘어난 수를 더한다(34 + 6 + 13 = 53).**
- `tests/domains/test_new_areas.py` 의 고침은 상담 AI 가지(`clean/assistant`)의 것과 글자까지 같다. 요청 횟수 제한이 스위치를 감싼 주소가 있어서 필요하다.
- `as_drawing.py` 와 `final_drawing_gate.py` 의 `__all__` 에서 남의 이름 하나씩(`as_drawing_keys` · `DRAWING_GATED_COMMANDS`)을 뺐다. `same_code.py` 의 상수 '다름 2'가 이것이다. 새 코드는 그 이름을 주인 파일에서 바로 부른다.

## 갈림 줄을 넣은 곳

아직 없다.

## 옛 코드에서 본 것(고치지 않음)

- `foms.api.drawing.as_drawing` 만 먼저 불러오면 `foms.services.channel_send` 와 서로 물고 돌아 넘어진다. 앱으로 띄우면 괜찮다. 옮긴 새 파일 셋도 똑같다.

## 전체 총괄에게 부탁

- `tools/qa/areas.py`: 도면 규칙이 `request` · `open_` 글자에 걸려 남의 파일을 데려온다(계획서 R19-a1). 새 폴더 열 개도 더해 달라.
- `tools/qa/in_step.py` · `tools/qa/leave_names.py` · `tests/support/moved_in_place.py` · `foms/core/area.py` 가 `clean/base` 에 없다. 올라오면 장부를 만들고, 함수로 갈아 끼우는 자리의 갈림 줄을 넣겠다.

## 확인 결과

- `same_code.py R19-m0.json`: 옛 함수 · 클래스 999개 가운데 같음 738 · 주석만 다름 161 · 표대로만 다름 44 · 부르는 것이 다름 55 · 다름 1. 상수 573개 가운데 같음 524 · 주석만 다름 47 · 다름 2(위 `__all__` 둘)
  - '부르는 것이 다름' 55의 뿌리는 모두 `logger` 하나다. 파일을 나누면서 로거가 파일마다 생겼는데, 표는 `logger` 를 한 가지로만 적을 수 있어 표에 담지 못했다. 바뀌는 것은 기록에 찍히는 모듈 이름뿐이다.
  - '다름' 1(`api_order_transfer_drawing`)은 함수 안의 import 를 파일 위로 올린 것이다.
- `clean_area.py` 에 걸린 줄: as 19 · base 26 · confirm 45 · detail 21 · fix 12 · handoff 46 · wizard 57 · workbench 21(합 247, 옮긴 직후에는 442). `drawing_agent` · `drawing_pen` 은 손보는 중이라 따로 잰다. 남은 것은 거의 긴 함수, 같은 코드, 까닭 없는 `noqa` 다.
- `pytest test_rev_99.py test_new_areas.py`: 74 passed
- `ruff check .`: All checks passed / `import app`: APP_OK
- `smoke_select.py --run`: 도는 중. 80% 까지 실패가 한 건 보였고, 끝나면 무엇인지 확인해 적는다
