# 실측 구역 진행 글

가지 `clean/measurement` · 계획서 `docs/plans/2026-12-25-r14-measurement-plan.md` · 표 `tools/qa/moves/measurement/`

## 지금

- 준비(`cloud_ready.sh`)를 마쳤다. 앱이 뜨고(`APP_OK`), 바깥 파일 선반에 빠진 것이 없다(못 찾음 0).
- 옮길 표를 미리 돌려 보았다. 파이썬 표 넷(`R14-m1` · `r1` · `g1` · `added`)은 모두 옮길 수 있다고 나온다. 스크립트 표는 `m3` · `m4` · `m5` · `r2` · `f1` 이 되고, `g3` 은 템플릿 안의 스크립트를 먼저 `.js` 로 뽑아야 돈다.
- 서버 옮기기를 셋(`measure` · `regional` · `site_map`)이 나란히 하고 있다. 아직 이 가지에 들어온 새 코드는 없다.

## 덩이

| 스위치 | 서버 | 화면 | 견주기 | 끝 |
| --- | --- | --- | --- | --- |
| site_map (지도) | - | - | - | - |
| measure (실측) | - | - | - | - |
| regional (지방 · 자가 · 수도권) | - | - | - | - |
| measure_form (태블릿 양식) | - | - | - | - |

## 옛 코드에 넣은 갈림 줄

없음.

## 안내서에서 막히거나 모호했던 것

1. 계획서는 바탕(`foms/core` · `frontend/shell`)과 틀 템플릿, `tools/qa/areas.py` 도 고치라고 하지만 안내서는 총괄이 건드리지 말라고 한다. 안내서를 따르고, 필요한 것은 `measurement-needs.tsv` 에 적는다.
2. AS 지도 · 출고 지도 · 도면 전달 단추 · 완료 단추의 주인이 계획서와 `owners.md` 에서 다르다. `owners.md` 를 따른다.
3. 계획서의 '지도 자료 등록부'(needs 의 `map_sources`)는 AS · 출고 지도가 `site_map` 으로 모이면 필요 없어 보인다. 서버를 옮기면서 확정한다.
4. 틀 템플릿에 갈림 줄을 넣는 일을 안내서 한 곳은 허락하고, 다른 목록은 남의 파일이라고 한다. 태블릿 양식이 여기에 걸린다. 직접 넣지 않고 부탁으로 적는다.
5. needs 에 적은 것 가운데 `erp_edit_required` · `get_user_by_id` · 주소 변환기 · 카카오 지도 불러오기 · 표 열 너비 · 그림 저장은 `AREA_BASE_NAMES.md` 에서 답을 찾지 못했다. 서버 것은 옛 함수를 그대로 부르고, 화면 것은 구역 안에 둔다.
6. `move_script.mjs` 가 만든 TS 는 타입 오류와 '갈래 넘음'이 많이 남는다. 손으로 나눈 함수를 `same_script.mjs` 가 '다름'이라고 할 때 까닭을 어디에 적는지 안내서에 분명하지 않다. 이 진행 글에 함수 이름과 까닭을 적는다.
7. 안내서 3절은 `in_step.py` 로 장부를 만들고 0 을 확인하라고 하지만 `in_step.py` · `leave_names.py` · `tests/support/moved_in_place.py` 가 바탕(`clean/base`)에 없다. 바탕에 들어오면 그때 돌린다. 그 전까지는 옛 파일의 `git log` 를 보고 옮긴 뒤에 고쳐진 것이 있는지 확인한다.
