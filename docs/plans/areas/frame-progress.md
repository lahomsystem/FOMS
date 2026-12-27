# 공용 틀 · 로그인 구역 진행 글

가지 `clean/frame` · 시작 커밋 `4fdf29deb7` · 계획서 `docs/plans/2026-12-25-r21-frame-plan.md` · 작업표 `frame-tasks.json`

- **지금 하는 것**: `account` 화면 견주기와 두 구역의 마지막 점검(`area_gate.py` · `wrong_copies.py`)
- **다음에 할 것**: 도면 창 · 종 · 마이크를 켠 화면에서 눌러 보기 → 마무리 보고

## 덩이 f0 끝 (2026-12-27)

- 표 셋(끼우는 조각 · 꽂는 자리 · 전역 이름)은 `tools/qa/moves/frame/slots.md` 에 있다.
- 옛 코드끼리 견준 결과: HTML 답 PC 34 · 휴대폰 34개 다름 0, 누르는 장면 10개 다름 0, 모양 장면은 `/edit/121` 의 날짜 고르기 창(늦게 붙음)을 빼고 다름 0, 빈 장면 없음.
- 시험: `test_new_areas` · `test_area_tools` · `test_clean_area` · `test_area_guard` 1985 passed. 구역 시험 목록 `tools/qa/test_lists/frame.txt` 235개는 옛 코드로 돌려 통과. `test_offline_draft_trouble_real_browser.py` 는 셋을 함께 돌릴 때 한 번 넘어졌고 따로 돌리면 두 번 다 통과한다.
- 장면에서 뺀 것: `/erp/production/materials`(옛 코드에서 스위치로 막혀 404. 그래서 `production_base` 틀은 이 목록으로 보지 못한다), `/map_view`(지도 바깥 파일을 이 기계에서 못 받는다).
- f11 에서 갈림 줄을 넣을 곳이 계획서보다 많다. 다른 화면이 직접 끼우는 `erp_mobile_shell.html`(36곳) · `erp_sub_nav.html`(24곳) · `foms_reason_sheet.html`(19곳) · `foms_font_scale_control.html`(25곳) · `foms_p2_surface_bundle` 에도 맨 위 갈림 줄이 있어야 새것이 불린다.

## 덩이

| 덩이 | 작업 | 상태 |
|---|---|---|
| `frame` | f0 준비 | 끝 |
| `frame` | f1 머리 · f3 실행 도구 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f2 꼬리 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f4 셸 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f4b 둘로 나눈 화면 · f5 메뉴 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f6 쓰기와 끊김 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f7 작은 부품 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f8 · f9 · f10 CSS | 코드와 시험 끝(그림 견주기는 f11 뒤) |
| `frame` | f11 옛 틀의 갈림 줄 | 갈림 줄은 모두 넣음. 켠 화면 견주기 끝, 마지막 점검 하는 중 |
| `account` | k0 준비 · k1 서버 · k2 화면 | 코드와 시험 끝. 화면 견주기 하는 중 |

## 확인한 결과

| 확인 | 결과 |
|---|---|
| `cloud_ready.sh` | EXIT 0 · APP_OK · 선반 주소 16 · 파일 134 · 못 찾음 0 |
| 메뉴와 작은 부품까지 | check 0 · build 0 · vitest UTC · 한국 시간 각 721 passed · 구역 시험 290 passed · 옛 함수와 견주기 모자란 것 0 |
| 갈림 줄을 다 넣은 뒤, 끈 상태 | `before_after.py` PC `비교 32 · 다름 0` · 휴대폰 `비교 32 · 다름 0` · 협력사 `비교 4 · 다름 0` |
| 같은 때의 시험 | 옛 틀을 읽는 시험 253개 파일과 `tests/areas` 에서 `8 failed, 10597 passed, 5 skipped`. 넘어진 8개를 고친 뒤 관련 묶음만 다시 돌려 통과 |
| 켠 상태, HTML 답 | PC · 휴대폰 34개씩. 다른 곳은 일부러 바꾼 셋뿐(내 할 일만 보기 단추, 도면 내려받기 단추, 숨은 `#frame-user`) |
| 켠 상태, 모양 | 틀 · 여닫기 · 손대기 · 떠나기 장면. 달라진 요소는 나눈 화면 왼쪽 줄뿐이고, 그 줄은 달라진 폭에서 그려지지 않는다(두 묶음의 같은 규칙을 `foundation/side-tabs.css` 하나로 합친 탓) |
| 켠 상태, 누르기 | 첫 번째에 진짜 다른 점 하나를 찾아 고침: 서비스 워커를 막은 브라우저에서 새 코드만 경고를 남겼다 |
| `side_by_side.py frame` | 태블릿 · 휴대폰은 같음. PC 는 첫 번째에 표 머리글 글자가 반 점 흔들려 다르게 나왔고, 요소 자리를 옛것 · 새것 두 번씩 재니 모두 같았다. 다시 찍어 `다른 장면 0` |
| `switch_moment.py frame` | PC · 휴대폰 모두 `비교 4 · 다름 4 · 보냄 0 · 못 누름 0/0`. 다른 줄은 넷이다: 돌고 있는 숨은 표시의 각도, 일부러 바꾼 단추 속성, 숨은 `#frame-user`, PC 에서는 그려지지 않는 나눈 화면 왼쪽 줄 |
| `account` k0 · k1 | 옛 코드끼리 `비교 24 · 다름 0`, 주소 `비교 15 · 다름 0`. 서버 비교 시험 61 passed, 일부러 틀리게 한 6개를 모두 잡음 |
| `account` k2 | 견주기 `갈래 4 · 같음 4 · 다름 0 · 못 돎 0`(만든 일꾼이 돌린 값), 받은 뒤 구역 시험과 계약 시험은 다시 돌려 장부 한 건만 넘어졌고 장부를 적어 고침 |
| 화면 스크립트 시험 전체 | UTC · 한국 시간 각 `407 passed` 파일, `8442 passed` |
| `side_by_side.py account` | PC · 태블릿 · 휴대폰 `다른 장면 0` |
| `switch_moment.py account` | PC · 휴대폰 모두 `비교 4 · 다름 0` |
| `open_tabs.py 4fdf29deb7 HEAD` | `옛 스크립트가 읽는 것 0개` |
| 눌러 보기(PC · 태블릿 · 휴대폰) | 종, 사진 창, 도면 창, 마이크, 화면을 옮겨 다닌 뒤의 마이크가 옛것과 같음. 페이지 오류도 같음 |
| 나눈 화면(너비 1200 마우스 창) | 열기, 주문 바꿔 고르기, 뒤로 · 앞으로 · 새로 고침, 창 넓히기가 모두 같고 그림도 점 하나까지 같음. 너비를 끄는 손잡이는 옛 화면에도 없다. 태블릿 가로에서는 옛 화면도 나눠 보기를 그리지 않는다 |
| 로그인 화면 넷 × 스위치 네 조합 × 크기 셋 | 48장 모두 그림이 같고 오류 0, 겹쳐 실린 스크립트 0 |

## 정한 것과 까닭

- 바탕 본체(c) · 뼈대(s) · 워커(w) 작업은 하지 않는다. 필요한 것은 옛 자리에서 그대로 부른다.
- 다른 구역의 장부(`tools/qa/moves/*/seen.json`) 15개를 다시 적었다. 그 구역이 옮겨 간 옛 템플릿에 틀의 갈림 줄만 들어가 글자가 달라진 탓이고, 갈림 줄을 빼면 시작 커밋과 같은 것을 확인했다.
- 로그인 화면의 모양 파일은 넷으로 나눴다. 화면마다 `body` 바탕색이 달라 한 파일로 합치면 섞인다.
- 로그인 화면의 바깥 틀은 `partials/shared/layout_*.html` 넷을 그대로 끼운다. 틀이 새것인지 옛것인지는 그 안에서 `frame` 스위치가 정한다.

## 갈림 줄을 넣은 옛 파일

서버 함수 34개. 모두 함수 맨 위 세 줄이다(`if uses_new("frame"):` · 새 모듈 부르기 · 돌려주기).

- `foms/services/gnav_contract.py` 2곳 → `foms/areas/frame/gnav.py`
- `foms/services/foms_split_view.py` 4곳 → `split_view.py`
- `foms/services/common/menu_choice.py` 14곳 → `menu_items.py` · `menu.py`. `clear_cache` 는 옛 기억도 함께 비운다.
- `foms/services/erp_template_filters.py` 16곳 → `filters.py`

`tests/areas/frame/test_old_names_lead_here.py` 가 켠 때와 끈 때를 확인한다. 옛 시험 가운데 `test_menu_choice` ·
`test_menu_choice_day_one` · `test_split_side_items` · `test_tablet_rail_contract` · `test_production_nav_home_only_1127` 의 14개는
`menu_choice` 안의 이름을 바꿔 끼우므로 켠 채로는 넘어진다. 켠 뒤 옛 자리를 정리할 때 새 모듈을 바꿔 끼우게 고친다.

템플릿은 `{% if area_is_new('frame') %}` 로 가른다.

- 파일 통째: `templates/partials/shared/` 의 layout_head · layout_nav · layout_flash · layout_scripts · erp_sub_nav · foms_tablet_rail · erp_mobile_menu_drawer · erp_mobile_bottom_nav · foms_side_tab · foms_split_shell · foms_reason_sheet · csrf_bootstrap · foms_font_scale_control · foms_theme_toggle · foms_density_toggle · foms_ui_zoom_control · alpine_layout · foms_alpine_toast · htmx_layout · wide_surface_omitted_marker · mobile_surface_omitted_marker · erp_mobile_shell · foms_p2_surface_bundle · foms_attachment_preview_modal
- 매크로 몸 안: 같은 폴더의 channel_mark · mobile_queue_pager · erp_mobile_queue_card_v2, `templates/macros/foms_kv.html`
- 주소 두 줄: `js_chains/measurement-entry.html` · `js_chains/shipment-entry.html`
- 스크립트와 모양 파일을 부르는 줄: `grep -rln "dist/frame-" templates --include=*.html | grep -v templates/frame/` 로 모두 나온다.
- 넣지 않은 것: foms_app_shell · erp_mobile_shell_header · erp_mobile_early_tap · foms_master_list · foms_mobile_queue_attachment_preview_bundle. 위의 옛 파일만 부르므로 켜면 저절로 안 쓰인다.
- `admin` · `cs` · `orders` 의 layout 과 `orders/gnav_swap_shell.html` 은 그대로다. 끼우는 조각 안에서 갈린다.

`perf_scan.py --guard` 는 고친 파일을 통째로 보므로 deploy 에 합칠 때 `production/partials/home_scripts.html` · `production_floor/partials/home_scripts.html` 의
"다중 script" 를 다시 알린다. 태그 수는 전부터 많았고, 켠 채로 나가는 태그 수는 늘지 않았다. 합치는 쪽이 정한다.

## 지우지 못하는 옛 파일

- `lightbox.js` · 그 CSS · `foms-drawing-mobile.css`: 손님에게 보내는 공유 화면 넷과 협력사 화면 넷이 아직 쓴다.
- `css_bundles/erp-pro` · `css_bundles/foms-mobile-surfaces`: 협력사 두 틀, `channel/wam_error` · `cs/cs_agent_send` · `assistant/send` 가 쓴다.
- `column-resizer.js` · `upload-progress.js` 와 낱개로 불리는 바탕 CSS(색 이름표 · 단추 · 칸 · 화면 크기 · 달력 · 채널 표시): 여러 구역이 직접 부른다.
- `foms/services/common/template_warm.py` 는 옛 카드 템플릿만 미리 데운다. 켠 뒤에는 `frame/pieces/queue_card.html` · `queue_pager.html` 을 더해야 첫 화면이 느려지지 않는다.

## 알아 둘 것

- 새 머리는 `{% block head %}` · `{% block styles %}` 를 두지 않는다. 끼워 넣은 조각 안의 block 은 자식 화면이 바꿀 수 없어서 옛 머리에서도 늘 비어 있었다.
- 옛 머리의 `FOMS_DEBUG` 콘솔 알림 한 줄은 옮기지 않았다(운영 화면에서는 나오지 않는 개발용 글).
- 같은 CSS 합치기: 옛 56개 가운데 48개는 글자까지 같고, 나머지는 여러 파일에 똑같이 있던 규칙을 한 곳으로 모았다.
- 고객 공유 화면 · 협력사 화면은 `foms-drawing-mobile.css` · `foms-lightbox.css` · `foms-reason-sheet.css` · `lightbox.js` 를 옛 주소에서 싣는다. 옛 틀을 지울 때 그 줄도 함께 바꿔야 한다.
