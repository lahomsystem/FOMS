# 공용 틀 · 로그인 구역 진행 글

가지 `clean/frame` · 시작 커밋 `4fdf29deb7` · 계획서 `docs/plans/2026-12-25-r21-frame-plan.md` · 작업표 `frame-tasks.json`

- **지금 하는 것**: R21-f4 셸 넷째 토막 · f6 나머지(설치 안내 · 휴대폰 아래 단추 · 측정) · f7 크게 보기
- **다음에 할 것**: f7 나머지(도면 알림 · 촬영 · 일정 지도 등) → f11 → k0 ~ k2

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
| `frame` | f4 셸 | 하는 중(받아 둔 조각 · 갈아 끼우기 · 옮겨 가기 끝) |
| `frame` | f4b 둘로 나눈 화면 · f5 메뉴 | 코드와 시험 끝(진짜 브라우저 확인은 f11 뒤) |
| `frame` | f6 쓰기와 끊김 | 저장·끊김 줄 끝. 설치 안내 · 휴대폰 아래 단추 · 측정은 아직 |
| `frame` | f7 작은 부품 | 하는 중(옆 서랍 · 내 것만 보기 · 까닭 창 · QR · 마이크 · 고르기 창 · 복사 · 떨림 끝) |
| `frame` | f8 · f9 · f10 CSS | 코드와 시험 끝(그림 견주기는 f11 뒤) |
| `frame` | f11 옛 틀의 갈림 줄 | 하는 중(서버 함수 끝, 템플릿은 아직) |
| `account` | k0 준비 · k1 서버 · k2 화면 | 아직 |

## 확인한 결과

| 확인 | 결과 |
|---|---|
| `cloud_ready.sh` | EXIT 0 · APP_OK · 선반 주소 16 · 파일 134 · 못 찾음 0 |
| 메뉴와 작은 부품까지 | check 0 · build 0 · vitest UTC · 한국 시간 각 721 passed · 구역 시험 290 passed · 옛 함수와 견주기 모자란 것 0 |

`tests/domains/test_frontend_build.py` 의 하나는 새 묶음을 부르는 템플릿이 다 이어질 때까지(f11) 넘어진다.

## 정한 것과 까닭

- 바탕 본체(c) · 뼈대(s) · 워커(w) 작업은 하지 않는다. 필요한 것은 옛 자리에서 그대로 부른다.

## 갈림 줄을 넣은 옛 파일

서버 함수 34개. 모두 함수 맨 위 세 줄이다(`if uses_new("frame"):` · 새 모듈 부르기 · 돌려주기).

- `foms/services/gnav_contract.py` 2곳 → `foms/areas/frame/gnav.py`
- `foms/services/foms_split_view.py` 4곳 → `split_view.py`
- `foms/services/common/menu_choice.py` 14곳 → `menu_items.py` · `menu.py`. `clear_cache` 는 옛 기억도 함께 비운다.
- `foms/services/erp_template_filters.py` 16곳 → `filters.py`

`tests/areas/frame/test_old_names_lead_here.py` 가 켠 때와 끈 때를 확인한다. 옛 시험 가운데 `test_menu_choice` ·
`test_menu_choice_day_one` · `test_split_side_items` · `test_tablet_rail_contract` · `test_production_nav_home_only_1127` 의 14개는
`menu_choice` 안의 이름을 바꿔 끼우므로 켠 채로는 넘어진다. 켠 뒤 옛 자리를 정리할 때 새 모듈을 바꿔 끼우게 고친다.

## 알아 둘 것

- 새 머리는 `{% block head %}` · `{% block styles %}` 를 두지 않는다. 끼워 넣은 조각 안의 block 은 자식 화면이 바꿀 수 없어서 옛 머리에서도 늘 비어 있었다.
- 옛 머리의 `FOMS_DEBUG` 콘솔 알림 한 줄은 옮기지 않았다(운영 화면에서는 나오지 않는 개발용 글).
- 같은 CSS 합치기: 옛 56개 가운데 48개는 글자까지 같고, 나머지는 여러 파일에 똑같이 있던 규칙을 한 곳으로 모았다.
- 고객 공유 화면 · 협력사 화면은 `foms-drawing-mobile.css` · `foms-lightbox.css` · `foms-reason-sheet.css` · `lightbox.js` 를 옛 주소에서 싣는다. 옛 틀을 지울 때 그 줄도 함께 바꿔야 한다.
