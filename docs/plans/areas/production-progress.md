# 생산 구역 진행 글

계획서는 `docs/plans/2026-12-25-r17-production-plan.md`, 가지는 `clean/production-area` 다. 창이 바뀌면 이 글부터 읽고 이어 간다.

## 지금 상태 (2026-12-25)

- 끝: a1(폴더와 스위치 자리), 옮길 표 19장(서버 코드 전부), r11(바탕의 문으로 바꾸기와 층 가르기). 새 모듈은 모두 읽히고 `APP_OK` 다.
- 끝: 포장 서버(h5), 재제작 서버(h7 의 재제작 몫), 자재 서버(h7 의 자재 몫). 셋 다 `clean_area.py` 를 지키고, 시험은 옛 코드와 새 코드에서 모두 통과한다.
  같은 요청을 옛 코드와 새 코드에 차례로 보내 답 · 저장된 것 · 기록을 견주는 시험을 저마다 더했다.
- 끝: 부품 표시 서버(주소 18). `clean_area.py` 를 지키고 시험은 옛 코드와 새 코드에서 모두 통과한다. 옛 · 새에 같은 요청을 보내 견주는 시험도 더했다.
- 끝: 날짜 되풀이 고침. 한 요청 안에서 같은 날짜 글자는 한 번만 날짜로 바꾸고, 쉬는 날 표도 해마다 한 번만 읽는다(`production_base/schemas/request_dates.py`).
  쉬는 날 표가 바뀌면 바로 새 값이 나온다. 부르는 횟수와 답이 옛것과 같은지는 `test_production_home_query_count.py` 의 시험 셋이 본다. 현장 화면을 옮긴 뒤 화면 전체로 한 번 더 센다.
- 끝: `production_base` 설명글, 자재 견줄 준비물(a2 의 자재 몫), 포장 화면(j2)의 목록 몫.
- 하는 중: 제작 단계 서버 · 포장 화면의 공장마다 창 · 자재 화면(j1. 코드는 다 썼고 브라우저로는 아직 확인하지 않았다).
- 다음: 포장 화면의 스타일과 템플릿 → 재제작 화면(j3) → 현장 서버 → `production_base` 의 긴 함수 나누기.
- 새 주소가 달린 폴더: `packing`(2) · `remake`(8) · `production_materials`(11) · `production_marks`(18). 제작 단계와 현장은 `NEW_VIEWS` 가 비어 있어 `test_new_areas.py` 가 그 둘에서 빨갛다.
- `test_rev_99.py` 의 `test_no_new_external_writers` 도 아직 빨갛다. 제작 단계 · 바탕에서 주문을 고치는 자리를 `editing` 으로 바꾸면서 푼다.
- 화면 견주기(`compare_area.py`)와 검토는 아직 하지 않았다.

## 옛 것과 일부러 다른 점

- 포장 · 재제작: 주문 문서가 JSON 글자로 저장된 옛 주문도 풀어서 읽는다.
- 포장: 줄 목록에 엉뚱한 값이 섞인 깨진 문서를 저장하면 옛 코드는 500 을 냈고, 새 코드는 저장한다. 조회할 때 사용자를 읽는 횟수가 한 번 적다.
- 자재 입력 창: 고르기 칸을 연 채 목록을 다시 불러와 고른 자재가 사라지면, 옛 코드는 오류로 멈추고 새 코드는 "자재를 고르거나 이름을 적어 주세요"를 보여 준다.
- 부품 표시: 펜 기록을 너무 자주 보내는지 세는 표가 1000명을 넘으면 옛 코드는 표를 모두 비우고, 새 코드는 가장 오래된 한 사람만 잊는다.
- 부품 표시: 도면 수정 요청이 500 으로 끝날 때 서버 기록에 남는 글의 꼴이 조금 다르다. 화면이 받는 답은 같다.

## 계획에서 바꾼 것

1. `production_screen` 스위치를 따로 두지 않고 `production_floor` 의 둘째 단계로 합친다. 그래서 스위치는 일곱이 아니라 여섯이다.
   계획서는 `area_switch.install` 에 겹침 검사가 없다고 보았지만, 지금 바탕은 두 구역이 같은 주소를 달면 `ValueError` 를 내고 `test_endpoints_do_not_overlap` 도 막는다.
   첫 단계에서는 옛 템플릿을 그대로 그려 HTML 을 글자까지 견주고, 그다음에 화면을 옮긴다. 켜는 것은 한 번이다.
2. 펜 기록과 도면 수정 요청은 `owners.md` 6절대로 생산이 옮긴다. 파이썬 열하나는 `R17-added.json` 이 적은 대로 `production_marks` 에 넣는다.
   스크립트 열둘과 `pen-record.css` 는 작업 j10 으로 더한다. 도면 최종 펜 화면도 싣는 파일이라 옛 파일은 남긴다.
3. 계획서가 바탕 파일을 고치라고 한 곳은 고치지 않고 `production-needs.tsv` 에 적는다.
4. z1(뒤에서 도는 일)은 스위치를 운영에서 14일 켠 뒤의 일이라 이번에 하지 않는다.

5. `drawing_arrival` · `drawing_notes_read` · `pen_record` · `drawing_item_link` 는 표에 적었던 `production_marks` 가 아니라 `production_base` 에 둔다. 다른 덩이도 함께 부르기 때문이다.
6. 답을 만드는 파일(`jsonify` 를 부르던 것)은 `routes` 로 옮겼다. `service` 와 `queries` 는 값만 돌려준다.
7. 화면 언어는 요청 그릇에 매달아 둔다(`screen_lang.bind_production_lang`). 부르는 쪽이 그릇을 넘기므로 `service` 가 flask 를 모른다.

## 옛 코드를 지울 때 새 자리로 옮겨야 하는 것

스위치는 view 만 바꾼다. 아래는 옛 Blueprint 와 앱에 달린 채 새 코드에서도 그대로 돈다. 그래서 새 코드에 또 달지 않았다. 옛 파일을 지우는 날 함께 옮기지 않으면 기능이 사라진다.

- 재제작 주소의 켜고 끄는 문(`foms/api/remake.py` 의 `_switch_gate`)
- 답의 언어를 바꾸는 고리(`lang_reply` 의 `reply_body` 를 부르는 after_request)
- 템플릿 전역과 거르개: `T` · `tr` · `tr_html` · `tr_card` · `no_tr` · `prod_lang` · `prod_lang_toggle` · `prod_lang_words` · `production_nav_href` · `production_work_user` · `PRODUCTION_FINISHED_STAGE`
- 단계가 생산으로 넘어올 때 주문 카드를 옮기는 고리(`carry_on_production_entry`, `STAGE_WRITE_HOOKS`)
- 되풀이 요청을 가르는 표에 이름을 올리는 줄(`foms/api/production/orders.py` 의 `COMMAND_REGISTRY.setdefault`)
- 현장 알람이 배지를 비우는 고리(`set_badge_hook`)
- 재제작을 등록한 뒤 시공비 기억을 비우는 줄(`live_cache.drop`)은 새 코드에도 있다. 시공비 구역이 기대므로 지우지 않는다.

## 갈림 줄을 넣은 옛 파일

포장(`packing`) 스위치로 갈리는 옛 템플릿이다. 옛 줄은 한 글자도 바꾸지 않고 앞뒤만 감쌌다.

- `templates/construction/dashboard.html` 13줄
- `templates/construction/partials/dashboard_body.html` 231줄
- `templates/construction/partials/dashboard_fragment.html` 9줄
- `templates/partials/shared/css_bundles/foms-packing-factory.html` 1줄
- `templates/partials/shared/css_bundles/foms-packing-factory.html` 5줄
- `templates/partials/shared/js_chains/shipment-entry.html` 35줄
- `templates/shipment/dashboard.html` 9줄
- `templates/shipment/partials/dashboard_fragment.html` 8줄
- `templates/shipment/partials/packing_factory_assets.html` 1줄
- `templates/shipment/partials/packing_factory_assets.html` 3줄
- `templates/shipment/partials/packing_prod_entry.html` 1줄
- `templates/shipment/partials/packing_prod_entry.html` 17줄
- `templates/shipment/partials/packing_sheet.html` 1줄
- `templates/shipment/partials/packing_sheet.html` 55줄

자재 입력 창은 옛 생산 홈에 갈림 줄을 넣지 않았다. 스크립트를 서른 개 넘게 싣는 조각이라, 고치기만 해도 성능 검사(`perf_scan --guard`)가 막는다. 자재 스위치만 켠 동안에는 옛 창이 새 주소를 부르고, 새 생산 홈을 켜면 `production_materials/partials/home_sheet.html` 로 바뀐다.

## 안내서에서 막히거나 모호했던 것

1. **`tools/qa/in_step.py` 가 바탕에 없다.** 덩이가 끝났다는 기준에 들어 있어 지금은 그 줄을 채울 수 없다. 이름을 남기는 도구 `leave_names.py` 와 `tests/support/moved_in_place.py` 도 없다. 생길 때까지는 `git diff <옮길 때 커밋> origin/clean/base -- <옛 파일>` 로 보고 "도구로는 못 봄"이라고 적는다. 작업 a3 도 이 도구를 기다린다.
2. **구역 묶음 이름과 스위치 이름이 다르다.** 이 묶음은 스위치가 여섯이다. 명령의 `<스위치>` 자리에 묶음 이름 `production` 을 넣으면 돌지 않는다.
3. **스위치가 없는 폴더(`production_base`)를 어떻게 두는지 안내서에 없다.** 코드를 보니 `routes` 폴더를 두지 않으면 된다. `TITLE` 과 `OLD_AREA` 는 그래도 적어야 한다. 이런 폴더는 `compare_area.py` 와 `area_tests.py` 로 따로 견줄 수 없어, 그것을 부르는 스위치를 견줄 때 함께 본다.
4. **안내서와 `owners.md` 와 계획서가 서로 다를 때의 차례가 일부만 적혀 있다.** 안내서가 계획서보다 먼저라는 말은 있지만 `owners.md` 자리는 없다. 더 나중에 정한 글이라 `owners.md` 를 계획서보다 먼저로 보았다.
5. **가지 이름이 안내서와 다르다.** 받은 지시대로 `clean/production-area` 를 쓴다.
