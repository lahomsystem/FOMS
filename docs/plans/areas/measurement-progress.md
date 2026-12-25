# 실측 구역 진행 글

가지 `clean/measurement` · 계획서 `docs/plans/2026-12-25-r14-measurement-plan.md` · 표 `tools/qa/moves/measurement/`

## 지금

- 준비(`cloud_ready.sh`)를 마쳤다. 앱이 뜨고(`APP_OK`), 바깥 파일 선반에 빠진 것이 없다(못 찾음 0).
- 옮길 표를 미리 돌려 보았다. 파이썬 표 넷(`R14-m1` · `r1` · `g1` · `added`)은 모두 옮길 수 있다고 나온다. 스크립트 표는 `m3` · `m4` · `m5` · `r2` · `f1` 이 되고, `g3` 은 템플릿 안의 스크립트를 먼저 `.js` 로 뽑아야 돈다.
- 서버 코드는 `measure` · `regional` · `site_map` 셋 다 들어왔다. 셋 다 `clean_area` 모두 지킴 · `same_code` 종료 0 · `ruff` 0 이고, 닿는 시험 546개 가운데 545개가 통과했다. 빨간 하나는 `measure` 의 준비물 파일(`tools/qa/fixtures/measure.py`)이 아직 없어서다.
- 수도권 주문판은 옮기지 않기로 정해져 새 코드 · 시험 · 표에서 뺐다. 기능 목록 15줄에 '빼기로 하심(2026-12-25)'이라고 적었다.
- 보태어 옮기는 표 `R14-added.json` 은 지웠다. 지도 줄은 `R14-g1.json` 에, 실측 줄은 `R14-added-measure.json` 에 있다.
- 남은 서버 일: `site_map` 은 옛 함수와 견주는 시험과 `wrong_copies`. `measure` 는 옛 함수와 견주는 시험 · 준비물 · 주소 목록 · `wrong_copies`.
- 지방 주문판 화면은 하는 중이다. `frontend/regional/` 의 파일 열넷 가운데 다섯만 끝나서 `npm run check` 와 `clean_area regional` 이 아직 빨갛다.
- `measure` 와 함께 쓰는 시험 네 파일(`test_phone_viewport_surfaces` · `test_freelancer_menus` · `test_erp_mobile_layout_and_shipment` · `test_mobile_width_surfaces`)은 옛 자리의 함수만 바꿔치기해서 새 코드로 돌리면 9개가 빨갛다. 새 자리도 함께 바꾸면 모두 통과한다. 여러 구역이 쓰는 시험이라 `measure` 시험 목록에서 뺐고, 켜기 전에 고쳐야 한다.
- 바탕(`clean/base`)에서 이미 빨간 시험이 다섯 있다: `test_settlement_channel_export_scope` 1개, `test_mockup_compare_fill` 4개. 이 구역이 만든 것이 아니다.

## 덩이

| 스위치 | 서버 | 화면 | 견주기 | 끝 |
| --- | --- | --- | --- | --- |
| site_map (지도) | 옮김, 견주는 시험 하는 중 | - | - | - |
| measure (실측) | 옮김, 견주는 시험 하는 중 | - | - | - |
| regional (지방 · 자가) | 옮김, 시험 끝 | 지방 하는 중 | - | - |
| measure_form (태블릿 양식) | - | - | - | - |

## 옛 코드에 넣은 갈림 줄

없음.

## 지방 주문판 화면 (하는 중)

- 스크립트를 모두 `frontend/regional/` 로 옮겼다. 아직 템플릿 · CSS · `main.ts` 가 없어 화면에서는 돌지 않는다. 여기까지는 시험(`tests/frontend/regional` 37개)과 타입 검사만 했고, 진짜 브라우저로는 확인하지 않았다.
- 옛것과 다른 점: 저장 뒤 0.5초 안에 다른 화면으로 옮기면 새로 고치지 않는다. 줄이 없는 묶음에서 거르기를 눌러도 콘솔 오류가 나지 않는다. 상차 그림 저장에 실패하면 안내 창보다 먼저 화면 밖 표를 치운다. 설치일이 빈 줄은 9999-12-31 로 적힌 줄보다 뒤에 놓인다.
- 실측 표를 그림으로 저장하는 코드(`R14-m5`)를 `frontend/measure/export/` 로 옮겼다. 옛 스크립트와 한 화면에서 견주는 시험 45개가 통과했고, 일부러 틀리게 바꾼 31곳을 모두 잡았다. 옛 `downloadFile` 은 저장 창이 없을 때만 쓰던 길이라 옮기지 않았다. 아직 화면에는 이어지지 않았고, 실측 현황 화면(`m3`)의 `main.ts` 가 `initMeasurementImageExport()` 를 부르면 이어진다.
- 옛 결함 가운데 그대로 둔 것: 거르기 단추 안의 그림을 누르면 색이 그림에 붙는다. 실측 거르기와 시공 구분 거르기가 함께 걸리지 않는다. 표 안의 칸을 저장하면 새로 고치기 전까지 체크 칸 알림이 보이지 않는다.
- `clean_area` 에 남은 한 건은 다른 공장 배지의 회사 이름이다. 회사 설정에 칸이 생기면 바꾼다(needs 에 적음).

## 안내서에서 막히거나 모호했던 것

1. 계획서는 바탕(`foms/core` · `frontend/shell`)과 틀 템플릿, `tools/qa/areas.py` 도 고치라고 하지만 안내서는 총괄이 건드리지 말라고 한다. 안내서를 따르고, 필요한 것은 `measurement-needs.tsv` 에 적는다.
2. AS 지도 · 출고 지도 · 도면 전달 단추 · 완료 단추의 주인이 계획서와 `owners.md` 에서 다르다. `owners.md` 를 따른다.
3. 계획서의 '지도 자료 등록부'(needs 의 `map_sources`)는 AS · 출고 지도가 `site_map` 으로 모이면 필요 없어 보인다. 서버를 옮기면서 확정한다.
4. 틀 템플릿에 갈림 줄을 넣는 일을 안내서 한 곳은 허락하고, 다른 목록은 남의 파일이라고 한다. 태블릿 양식이 여기에 걸린다. 직접 넣지 않고 부탁으로 적는다.
5. needs 에 적은 것 가운데 `erp_edit_required` · `get_user_by_id` · 주소 변환기 · 카카오 지도 불러오기 · 표 열 너비 · 그림 저장은 `AREA_BASE_NAMES.md` 에서 답을 찾지 못했다. 서버 것은 옛 함수를 그대로 부르고, 화면 것은 구역 안에 둔다.
6. `move_script.mjs` 가 만든 TS 는 타입 오류와 '갈래 넘음'이 많이 남는다. 손으로 나눈 함수를 `same_script.mjs` 가 '다름'이라고 할 때 까닭을 어디에 적는지 안내서에 분명하지 않다. 이 진행 글에 함수 이름과 까닭을 적는다.
7. (풀림) `in_step.py` 가 바탕에 들어와 장부 `tools/qa/moves/measurement/seen.json` 을 만들었다. 다만 안내서 3절 4번의 '템플릿 안에 든 스크립트는 `템플릿#몇 번째 덩이:이름` 으로 적는다' 는 도구가 아직 바탕에 없고 `clean/tool-templates` 가지(d53c073d8)에만 있다. 지방 화면 표 `R14-r2.json` 은 그 꼴로 적어 두었으니, 도구가 바탕에 들어오면 `in_step.py seen measurement R14-r2` 를 돌린다. 그 전까지 `in_step.py` 는 이 표 하나 때문에 빨갛다.
8. 안내서 3절 7번은 손으로 고친 템플릿과 CSS 의 까닭도 `.by_hand.json` 에 적으라고 하는데, `moved_same.py` 는 파이썬과 화면 코드의 까닭만 받아 준다. 그래서 인라인 스타일이나 onclick 을 뗀 템플릿은 까닭을 적어도 모자란 것으로 남는다. 까닭은 안내서대로 적어 둔다.
