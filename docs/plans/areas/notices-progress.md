# 알림 — 진행 글

**지금 하는 것:** 옮길 화면과 서버 코드를 모두 새 자리에 만들어 합쳤고, 세 구역을 옛 코드와 통째로 견주었다. 까닭을 모르는 차이는 없다(아래 '구역 통째로 견준 결과'). 지금은 새 코드를 일부러 틀리게 바꿔 시험이 잡는지 보고 있다(`wrong_copies.py`, 알림톡 → 알림 → 공지 → 뒤에서 도는 코드 차례). 시험이 놓친 곳은 시험을 더한다.

**다음에 할 것:**

1. 기능 목록 `notices.md` 는 719줄을 모두 채웠다(끝).
2. 알림톡 서버 코드에서 놓친 144곳을 새 시험까지 넣어 다시 돌린다. 이어서 알림 · 공지 · 뒤에서 도는 코드도 놓친 것만 다시 돌린다.
3. 알림 화면 코드(TS)도 일부러 틀리게 바꿔 본다. 구역 관문은 세 구역 모두 돌렸고, 남은 실패는 `send.py` 9행 하나다.

## 구역 관문(`area_gate.py`)

| 구역 | 결과 |
|---|---|
| 알림톡 | 첫 번째에 통과 7 · 실패 5 · 건너뜀 2. 그 가운데 셋(옮긴 화면 코드 · 옮긴 템플릿 · 장부)은 표의 까닭 글이 빠진 것이라 채웠고, 따로 돌리니 모자란 것이 없다. 남은 둘은 까닭이 하나다. `send.py` 9행이 세션 공장을 `foms/core` 없이 가져오는데 `foms/core` 에 아직 그 자리가 없다(전체 총괄 몫, `notices-needs.tsv`). 구역 시험은 옛 코드 · 새 코드 모두 이 하나만 빼고 2002개 통과. 구역 시험을 다시 돌리니 끈 채 · 켠 채 모두 `1 failed, 2343 passed`(201.74s · 154.71s)이고 실패는 `test_our_new_code_is_clean` 하나다 |
| 공지 | 나머지까지 돌림. npm 셋 통과. 구역 시험은 끈 채 · 켠 채 모두 `1 failed, 1654 passed`(198.26s · 205.82s). 실패는 아래 알림과 같은 하나다 |
| 알림 | 나머지까지 돌림. npm 셋 통과. 구역 시험은 `1 failed, 3376 passed, 132 warnings in 244.10s`. 실패 하나는 `test_clean_area.py::test_our_new_code_is_clean` 이고, 알림톡과 같은 `send.py` 9행 때문이다 |
| 알림 · 공지 | 옮긴 코드 · 화면 코드 · 템플릿 · CSS · 장부 · 구역 규칙 · ruff · 스위치 시험 여덟 가지는 두 구역 모두 통과. npm 과 구역 시험을 돌리고 있다 |

## 화면을 열어 둔 채 스위치를 바꾼 순간(`switch_moment.py`)

| 구역 | 결과 |
|---|---|
| 공지 | 넷 모두 같음 |
| 알림톡 | 넷 모두 같음 |
| 알림 | 넷 모두 같음(견주기 표의 자리표 둘을 고친 뒤) |

## 일부러 틀리게 바꿔 본 결과(`wrong_copies.py`)

| 곳 | 결과 |
|---|---|
| 알림톡 서버 코드 | 520곳 가운데 490곳 남짓 봄. 놓친 자리마다 시험을 더했다(시공일 안내 · 이력 · 못 간 안내 · 안내 글에 들어가는 품목과 날짜 · 번호 읽기). 놓친 자리 74곳을 다시 돌리니 넷이 남았고, 하나(`history.py` 192행)는 시험을 더했다. 셋(`history.py` 44 · 59 · 154행)과 `channel.py` 69행은 바꿔도 결과가 같은 자리다 |
| 알림톡 화면 코드 | 261곳을 모두 봄. 256곳을 잡고 다섯을 놓쳤다. 둘(`picker.ts` 24행 · `trace_history.ts` 174행)은 시험을 더했고, 셋(`trace.ts` 41 · 49 · 126행)은 바꿔도 결과가 같은 자리다 |
| 공지 화면 코드 | 450곳을 모두 봄. 445곳을 잡고 다섯을 놓쳤다. 다섯 중 둘(`form.ts` 145 · 170행, 보낼 주소와 돌아갈 주소)은 시험을 더했고, 셋(`audience.ts` 41행 · `images.ts` 32행 · `parts.ts` 37행)은 바꿔도 결과가 같은 자리다 |
| 알림 서버 코드 | 536곳 가운데 50곳 봄(도는 중). 종(`bell.py`)과 읽음 처리(`bell_marks.py`)에서 놓친 자리는 `test_alerts_gaps_same.py` 27개로 메웠다. `bell_marks.py` 23 · 103행과 `push_subscriptions.py` 51행은 바꿔도 결과가 같은 자리다. 41행의 기본값 둘은 부르는 쪽이 늘 값을 넘겨서 바꿔도 결과가 같은 자리다 |
| 뒤에서 도는 서버 코드 | 틀리게 바꾸기에 앞서 시험이 한 번도 지나가지 않던 줄을 찾아 `test_notify_small_gaps_same.py` 57개와 `test_notify_background_gaps_same.py` 37개로 메웠다. 틀리게 바꿀 목록은 둘이다. 첫 목록(받는 사람 · 휴대폰 알림 보내기 · 재촉)과 둘째 목록(시공자 알림 · 도면 마감 · 당일 실측 · 출고 변경 등)이 알림 · 공지 다음 차례다. |
| 알림 화면 코드 | 710곳을 보는 중. `call.ts` 72행(급한 호출 창을 다시 열 때 고른 사람 비우기)은 시험을 더했다 |
| 공지 서버 코드 | 차례를 기다림 |

## 구역 통째로 견준 결과

| 구역 | 결과 |
|---|---|
| 알림톡(`alimtalk`) | 갈래 14 가운데 11 같음. 다른 셋은 주소 읽기이고 모두 '화면 HTML'(새 틀로 그려 늘 다름). 화면은 세 크기 15장면씩, 누르기도 모두 같음 |
| 공지(`notice_board`) | 갈래 24 가운데 여섯만 다름. 모두 '화면 HTML'(새 틀로 그려 늘 다름)과 'CSS 규칙만'(요소 모양은 같음). 계정 이름이 틀려 돌지 못한 장면은 고쳐 다시 돌리니 같음 |
| 알림(`alerts`) | 갈래 25 가운데 18 같음. 셋은 주소 읽기의 '화면 HTML'. 화면 셋은 영업 계정이 급한 창에 가려 종을 누를 수 없던 줄(옛 화면도 같음)이라 목록에서 뺐다. 나머지 하나는 2.2초 만에 사라지는 안내 글이 찍는 순간에 걸린 것으로, 찍는 때를 앞당기니 같음(태블릿은 두 번째에 같아짐). 고친 뒤 다시 돌리니 안내 글도 같음 |

가지 `clean/notices`. 계획서 `docs/plans/2026-12-25-r8-notices-plan.md`, 작업표 `notices-tasks.json`, 옮길 표 `tools/qa/moves/notices/`.

## 이어서 할 때 볼 것

- 컴퓨터가 새것이면 `bash tools/qa/cloud_ready.sh` 부터 돌리고, 명령마다 앞에 `. /tmp/foms-env.sh;` 를 붙인다.
- `docs/guides/AREA_MOVE_GUIDE.md` 가 계획서보다 먼저다. 계획서에는 옛 파일에 이름만 남기라고 되어 있지만 그 일은 하지 않는다. 뒤에서 도는 코드는 새 자리에 옮겨 두고 `tests/support/moved_in_place.py` 로 똑같이 도는지만 본다.
- 바탕(`foms/core` · `frontend/shell` · `tests/conftest.py` · `tools/qa` 도구)은 고치지 않는다. 필요한 것은 `notices-needs.tsv` 에 적는다.
- 알림 구역의 새 코드는 `foms.core.alimtalk` 를 부르지 않는다. 끝없이 돈다.

## 작업별 상태

| 작업 | 상태 |
|---|---|
| p0 옮길 표 | 끝. 표 열네 장, 옮긴 것이 옛것과 뜻이 같음 |
| p1 준비물 · 주소 목록 · 견주기 표 | 준비물 · 주소 목록 · 견주기 표를 모두 만듦. 화면 목록과 누르기를 옛 코드끼리 견주어 모두 같음을 확인함 |
| p2 시험 길 표 · '한 번만' 시험 | 끝. 바깥으로 나가려 한 시험은 실패하고(바탕의 막이), '한 번만' 고정 시험 여섯은 스위치를 끈 채로도 켠 채로도 초록 |
| c0 빈 틀 넷 | 끝 |
| n1 글 · 규칙 · 갈 곳 | 끝. 옛 함수와 견주는 시험이 있음 |
| n2 받는 사람 · 배지 · 실시간 | 끝. 옛 함수와 견주는 시험이 있음 |
| n3 휴대폰 알림 보내기 | 끝. 옛 함수와 견주는 시험이 있음 |
| n4 재촉 · 되새김 | 끝. 옛 함수와 견주는 시험이 있음 |
| n5 시공자 알림 · 시공일 알림톡 | 끝. 옛 함수와 견주는 시험이 있음 |
| n6 도면 마감 · 당일 실측 | 끝. 옛 함수와 견주는 시험이 있음 |
| added 새로 맡은 알림 파일 | 끝. 표를 둘로 나눔(`R8-added-first` 는 다른 표가 먼저 부르는 것) |
| k1 알림톡 · 문자 보내기 | 끝. 옛 함수와 견주는 시험이 있음 |
| k2 알림톡 화면 서버 | 끝. 못 보낸 알림톡 화면은 k3 과 함께 옮김 |
| k3 주문 화면의 알림톡 창 셋 | 끝 |
| a1 종 알림 주소 | 끝. 옛 함수와 견주는 시험이 있음 |
| a2 휴대폰 알림 받기 | 끝. 옛 함수와 견주는 시험이 있음 |
| a3 알림 패널 | 끝. 견주기 브라우저는 알림을 허락하지 않아 거절된 화면만 견줬다. 바꾸기 전에 진짜 아이폰(홈 화면 앱)과 안드로이드에서 켜기 · 시험 알림 · 끄기를 한 번씩 볼 것 |
| a4 급한 알림 창 · 관리자 알림 보내기 | 급한 알림 창과 소리, 급한 호출 창은 끝(지도 화면과 회사 지식 화면은 급한 알림 창이 뜬 모습을 견주지 못해 스테이징에서 한 번 볼 것). 보내기 화면과 PC 종도 끝. 현황판에는 이제 종 단추가 없어서, 종을 연 모습은 시공 화면 PC 에서만 견줬다 |
| b1 공지 서버 | 끝. 옛 함수와 견주는 시험이 있음 |
| b2 관리자 공지 화면 | 끝. 규칙 목록에서 다른 13건은 까닭이 있음(옮기지 않은 단추 규칙 2 · `[hidden]` 의 `!important` 5쌍 · 차례 1). 요소 모양은 하나도 다르지 않음 |
| b3 직원 공지 창 · 목록 | 끝 |

## 정한 것과 까닭

- 새 코드는 알림의 옛 자리를 부르지 않는다. 다른 구역 몫과 배지 기억 그릇, 실시간 방 이름만 옛 자리에서 가져온다. 다른 구역이 알림의 값과 규칙을 쓸 때는 `foms/areas/notify/service/shared.py` 를 거친다.
- 폴더는 넷이다: `notify`(뒤에서 도는 코드) · `alerts` · `notice_board` · `alimtalk`. `notices` 는 옛 `templates/notices/` 와 이름이 겹쳐 쓰지 못한다.
- `admin_send.py` 는 `R8-added.json` 에서 떼어 `R8-send.json` 으로 옮겼다. 주소가 있는 코드와 뒤에서 도는 코드가 한 표에 섞이면 `moved_in_place` 로 돌릴 수 없다.
- 뒤에서 도는 코드(표 n1~n6 · added · k1)를 새 코드로 갈아 끼우고 시험 150개 파일(2,600여 개)을 돌린 결과가 옛 코드와 같다.
- 종 배지의 30초 기억은 옛 그릇(`badge_cache.py` 의 `_badge_cache`)을 새 코드도 함께 쓴다. 그릇이 둘이면 옛 코드로 읽은 알림이 새 코드의 배지에 30초 동안 남는다.
- 새 주소는 스위치를 켜고 옛 코드와 견주었다. 알림 256줄 · 알림톡 48줄 · 공지 115줄에서 다른 것이 없다(SQLite). PostgreSQL 과 휴대폰으로 돌려도, 받는 번호 막이를 켜고 돌려도 다른 것이 없었다.
- `clean_area.py` 는 네 스위치 모두 0 으로 끝난다. 따로 커밋하는 세션 · 뒷일의 기록 줄 · 실시간 연결 · 세션에 적힌 로그인 번호는 바탕에 새로 낸 문을 쓴다(`docs/guides/AREA_BASE_NAMES.md`). 옛것과 같은지는 `tests/domains/test_notify_core_doors_same.py` 가 견준다.
- 누르기 견주기는 묶음마다 자료를 되돌리지 않는다. 한 사람이 세 크기를 다 하면 PC 에서 확인한 공지와 급한 알림이 태블릿 · 휴대폰에서는 뜨지 않아 '둘 다 안 뜸'끼리 같다고 나온다. 그래서 크기마다 다른 사람(`TWINS`)이 한다.

## 갈림 줄을 넣은 자리

옛 줄은 한 글자도 바꾸지 않고 `{% if area_is_new('<스위치>') %}` 안에 두었다. 스위치를 끄면 전과 같다.

| 파일 | 무엇 | 스위치 |
|---|---|---|
| `templates/partials/shared/layout_scripts.html:92` | 공지 창 | `notice_board` |
| `templates/brain/ds/layout.html:102` | 공지 창 | `notice_board` |
| `templates/orders/partials/erp_order_tab.html:630` | 알림톡 보내기 창 | `alimtalk` |
| `templates/orders/partials/erp_order_tab_mobile.html:589,590` | 알림톡 보내기 창 · 고르는 창 | `alimtalk` |
| `templates/orders/partials/erp_order_js.html:24` | 알림톡 보내기 스크립트 | `alimtalk` |
| `templates/orders/partials/erp_order_tab.html:631` · `erp_order_tab_mobile.html:591` | 알림톡 보낸 기록 창 | `alimtalk` |
| `templates/partials/shared/layout_scripts.html:111` | 알림톡 보낸 기록 스크립트 | `alimtalk` |
| `templates/orders/partials/erp_order_js.html:19` · `templates/measurement/dashboard.html:6` · `templates/measurement/partials/dashboard_fragment.html:8` | 알림톡 보낸 기록 CSS | `alimtalk` |
| `templates/partials/shared/layout_head.html:673` · `templates/drawing/wizard.html:19` · `templates/brain/ds/layout.html:28` · `templates/measurement/map_view.html:1328` | 급한 알림 창 CSS | `alerts` |
| `templates/partials/shared/layout_scripts.html:64` · `templates/drawing/wizard.html:806` · `templates/brain/ds/layout.html:29` · `templates/measurement/map_view.html:1561` | 알림 쓰기 도움 | `alerts` |
| `templates/partials/shared/layout_scripts.html:80,81` | 휴대폰 알림 창과 스크립트 | `alerts` |
| `templates/partials/shared/layout_scripts.html:85~87` | 급한 호출 창과 스크립트 | `alerts` |
| `templates/partials/shared/layout_scripts.html:97,98` | 여러 탭 맞추기 · 휴대폰 알림 켜기 | `alerts` |
| `templates/partials/shared/layout_scripts.html:83` · `layout_head.html:386` | 알림 짚어 주기 스크립트 · 휴대폰 알림 창 모양 | `alerts` |
| `templates/partials/shared/layout_head.html:674` · `templates/drawing/wizard.html:808` · `templates/brain/ds/layout.html:30` · `templates/measurement/map_view.html:1562` | 급한 알림 창과 소리 스크립트 | `alerts` |
| `templates/partials/shared/js_chains/erp-dashboard-entry.html:11` · `templates/orders/partials/dashboard_main.html:234` | PC 종 스크립트 · CSS | `alerts` |

## 전체 총괄이 알아 둘 것

- 관리자 첫 화면(`/admin`): 옛 화면은 `contexts/admin/notices.css` 를 통째로 실어 머리띠의 안 읽은 공지 수(`.foms-notice-badge`)가 회색으로 보인다. `company_admin` 스위치를 켜면 이 CSS 를 싣지 않아 다른 화면과 같은 빨간색이 된다. 코드로만 확인했다.
