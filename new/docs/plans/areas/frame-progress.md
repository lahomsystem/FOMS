# 공용 틀 · 로그인 구역 진행 글

가지 `clean/frame` · 시작 커밋 `4fdf29deb7` · 계획서 `docs/plans/2026-12-25-r21-frame-plan.md` · 작업표 `frame-tasks.json`

- **지금 하는 것**: 없음. 두 덩이와 새 바탕 `clean/base-1228` 을 받는 일까지 끝났다
- **다음에 할 것**: 도면 · 견적 구역이 스테이징에 올라가면 새 바탕을 한 번 더 받는다

## 덩이 f0 끝 (2026-12-27)

- 표 셋(끼우는 조각 · 꽂는 자리 · 전역 이름)은 `tools/qa/moves/frame/slots.md` 에 있다.
- 옛 코드끼리 견준 결과: HTML 답 PC 34 · 휴대폰 34개 다름 0, 누르는 장면 10개 다름 0, 모양 장면은 `/edit/121` 의 날짜 고르기 창(늦게 붙음)을 빼고 다름 0, 빈 장면 없음.
- 시험: `test_new_areas` · `test_area_tools` · `test_clean_area` · `test_area_guard` 1985 passed. 구역 시험 목록 `tools/qa/test_lists/frame.txt` 235개는 옛 코드로 돌려 통과. `test_offline_draft_trouble_real_browser.py` 는 셋을 함께 돌릴 때 한 번 넘어졌고 따로 돌리면 두 번 다 통과한다.
- 장면에서 뺀 것: `/erp/production/materials`(옛 코드에서 스위치로 막혀 404. 그래서 `production_base` 틀은 이 목록으로 보지 못한다), `/map_view`(지도 바깥 파일을 이 기계에서 못 받는다).
- f11 에서 갈림 줄을 넣을 곳이 계획서보다 많다. 다른 화면이 직접 끼우는 `erp_mobile_shell.html`(36곳) · `erp_sub_nav.html`(24곳) · `foms_reason_sheet.html`(19곳) · `foms_font_scale_control.html`(25곳) · `foms_p2_surface_bundle` 에도 맨 위 갈림 줄이 있어야 새것이 불린다.

## 덩이

| 덩이 | 작업 | 상태 |
|---|---|---|
| `frame` | f0 준비 ~ f11 옛 틀의 갈림 줄(f4b 포함) | 끝 |
| `account` | k0 준비 · k1 서버 · k2 화면 | 끝 |

## 덩이 frame 끝 · 덩이 account 끝 (커밋 `84999311b0`)

| 확인 | 결과 |
|---|---|
| `area_gate.py account --skip smoke` | `통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2` |
| `area_gate.py frame --skip smoke` | `통과 11 · 실패 1 · 도구 없음 0 · 건너뜀 2`. 넘어진 것은 `test_offline_draft_trouble_real_browser.py` 의 `[25-sent0]` 하나이고 옛 코드 쪽에서 넘어졌다(새 코드 `7951 passed, 1 skipped`). 전부터 가끔 넘어지는 시험이라 계획서 8절에 적었다 |
| `compare_area.py account . all` | `갈래 4 · 같음 4 · 다름 0 · 못 돎 0` |
| `compare_area.py frame . all` | `갈래 15 · 같음 5 · 다름 10 · 못 돎 0`. 까닭은 앞의 확인과 같다: 일부러 바꾼 셋(내 할 일만 보기 단추 · 도면 내려받기 단추 · 숨은 `#frame-user`), 그려지지 않는 나눈 화면 왼쪽 줄, CSS 규칙이 적힌 꼴. 앞에서 의심스러웠던 휴대폰 `/edit/121` 은 이번에 요소 0개 다름. 새로 나온 것은 "화면 크게" 장면의 목록 줄 너비 53.4375 와 53.4091(0.03픽셀)이고, 아래에서 다시 재 본다 |
| `smoke_select.py --since-ref 4fdf29deb7 --run`(커밋 `84999311b0` 보다 앞) | `10 failed, 43991 passed, 339 skipped`. 둘은 시작 커밋에서도 넘어지고, 다섯(`tests/postgres`)은 따로 돌리면 통과하고, 셋은 이 구역 몫이라 고쳤다 |

옛 로그인 코드와 일부러 다르게 한 곳: 안 쓰이던 `_build_next_param` 을 없앴다. 마지막 로그인 시각을 적는 함수는 DB 여는 줄을 `try` 밖에 둔다.
계정 바꾸기에서 이미 앞에서 확인한 `not actor` 를 다시 묻지 않는다. 로그인 화면의 주석뿐인 `<script>` 를 뺐다. 조용히 넘어가던 두 자리에 서버 기록을 한 줄씩 남긴다.

## 새 바탕 `clean/base-1228` 을 받은 일

부딪힌 28개를 풀었다. 다른 구역의 장부는 새 바탕 것을 고른 뒤, 옛 파일의 차이가 틀의 갈림 줄뿐인 것을 확인하고 다시 적었다.

1. **구역 스위치 표시**: 새 셸(`frontend/frame/shell/` 의 `fetch.ts` · `cache.ts` · `rows.ts` · `navigate.ts`)과 `runtime/release-watch.ts` 에 넣었다. 받아 둔 화면에도 어느 스위치로 그렸는지 함께 적는다.
2. **갈림 줄**: 새 틀 템플릿에 주문 구역의 줄을 넣었다. 거꾸로 다른 구역의 새 템플릿이 옛 틀 파일을 부르던 곳에는 틀의 줄을 넣었다(아래 목록). `split_lines.py` 는 빠진 곳이 없다고 답한다. 메뉴 없이 뜨는 화면을 위해 `frontend/frame/styles/bare.css` 를 `base.css` 에서 떼어 냈다.
3. **먼저 묻는 단추**: 넣은 곳이 없다. 옛 틀의 로그아웃 · 관리자로 돌아가기 · 계정 바꾸기는 묻지 않고 바로 보내고, 새 틀도 똑같이 둔다. 카드의 승인 단추는 처음부터 `type="button"` 이라 스크립트 없이는 보내지 않는다. 로그아웃도 묻게 하려면 따로 정해야 한다.
4. **못 받은 실행 파일**: 새 머리(`templates/frame/head.html`)의 첫 인라인 스크립트와 새 셸에 넣었다.

새 바탕 위에서 다시 확인한 결과:

| 확인 | 결과 |
|---|---|
| `compare_area.py frame . screens`(들어가기 갈래 포함) | `갈래 13 · 같음 4 · 다름 9 · 못 돎 0`. 받기 전 견주기와 요소마다 대조해 새로 나온 다른 요소는 0개. 들어가기 PC · 태블릿에서 다른 것도 그려지지 않는 나눈 화면 왼쪽 줄뿐이다 |
| `compare_area.py account . all` | `갈래 4 · 같음 4 · 다름 0 · 못 돎 0`. 로그인에는 화면 갈래가 따로 없어 네 갈래를 모두 돌렸다. 한 장면은 다시 해서 같아졌다 |
| `compare_area.py frame . behave --only behave-looks` | `다름 1`. 전과 같은 자리다. PC 에서 [화면 크게]를 누른 바로 그 장면만 글자 너비가 0.03~0.13픽셀, 메뉴 줄 전체로는 0.5픽셀 다르다. 같은 크기로 다시 연 장면과 나머지 장면은 모두 같고, 배율을 적는 값과 순서도 옛 코드와 같다. 왜 그 순간만 다른지는 밝히지 못했다 |
| 바뀐 시험 319개 파일 | 끈 갈래 `9879 passed`. 켠 갈래 `3 failed, 9876 passed`, 그 셋을 고쳐 통과 |
| 이어진 나머지 시험 198개 파일 | 끈 갈래 `1 failed, 3392 passed, 15 skipped`, 켠 갈래 `80 failed, 3313 passed, 15 skipped`. 고친 뒤에는 넘어졌던 파일만 두 갈래로 다시 돌려 모두 통과 |

켠 갈래에서 넘어진 것은 모두 시험이 옛 파일 이름만 알던 탓이었고, 새 틀 코드는 고치지 않았다.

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

서버 함수 36개. 모두 함수 맨 위 세 줄이다(`if uses_new("frame"):` · 새 모듈 부르기 · 돌려주기).

- `foms/services/gnav_contract.py` 2곳 → `foms/areas/frame/gnav.py`
- `foms/services/foms_split_view.py` 4곳 → `split_view.py`
- `foms/services/common/menu_choice.py` 14곳 → `menu_items.py` · `menu.py`. `clear_cache` 는 옛 기억도 함께 비운다.
- `foms/services/erp_template_filters.py` 16곳 → `filters.py`

`tests/areas/frame/test_old_names_lead_here.py` 가 켠 때와 끈 때를 확인한다. 옛 시험 가운데 `test_menu_choice` ·
`test_menu_choice_day_one` · `test_split_side_items` · `test_tablet_rail_contract` · `test_production_nav_home_only_1127` 의 14개는
`menu_choice` 안의 이름을 바꿔 끼운다. 켠 채로 돌리면 새 모듈의 이름을 바꿔 끼우도록 고쳐, 켜도 꺼도 통과한다.

템플릿은 `{% if area_is_new('frame') %}` 로 가른다.

- 파일 통째: `templates/partials/shared/` 의 layout_head · layout_nav · layout_flash · layout_scripts · erp_sub_nav · foms_tablet_rail · erp_mobile_menu_drawer · erp_mobile_bottom_nav · foms_side_tab · foms_split_shell · foms_reason_sheet · csrf_bootstrap · foms_font_scale_control · foms_theme_toggle · foms_density_toggle · foms_ui_zoom_control · alpine_layout · foms_alpine_toast · htmx_layout · wide_surface_omitted_marker · mobile_surface_omitted_marker · erp_mobile_shell · foms_p2_surface_bundle · foms_attachment_preview_modal
- 매크로 몸 안: 같은 폴더의 channel_mark · mobile_queue_pager · erp_mobile_queue_card_v2, `templates/macros/foms_kv.html`
- 주소 두 줄: `js_chains/measurement-entry.html` · `js_chains/shipment-entry.html`
- 스크립트와 모양 파일을 부르는 줄: `grep -rln "dist/frame-" templates --include=*.html | grep -v templates/frame/` 로 모두 나온다.
- 넣지 않은 것: foms_app_shell · erp_mobile_shell_header · erp_mobile_early_tap · foms_master_list · foms_mobile_queue_attachment_preview_bundle. 위의 옛 파일만 부르므로 켜면 저절로 안 쓰인다.
- `admin` · `cs` · `orders` 의 layout 과 `orders/gnav_swap_shell.html` 은 그대로다. 끼우는 조각 안에서 갈린다.

`perf_scan.py --guard` 는 고친 파일을 통째로 보므로 deploy 에 합칠 때 `production/partials/home_scripts.html` · `production_floor/partials/home_scripts.html` 의
"다중 script" 를 다시 알린다. 태그 수는 전부터 많았고, 켠 채로 나가는 태그 수는 늘지 않았다. 합치는 쪽이 정한다.

## 고친 다른 구역 파일

- 새 바탕을 받으면서 틀의 갈림 줄을 넣은 새 템플릿: `as_board/body` · `assistant/send` · `board/styles` · `construction_home/{body,head_styles,styles}` · `order_detail/{mobile_order_detail,order_detail_mobile_v2}` · `order_edit/erp_order_js` · `order_new/wizard/wizard_shell` · `partner_portal/{home,layout,order_detail}` · `partner_portal/partials/flatpickr_head` · `share/{bundle,drawing}`
- 시험 도움 파일: `tests/support/` 의 `asset_urls` · `production_open_home` · `production_open_sheet` · `production_home_step_panel_seed` · `v3_shell_cohort`
- 옛 주소만 보던 시험은 켠 때의 새 주소도 알아보게 했다. 고친 시험은 `git diff --stat 4fdf29deb7 -- tests` 로 모두 나온다. `test_switch_opens_whole_page.py` 는 환경변수로 켜 둔 구역을 끄고 시작하게 하고, 새 틀을 켠 때를 보는 시험을 더했다.
- 새 바탕을 받은 뒤 더 고친 시험: `test_dashboard_order_pane` · `test_order_items_master_detail_contract` · `order_new/test_same_n4h` · `test_foms_p1_remaining` · `assistant/test_send_page_same` · `test_entry_chain_parallel_contract`. 새 묶음을 옛 파일 줄로 펼치거나 지금 스위치대로 그려서 전과 똑같이 엄하게 본다.

## 지우지 못하는 옛 파일

- `foms-lightbox.css` · `foms-drawing-mobile.css`: 손님에게 보내는 공유 화면 넷과 협력사 화면 넷이 아직 쓴다. `lightbox.js` 는 그 화면들이 옛것인 동안만 쓴다.
- `css_bundles/erp-pro` · `css_bundles/foms-mobile-surfaces`: 협력사 두 틀, `channel/wam_error` · `cs/cs_agent_send` · `assistant/send` 가 쓴다.
- `column-resizer.js` · `upload-progress.js` 와 낱개로 불리는 바탕 CSS(색 이름표 · 단추 · 칸 · 화면 크기 · 달력 · 채널 표시): 여러 구역이 직접 부른다.
- `foms/services/common/template_warm.py` 는 옛 카드 템플릿만 미리 데운다. 켠 뒤에는 `frame/pieces/queue_card.html` · `queue_pager.html` 을 더해야 첫 화면이 느려지지 않는다.

## 알아 둘 것

- 새 머리는 `{% block head %}` · `{% block styles %}` 를 두지 않는다. 끼워 넣은 조각 안의 block 은 자식 화면이 바꿀 수 없어서 옛 머리에서도 늘 비어 있었다.
- 옛 머리의 `FOMS_DEBUG` 콘솔 알림 한 줄은 옮기지 않았다(운영 화면에서는 나오지 않는 개발용 글).
- 같은 CSS 합치기: 옛 56개 가운데 48개는 글자까지 같고, 나머지는 여러 파일에 똑같이 있던 규칙을 한 곳으로 모았다.
- 고객 공유 화면 · 협력사 화면은 `foms-drawing-mobile.css` · `foms-lightbox.css` · `foms-reason-sheet.css` 를 옛 주소에서 싣는다. 옛 틀을 지울 때 그 줄도 함께 바꿔야 한다. 사진 크게 보기 스크립트는 그 화면과 틀이 모두 새것이면 `dist/frame-lightbox.js`, 하나라도 옛것이면 옛 `lightbox.js` 다.
