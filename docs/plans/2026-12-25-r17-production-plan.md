# 열일곱째 구역 "생산"을 새 자리로 옮기는 계획

바탕 문서: `docs/plans/2026-12-22-clean-code-plan.md`(큰 계획) · `docs/guides/AREA_MOVE_GUIDE.md`(아래에서는 "지침서") · `docs/plans/2026-12-25-r4-board-search-plan.md`(넷째 구역 계획. 절 이름을 그대로 땄다). 같이 보는 파일: `docs/plans/areas/production.md`(기능 목록 1,403줄) · `tools/qa/moves/production/R17-*.json`(옮길 표 18개) · `docs/plans/areas/production-tasks.json`(작업 47개) · `docs/plans/areas/production-boundary.tsv` · `docs/plans/areas/production-needs.tsv`.
"확인"은 코드를 읽거나 명령을 돌려 본 것이고 "짐작"은 그렇지 않은 것이다.

## 0. 한눈에

1. 생산은 파이썬 164파일 30,000줄쯤, 스크립트 52개 9,756줄, 템플릿 47개 2,405줄, CSS 18개 4,568줄이다(확인). 주소는 50개고 그 가운데 13개는 30일 동안 한 번도 안 쓰였다.
2. 폴더는 여덟, 스위치는 일곱이다. 바닥 `production_base`(주소 없음 · 스위치 없음) 위에 자재 `production_materials` · 포장 `packing` · 재제작 `remake` · 부품 표시 `production_marks` · 제작 단계 `production_steps` · 현장 화면 서버 `production_floor` · 현장 화면 `production_screen` 이 선다. 이 차례로 하나씩 켠다.
3. 받아쓰지 않고 도구가 옮긴다. 파이썬 표 18개를 `move_code.py` 로 미리 보니 모두 종료 0 이었다(확인). 함수 줄로 세면 파이썬 19,076줄 가운데 3,373줄(함수 50개), 스크립트 10,591줄 가운데 1,943줄(함수 80개)만 사람이 나눈다. 열 줄에 여덟 줄은 도구가 글자 그대로 옮긴다.
4. 옛 코드가 바뀌면 새 코드도 함께 고쳐야 통과하는 검사를 붙인다(R17-a3). 다른 창은 멈추지 않고 옛 코드를 고치고, 그 커밋은 "새 자리도 고쳐라"는 빨간 줄을 본다. 그대로 옮긴 것은 표를 다시 돌리면 끝나고, 손본 함수만 사람이 다시 본다.
5. 작업은 47개다. 준비 3 · 도구로 옮기기 18 · 모으기 1 · 손보기 8 · 화면 9 · 견주기 7 · 뒤에서 도는 일 1.
6. 가장 큰 위험은 셋이다. 공장 태블릿 13대가 온종일 켜진 채 30초마다 부르는 주소(아주 많이 불린다)를 바꾸는 일, 주문 문서를 고치는 긴 저장 길 열둘을 나누는 일, 다른 창 둘이 날마다 고치는 홈 화면 파일(한 파일이 보름에 35번)을 옮기는 일이다.
7. 스크립트 표는 만들지 못했다. `move_script.mjs` 에 미리 보기가 없어 돌리면 곧바로 파일을 쓰기 때문이다(확인). 도구에 미리 보기를 더해 달라고 `docs/plans/areas/production-needs.tsv` 에 적었다.

## 1. 구역 경계

### 넣는 것 (주소 50개)

"얼마나 쓰나"는 운영 접속 기록 30일치에서 사람이 부른 것만 보고 적은 것이다. `?tab=` · `?view=` 처럼 물음표 뒤로 갈리는 기능은 여기 안 보인다.

| 스위치 | 주소(얼마나 쓰나) |
|---|---|
| `production_materials` 11 | 가끔: API 목록 · 주문 자재 읽기 / 드물게: 화면 `/erp/production/materials` · `/materials/stats` · API 저장 · 이름 찾기 · 통계 / 한 번도 안 쓰임: 만들기 · 고치기 · 차례 바꾸기 · 올리기 |
| `packing` 2 | `/api/erp/shipment/packing/<id>` GET 가끔 · POST 가끔 (출고 blueprint 에 달려 있다) |
| `remake` 8 | 드물게: 양식 · 방문 · 등록 · 취소 / 한 번도 안 쓰임: 사진 · 결정 · 제작 · `/api/installer-pay/remake-line` |
| `production_marks` 10 | `GET /api/production/part-marks` 아주 많이 · POST 자주 · 취소 미리 보기 가끔 · 받을 사람 가끔 · 이력 드물게 · 시트 드물게 · basic 한 번도 안 쓰임 / 검수 사진 GET 가끔 · POST 드물게 · DELETE 한 번도 안 쓰임 |
| `production_steps` 14 | 가끔: 바뀐 것 확인 · 완료 / 드물게: 공장 완료 · 공정 단계 · 보류 · 시작 · 완료 취소 · 불량 · 불량 풀기 · AS 완료 · 다시 제작 / 한 번도 안 쓰임: 취소 · 물류 · 날짜별 완료 |
| `production_floor` 5 | `/erp/production/home` 아주 많이(실패도 자주) · 현장 알람 자주 · 작은 그림 자주 · 작업 시트 자주 · 언어 가끔 |
| `production_screen` | 홈과 작업 시트 두 주소를 한 번 더 감싼다. 서버 답은 같고 템플릿 · 스크립트 · CSS 만 새것이다 |

홈 주소 하나가 답을 여러 꼴로 낸다(확인). 탭(`tab`) · 날짜 판 조각 · 탭 숫자만 · 판 하나 · 주문 하나로 가기 · 끝난 것 보기 · 조각 · 온 화면이다. 견줄 때 꼴마다 장면을 하나씩 둔다.

### 빼는 것

- 생산 폴더에 있지만 도면 것인 파일 23개쯤 4,600줄(펜 기록 · 도면 수정 요청 · 도면 메모). 구역 표가 도면으로 세고, 펜 스크립트는 도면 최종 펜 화면과 함께 쓴다. `foms-production-pen.js` 도 형제와 함께 보낸다. 생산의 새 코드는 옛 자리에서 그대로 부른다.
- `foms/web/production/blueprint.py`: 앱 전체 템플릿 이름(`T` · `tr` · `prod_lang`)을 단다. 옛 자리에 두고 마지막 창에서 바탕으로 옮긴다.
- 등록 파일 셋(`__init__.py`)과 영어 답 고리 `lang_reply.py`: blueprint 일곱의 `after_request` 로 돈다. 스위치는 주소 함수만 바꿔 끼우니 이 고리는 새 코드에도 그대로 걸린다(확인).
- `foms/services/auth/freelancer_screens/production.py`: 형제 파일이 가는 권한 구역으로.

### 남의 폴더에 있지만 생산이 가지는 것

- 포장: 주소는 출고 blueprint 에 있지만 공장이 쓰고 생산 규칙을 21곳에서 부른다.
- 재제작: 파일이 주문 · 알림 · 출고 · 시공 폴더에 흩어져 있다. `remake_state.py` 는 아홉 구역 27파일이 읽는다.
- 바뀐 것 알림 `notifications/production_change.py`: 도면 3 · 주문 4 · 시공 1의 저장 길이 부른다.

### 한 파일에 섞인 곳

- `foms/api/production/orders.py`(1,548줄): 주소 열 개가 한 파일에 있다. 주소마다 새 파일 하나로 가른다(`routes/start.py` 등).
- `production_home_read_model.py`: 속의 `_read_orders` 를 P-2 가 `foms/areas/production_home/` 으로 옮기는 중이다(확인. 그쪽 스위치는 구역 스위치가 아니라 환경변수다). 나머지는 바닥으로 간다. P-2 가 합쳐지면 R17-r9 표를 다시 만든다.

### 속도와 캐시

- 30초 받아 오기: 태블릿 13대 × 30초. 받아 오기는 서버 시각(`since` · `server_time`)만 쓴다(확인). 쿼리 수와 답의 칸 이름이 옛것과 같아야 한다.
- 캐시는 넷이다. 현황판 캐시(생산 묶음) · 종 배지 캐시 · 시공비 캐시(`live_cache.drop`) · 영어 번역 기억(`lang._CACHE`, 서버 한 대 안). 앞 셋은 옛 이름을 그대로 써서 옛 코드와 새 코드가 같은 캐시를 비운다. 번역 기억은 두 벌이 되어도 답이 같다(같은 글 → 같은 번역).
- `template_warm.py` · `perf_budgets.json` 에 생산 항목은 없다(확인). 속도 기준은 옛것을 재서 정한다.

## 2. 한 덩이냐 여럿이냐

여덟 폴더로 나눈다. 가르는 기준은 "어느 주소에서 닿는가"다. 들머리 파일은 제 덩이로, 한 덩이만 닿는 파일은 그 덩이로, 둘 넘게 닿는 파일은 바닥으로 보냈다. 그 결과 덩이끼리는 바닥의 `service` 만 부르고, 층을 거꾸로 부르는 곳은 0 이다(확인).

| 폴더 | 옛 파이썬 | 새 파일 | 스위치 |
|---|---|---|---|
| `production_base` | 108파일 19,580줄 | 137 | 없음. 새 덩이들만 부르니 켜지 않은 동안은 아무도 안 부른다 |
| `production_materials` | 6 · 1,040 | 11 | 화면 둘과 API 아홉을 함께 켠다 |
| `packing` | 6 · 1,293 | 14 | API 둘 + 남의 화면에 끼는 조각 |
| `remake` | 6 · 1,416 | 12 | API 여덟 + 남의 화면에 끼는 조각 |
| `production_marks` | 9 · 1,707 | 20 | API 열. 화면은 옛것 그대로 |
| `production_steps` | 10 · 2,637 | 31 | API 열넷. 화면은 옛것 그대로 |
| `production_floor` | 14 · 2,469 | 18 | 옛 템플릿을 그대로 그린다. HTML 을 글자 그대로 견줄 수 있다 |
| `production_screen` | 스크립트 · 템플릿 · CSS | - | `production_floor` 뒤에 같은 주소를 한 번 더 감싼다 |

버린 길과 까닭.
- 한 폴더 한 스위치: 46,000줄을 한 번에 켜야 하고 문제가 나면 공장 전체를 되돌려야 한다.
- `foms/areas/production/`: `clean_area.py` 가 옛 `templates/production/` · `static/js/production/` 을 새 구역으로 센다.
- 바닥 없이 덩이끼리 서로 부르기: 서로의 `service` 만 부를 수 있어 넘겨주는 이름만 수백 개 늘어난다(현장 화면 → 바닥 242곳 · 부품 표시 → 바닥 198곳).
- 홈 화면을 `production_home`(P-2)에 합치기: 그 폴더는 다른 일꾼이 만드는 중이고 스위치 꼴도 다르다. 겹치지 않게 따로 두고, 합칠지는 총괄이 정한다.
- 서버와 화면을 한 스위치로: 홈 서버를 고친 것과 홈이 싣는 스크립트 35개를 옮긴 것을 함께 켜면 어느 쪽이 틀렸는지 가릴 수 없다.

## 3. 옛 파일 → 새 파일

표 18개가 옛 이름을 새 파일 243개로 보낸다(확인: 미리 보기 종료 0). 층은 routes 2,950줄 · service 16,196줄 · queries 1,890줄 · schemas 149줄이다. DB 를 읽는 함수 49개는 남이 부르는 이름이라 service 에 두었다(clean_area 는 층 방향만 본다).

미리 보기가 "눈으로 보라"고 한 것.
- 읽을 때 도는 줄 12곳은 도구가 옮기지 않는다(튜플로 한 번에 정한 상수 · 고리 다는 줄). R17-r11 이 손으로 옮긴다.
- 두 벌이 되는 모듈 값 110개. 거의 상수다. 돌면서 바뀌는 것은 `lang._CACHE` 와 `floor_alarm._badge_hook` 둘뿐이다.
- `logger` 이름 10곳이 새 길로 바뀐다.
- 글자로 적힌 옛 길: `order_mutation_policy.py` 의 권한 문 셋(생산 쓰기 · 바뀐 것 확인 · 포장 쓰기). 시험 둘이 이 글자를 확인하니 R17-z1 까지 옛 자리를 가리킨 채 둔다.
- `lang_reply.py` 가 표에 들어 있다. 옛 등록 파일이 다는 고리라 새 사본은 아무도 안 부를 수 있다. R17-r11 에서 보고 안 쓰이면 표에서 뺀다.

### 손볼 함수 50개와 나누는 법

뼈대(큰 토막과 줄 수)를 뽑아 보고 적었다. 속을 끝까지 읽은 것은 아니다(짐작). 일꾼이 먼저 읽고, 맞지 않으면 고쳐 적은 뒤 나눈다. "설명글"은 함수 맨 위 설명이다. 날짜와 내력이 길게 붙은 것이 많아, 한 줄로 줄이면 50줄 아래로 내려가는 함수가 여럿이다.

| 작업 | 함수(줄) | 나누는 법 |
|---|---|---|
| h3 | `api_production_start` 159 | 139줄짜리 try 하나다. 받은 값 읽기 → 잠근 채 막는 까닭 판정 → 회차 열기 → 감사 · 알림 → 답으로 가른다. 판정과 열기는 service 로 |
| h3 | `api_production_rework` 176 | 위와 같은 꼴 + 보류 문 · 단계 되돌리기. 되돌리기를 service 함수 하나로 |
| h3 | `api_production_cancel` 92 · `api_production_uncomplete` 84 | 설명글을 줄이고 판정 → 전이 → 답 셋으로 |
| h4 | `_apply_production_hold_gate` 55 | 설명글 23줄을 한 줄로 줄이면 32줄이다. 몸은 그대로 |
| h4 | `api_production_change_ack` 62 | 설명글을 줄이고 넓은 except 를 옛 답과 같은 답을 내는 한 군데로 모은다 |
| h4 | `api_production_steps` 86 | 76줄짜리 try. 사람 · 주문 읽기 → 토글(service) → 답 |
| h4 | `api_production_defect` 111 | 받은 값 다듬기 → 불량 적기(service) → 커밋 뒤 알림 → 답 |
| h4 | `api_production_hold` 71 · `api_set_logistics_status` 55 | 설명글을 줄이고 전이 부르기를 service 로 |
| h5 | `api_shipment_packing_save` 266 | 속에 든 함수 둘(`_mutate` 91 · `_mutate_factory` 21)을 밖으로 꺼낸다. 권한 → 받은 값 → 저장 → 되풀이 요청 답(18줄) → 답 |
| h5 | `apply_factory_write` 95 | 체크 고치기(23줄 for) · 상차 완료(17) · 출발 보고(13)를 함수 셋으로 |
| h2 | `apply_production_change_alert` 93 | 설명글 32줄을 줄이고 속의 `_add_row` 를 꺼낸다. 받는 사람 고르기 → 줄 만들기 |
| h2 | `finalize_production_change_alert` 46 · `_new_row` 25 | 함수 안 import 를 위로. 푸시 · 배지 · 실시간은 바탕의 알림 문으로 |
| h2 | `decide_mark` 53 · `_decide_undo` 31 | 설명글 23줄을 줄인다. 갈래는 "되돌리기 · 넘겨받기 · 새로 맡기"로 함수 셋 |
| h2 | `apply_order_changes` 61 · `mark_one` 54 | 속의 `_mutate` 27줄을 꺼낸다. `mark_one` 은 잠금 · 검사와 쓰기 · 감사를 가른다 |
| h2 | `finish_date` 50 | 잠근 채 판정과 전이를 가른다(36줄 try) |
| h2 | `set_badge_hook` 4 | global 을 없앤다. 바탕의 알림 문이 배지를 비운다 |
| h1 | `_build_change_lists` 112 | 속의 `_classify` 를 꺼내고, 사건 돌림(18줄)과 도면 이력 돌림(32줄)을 함수 둘로 |
| h1 | `collect_production_change_alerts` 53 · `collect_production_tombstones` 58 · `production_tombstone_orders` 13 | 설명글을 줄이고 쿼리는 queries 로. 함수 안 import 를 위로 |
| h1 | `build_production_home` 100 · `production_home_groups` 54 | 줄마다 도는 51줄 for 를 "한 줄 만들기" 함수로. P-2 가 넣은 갈래는 그대로 둔다 |
| h1 | `build_production_orders_query` 61 · `fetch_production_attachment_counts` 21 | 거름 셋(단계 · 찾는 말 · 내 것만)을 함수 셋으로. 넓은 except 를 좁힌다 |
| h1 | `_enrich_one_production_order` 62 | 44줄짜리 dict 를 묶음 둘(주문 칸 · 생산 칸)로 |
| h8 | `build_production_sheet_view` 93 | 바탕 dict(22줄)와 `full` 일 때만 붙는 것(32줄)을 함수 둘로 |
| h8 | `build_pane_board` 54 · `held_counts` 34 | 카드 만들기 for(17줄)와 돌려줄 dict(17줄)를 가른다. `held_counts` 는 깊은 들여쓰기를 일찍 돌아가기로 편다 |
| h8 | `material_progress_by_order` 60 · `successor_idents` 25 | 쿼리 묶음과 세기를 가른다. `successor_idents` 는 갈래를 표로 |
| h6 | `erp_production_home` 117 | 받은 값 읽기(탭 · 보기 꼴) → 자료 모으기(service) → 템플릿 값 22줄 → 답 머리글 |
| h6 | `_part_screen` 52 | 판이 있을 때 값(16줄)과 돌려줄 dict(14줄)를 가른다 |
| h6 | `production_home_days` 100 · `_home_bucket` 57 | 설명글 34줄을 줄인다. 2주 띠 만들기와 그날 판 만들기를 가른다. 빈 묶음 dict 는 schemas 로 |
| h6 | `build_revisit_rows` 53 · `build_crew` 64 · `build_my_steps` 64 | 셋 다 26~29줄짜리 for 가 몸이다. "한 줄 만들기"를 꺼낸다 |
| h7 | `stats` 79 · `save_sheet` 69 | 주문 돌림 · 줄 돌림 · 돌려줄 dict 를 가른다. `save_sheet` 는 바뀐 것 적기(20줄)를 꺼낸다 |
| h7 | `_run`(재제작) 50 | 16줄 try 뒤의 갈래를 "오류 → 답" 표로 |
| h7 | `carry_order_card` 60 · `finish_factory` 49 | 파트 돌림(18줄)을 꺼낸다. `finish_factory` 는 `finish_date` 와 같은 꼴 |
| h7 | `_when` 13 · `build_remake_board` 14 · `wait_for_factory` 3 | 함수 안 import 를 위로. 환경변수는 바탕의 설정 문으로 |

스크립트에서 손볼 큰 것: `foms-production-home.js` 를 감싼 이름 없는 함수 285줄(안의 함수를 밖으로 꺼낸다) · `parts-crew.js` 의 `plan` 62 · `render` 53 · `materials-view.js` 의 `presetRow` 52 · `foms-packing.js` 의 이름 없는 함수 58.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

- 남의 것은 옛 자리에서 그대로 부른다. 주문 전이(`transition_order` · `lock_order_row` · `execute_order_mutation`) · 권한(`erp_permissions`) · 첨부 · 저장소 · 알림 발송 · 현황판 캐시 · 도면 쪽 파일 23개가 그렇다.
- 남이 빌려 쓰는 내 이름은 옛 자리에 그대로 둔다(확인: 285곳). `remake_state` · `production_change` · `factory_constants` · `part_constants` · `ship_dates` · `packing_factory` · `production_home_read_model`(출고 · 시공) 등이다. 그 구역이 새 코드로 넘어올 때 그 구역이 새 자리의 `service` 로 바꾼다.
- 내 조각을 싣는 남의 템플릿: 시공 5 · 출고 2 · 도면 2. 옛 조각 파일 맨 위에 "새 코드인가" 한 줄을 넣어 새 조각으로 넘긴다(바탕의 템플릿 도우미가 있어야 한다).
- 스크립트 전역 이름. 내가 만들고 남이 쓰는 것 여덟(`FomsPartsBoard` · `FomsPartsCards` · `FomsPartsZoom` · `FomsPen` · `FomsPenTapStat` · `FomsProdLang` · `FomsSheetParts` · `FomsSheetRework`)은 새 스크립트도 같은 이름을 세운다. `window.x =` 금지에 걸리니 `frontend/shell` 에 "옛 스크립트에 이름 내주기" 한 자리가 있어야 한다.
- 바탕에 필요한 것은 `docs/plans/areas/production-needs.tsv` 20줄이다. 꼭 먼저 있어야 하는 것은 넷이다. 템플릿의 "새 코드인가" 도우미 · 알림 한 묶음(시험 때 막는 자리) · 옛 코드가 바뀌면 빨개지는 검사 · 스크립트 옮김 미리 보기.
- 주문 문서를 고치는 새 길 열 개 남짓은 허용 목록(`foms_order_mutation_writer_allowlist.json`)과 `tests/domains/test_rev_99.py` 에 적는다. 여러 구역이 함께 고치는 파일이라 총괄이 모아 넣는다.

## 5. 준비물과 장면

- 장면(R17-a2): 날짜를 나눠 시공하는 주문 · 공장이 둘인 주문 · AS 줄 · 재제작 줄 · 불량 · 취소된 품목 · 포장이 끝난 주문 · 보류 · 완료한 지 오래된 주문. 사람은 파트 계정 · 반장 · 관리자 · 읽기 전용 · 영어 계정 · 프리랜서다.
- 주소 목록: 주소 50개마다 되는 요청과 막히는 요청을 한 줄씩. 홈은 답 꼴 여덟을 다 넣는다.
- 시험: `tests/domains/test_production_*.py` 는 293개로 꽉 차 늘릴 수 없다(확인). 새 시험은 있는 파일에 더한다. 옛 길과 새 길을 고르는 도우미 `tests/support/production_paths.py` 하나를 두어 같은 시험을 두 번 돌린다. 도구 상자 `tests/support/production_*.py` 23개는 그대로 쓴다.
- 화면 크기: 태블릿(가로 · 펜) · PC(80% 배율) · 휴대폰. 포장과 재제작 조각은 시공 휴대폰 화면에서도 찍는다.
- 바깥으로 나가는 것은 시험 때 한 자리에서 막는다: 폰 푸시 대기열 · 실시간 알림 · 저장소 쓰기와 지우기 · 곁일 대기열. 고객에게 가는 알림톡 · 문자는 이 구역에 없다(찾아본 범위 안에서 확인).

## 6. 작업 목록

끝났다는 기준 줄임말. [옮김] `move_code.py <표> --write` 종료 0 · [같음] `same_code.py <표>`(스크립트는 `same_script.mjs`) 종료 0 · [깨끗] `clean_area.py <폴더>` 종료 0 · [앱] `import app` 이 `APP_OK` · [비교] `compare_area.py <스위치>` 종료 0 · [시험] `area_tests.py <스위치>` 종료 0 · [틀림] `wrong_copies.py` 가 다 잡음 · [빌드] `npm run build` · `npm run check` · [화면] `side_by_side.py` · `same_styles.py` 로 다른 곳 0 · [순간] `switch_moment.py` · `open_tabs.py` 종료 0 · [기능] `feature_seen.py` · `feature_match.py` 빈칸 0 · [속도] 옛것보다 느리지 않음. 자세한 것은 `docs/plans/areas/production-tasks.json` 에 있다.

| 번호 | 할 일 | 옛 줄(손봄) | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| a1 | 폴더 여덟 · 스위치 일곱 자리 · 구역 이름 줄 | - | [앱] · 빈 폴더가 [깨끗] | - | fixer · sonnet · medium |
| a2 | 장면 · 주소 목록 · 시험 목록 · 길 고르는 도우미 | - | 옛 코드끼리 [비교] 종료 0 | a1 | general · opus · high |
| a3 | 옛 코드가 바뀌면 빨개지는 검사에 표와 지문 올리기 | - | 일부러 한 글자 고치면 빨개진다 | a1 | fixer · sonnet · medium |
| r1 ~ r10 | 바닥 파이썬 108파일을 표 열 개로 옮긴다 | 19,580 | [옮김] [같음] | a1 | fixer · sonnet · medium × 10 |
| m1 · k1 · x1 · p1 | 자재 · 포장 · 재제작 · 부품 표시 파이썬 | 1,040 · 1,293 · 1,416 · 1,707 | [옮김] [같음] | a1 | fixer · sonnet · medium × 4 |
| s1 · s2 · f1 · f2 | 제작 단계 · 현장 화면 서버 파이썬 | 2,637 · 2,469 | [옮김] [같음] | a1 | fixer · sonnet · medium × 4 |
| r11 | 모아서 import 확인 · 읽을 때 도는 줄 12곳 | - | [앱] · 순환 없음 · 모두 [같음] | 위 18개 | general · opus · high |
| h1 | 바닥 읽는 쪽 긴 함수 9개 | (534) | [깨끗] [비교] [틀림] [속도] | r11 · a2 | general · opus · high |
| h2 | 바닥 쓰는 쪽 긴 함수 9개 + 모듈 값 둘 | (417) | [깨끗] [비교] [틀림] | r11 · a2 | general · fable · high |
| h3 | 제작 시작 · 다시 제작 · 취소 · 완료 취소 | (511) | [깨끗] [비교] [틀림] | s2 · r11 · a2 | general · fable · high |
| h4 | 바뀐 것 확인 · 공정 단계 · 불량 · 보류 · 물류 | (440) | [깨끗] [비교] [틀림] | s2 · r11 · a2 | general · opus · high |
| h5 | 포장 저장 266줄 · 공장 쪽 쓰기 95줄 | (361) | [깨끗] [비교] [틀림] | k1 · r11 · a2 | general · fable · high |
| h6 | 홈 주소 117줄 · 날짜 묶기 · 줄 만들기(함수 7개) | (507) | [깨끗] [비교] HTML 글자 그대로 | f1 · f2 · r11 · a2 | general · opus · high |
| h7 | 작은 덩이의 긴 함수 8개 | (337) | [깨끗] [비교] [틀림] | m1 · x1 · p1 · s1 · r11 | general · opus · high |
| h8 | 작업 시트 그리기 · 도면 판 만들기(함수 5개) | (266) | [깨끗] [비교] [속도] | r11 · a2 | general · opus · high |
| j1 | 자재 화면(템플릿 4 · 스크립트 7 · CSS 3) | 1,656 (60) | [같음] [빌드] [깨끗] [화면] | m1 · a2 | general · opus · high |
| j2 | 포장 창 조각 | 1,422 (195) | j1 과 같음 + 끼워 주는 남의 화면마다 [화면] | k1 · a2 | general · opus · high |
| j3 | 재제작 창 조각 | 1,319 (117) | j1 과 같음 + 끼워 주는 남의 화면마다 [화면] | x1 · a2 | general · opus · high |
| j4 | 도면 판 스크립트 ①(보기 · 받아 오기 · 실시간) | 1,896 (375) | [같음] [빌드] [깨끗] | a2 | general · opus · high |
| j5 | 도면 판 스크립트 ②(맡기 · 끝내기 · 검수 사진) | 1,231 (238) | [같음] [빌드] [깨끗] | a2 | general · opus · high |
| j6 | 홈 스크립트 13개 | 2,231 (579) | [같음] [빌드] [깨끗] | a2 | general · opus · high |
| j7 | 작업 시트 화면(sheet.html + 스크립트 8 + CSS 2) | 2,301 (320) | [같음] [빌드] [깨끗] [화면] | f1 · a2 | general · opus · high |
| j8 | 홈 템플릿 뼈대와 조각 29개 | 1,652 | [깨끗] [화면](태블릿 · PC · 휴대폰) | f1 · j4 · j5 · j6 | general · opus · high |
| j9 | 생산 CSS 9개를 500줄 아래로 나눠 옮긴다 | 2,733 | [깨끗] [화면](셈한 값이 같다) | a2 | general · opus · high |
| v1 ~ v7 | 스위치마다 켜도 되는지 견준다 | - | [비교] [시험] [순간] [기능] [틀림] [깨끗] [속도] | 그 덩이의 작업 모두 | reviewer · opus · high × 7 |
| z1 | 밤 자동 넘김 · 늦은 알람 · 권한 문 글자를 새 자리로 | 4파일 | 스위치 일곱이 운영에서 14일 지난 뒤 · 시험 둘 통과 · [앱] | v1 ~ v7 | general · opus · high |

화면 작업 나누기에 대해. 이 구역 화면에는 시안이 없다. 옛 화면이 시안이고, 글자 하나 다르지 않게 옮기는 일이다. 그래서 스크립트는 기능 묶음으로 나눠 여럿이 함께 하되, 홈 화면의 템플릿 뼈대와 싣는 차례는 한 일꾼(j8)이 쥔다. 작업 시트 화면도 한 일꾼(j7)이 쥔다.

### 차례

1. a1 → (a2 · a3 · 옮기기 18개를 함께) → r11.
2. 손보기는 덜 바뀌는 것부터: h7 → h5 → h2 → h3 · h4 → h1 → h8 → h6. 화면은 j1 · j2 · j3 · j9 → j4 · j5 · j6 → j7 → j8.
3. 자주 바뀌는 파일을 맡은 작업(h6 · h8 · j7 · j8)은 시작하기 바로 전에 표를 `--force` 로 다시 돌려 옛 코드와 맞춘다.
4. 견주기는 덩이가 끝나는 대로 v1 → v2 → v3 → v4 → v5 → v6 → v7.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 켜는 차례: 자재 → 포장 → 재제작 → 부품 표시 → 제작 단계 → 현장 화면 서버 → 현장 화면. 덜 쓰이고 저장이 적은 것부터다. 스위치마다 관리자만 → 모두로 넓힌다.
- 켜는 때: 공장이 쉬는 때. 01:30~02:30 · 05:31 · 07:30 은 피한다. 부품 표시와 현장 화면은 태블릿이 열려 있는 채로 바뀌니 [순간] 을 꼭 통과한 뒤에 켠다.
- 되돌리기: 스위치를 옛 코드로(3초 안에 퍼진다). 그 덩이만 돌아간다. 저장된 값의 꼴은 옛것과 같아 옛 코드가 그대로 읽는다.
- 스위치가 없는 것(z1)은 배포로만 되돌린다. 그래서 맨 마지막에, 스위치 일곱이 14일을 지난 뒤에 한다.
- 옛 파일은 지우지 않는다. 남의 구역이 옛 이름을 부르기 때문이다. 지우는 것은 마지막 창의 일이다.

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| 30초 받아 오기(아주 많이 불린다)가 느려지거나 답 글자가 달라진다 | h1 · h8 · v4 의 끝 기준에 쿼리 수와 답 견주기. 답의 칸 이름과 `server_time` 을 바꾸지 않는다 |
| 태블릿 13대가 켜진 채 스위치가 바뀐다 | [순간] 통과. 옛 스크립트가 새 서버를, 새 스크립트가 옛 서버를 불러도 되게 답 꼴을 같게 둔다. 옛 정적 주소는 14일 남긴다 |
| 저장 길을 나누다 차례가 바뀐다(잠금 · commit · 감사 · 알림) | 손본 함수마다 옛것과 같은 자료를 넣어 답 · 저장된 주문 문서 · 사건 줄 · 알림 줄을 견준다. [틀림] 으로 견주기가 실제로 잡는지 확인 |
| 같은 요청이 두 번 온다(펜이 두 번 눌림 · 다시 보내기) | 되풀이 요청 열쇠(`idempotency_key`)와 받음 기록을 그대로 둔다. a2 주소 목록에 같은 요청 두 번을 넣는다 |
| 돈: 재제작이 시공비에 닿는다(`installer-pay/remake-line` · 시공비 캐시) | 30일 동안 한 번도 안 쓰였지만 옮긴다. 금액 셈은 건드리지 않고(손볼 함수 아님) 캐시 비우는 때만 견준다 |
| 바깥으로 나간다(폰 푸시 · 실시간 · 저장소 지우기) | 바탕의 알림 문과 저장소 문 한 자리에서 막는다. 옛 코드와 새 코드가 한 요청에 알림을 두 번 보내지 않는지 [비교] 에서 알림 줄 수를 센다 |
| 다른 창이 옛 코드를 고친다(보름에 132커밋 · 하루 아홉쯤) | a3 검사. 그대로 옮긴 것은 표를 다시 돌리고, 손본 함수는 지문이 달라져 빨개진다. 뜨거운 파일은 맨 뒤 |
| 남의 화면에 낀 조각이 두 번 묶인다(옛 스크립트 + 새 스크립트) | 조각 템플릿에서 하나만 싣는다. 새 스크립트도 옛 "이미 묶었다" 표시를 세운다 |
| 영어 계정의 답 글이 달라진다 | `lang_reply` 고리는 blueprint 에 남아 새 주소 함수에도 돈다(확인). 장면에 영어 계정을 넣는다 |
| 밤 자동 넘김과 늦은 알람이 옛 코드를 돈다 | z1 전까지 옛 파일을 지우지도 고치지도 않는다. 두 벌인 동안 a3 검사가 어긋남을 잡는다 |
| 전역 `.btn` 규칙 · 글자 크기 셈 | `!important` 를 뗄 때 `same_styles.py` 로 셈한 값을 견준다. `calc(Npx * var(--foms-fs, 1))` 꼴을 그대로 둔다 |

### 다른 창과 부딪힐 파일 (12-10 뒤로 바뀐 횟수 · 확인)

`home_scripts.html` 35 · `home_styles.html` 27 · `sheet.html` 24 · `home_parts_overlays.html` 24 · `home.css` 13 · `production_sheet_view.py` 11 · `home_date_macros.html` 10 · `revisit_rows.py` 10 · `part_board.py` 10 · `parts-viewer.js` 9 · `home.py` 9 · `production_home_days.py` 9 · `remake.py` 7 · `orders.py` 6. 모두 뒤쪽 작업(j8 · j7 · j9 · h8 · h6)에 몰아 두었다. 12-18 뒤로도 78커밋이다. 생산 화면을 고치는 창 둘이 아직 일하고 있다.

### 먼저 해 볼 작은 시험

1. 같은 주소를 두 구역이 차례로 감싸기: `area_switch.install` 에 겹침 검사가 없어 될 것으로 읽었다(확인은 코드까지. 돌려 보지는 않았다). a1 에서 `production_floor` · `production_screen` 을 달고 넷(옛 · 서버만 새것 · 화면만 새것 · 둘 다)을 돌려 본다. 안 되면 `production_screen` 을 `production_floor` 의 둘째 단계로 합친다.
2. 함수 안 import 를 위로 올렸을 때 순환이 나는지: r1 표 하나를 사본에 써 보고 import 해 본다.
3. 표 하나(m1 · 자재)를 끝까지: 옮기기 → 손보기 → 견주기. 여기서 걸린 것을 지침서와 도구에 먼저 넣고 나머지를 돌린다.
4. 옛 함수 한 글자를 고쳤을 때 a3 검사가 어느 표 · 어느 함수인지 말해 주는지.

## 8. 옛 동작대로 옮기고 따로 보고할 것

- 30일 동안 한 번도 안 쓰인 주소 13개(자재 만들기 · 고치기 · 차례 · 올리기, 재제작 사진 · 결정 · 제작 · 시공비 줄, 제작 취소 · 물류 · 날짜별 완료, 부품 표시 basic, 검수 사진 지우기). 그대로 옮긴다. 지울지는 옮긴 뒤에 따로 여쭌다.
- 홈 화면에서 실패가 자주 있었다(30일). 까닭을 이 계획에서 보지 않았다(확인 못 함). 옮기기 전에 옛 코드에서 먼저 본다. 새 코드 탓으로 보이지 않게 기준을 재 둔다.
- 밤 자동 넘김은 임시 기능이다. z1 때 꺼져 있으면 옮기지 않는다.
- 넓은 except 가 삼키던 오류: 좁히되 답은 같게. 어떤 오류를 삼켰는지 작업 보고에 적는다.
- 두 벌이 되는 상수 110개 · 이름이 바뀌는 logger 10곳.

## 9. 정한 것

- 이미 깨끗한 코드는 도구로 그대로 옮기고 엉킨 함수 50개(스크립트 80개)만 새로 쓴다.
- 다른 창의 새 기능은 멈추지 않는다. 대신 옛 코드가 바뀌면 새 코드도 함께 고쳐야 통과하는 검사를 붙인다(a3).
- 폴더 여덟 · 스위치 일곱. 이름은 `clean_area.py` 가 옛 폴더로 세지 않는 것만 골랐다(확인: 여덟 다 "없는 구역" 종료 2).
- 펜 기록과 도면 수정 요청은 도면 구역이 가진다. 포장과 재제작은 생산이 가진다.
- 남이 부르는 옛 이름과 옛 파일은 마지막 창까지 그대로 둔다.
- 서버와 화면을 따로 켠다. 서버는 HTML 글자로, 화면은 나란히 찍은 그림과 셈한 CSS 값으로 견준다.

## 10. 사장님께 여쭐 것

지금 여쭐 것은 없다. 총괄이 정할 것은 셋이다.
1. 펜 · 도면 수정 요청 파일 23개가 19번 도면 계획에 들어 있는지, 포장 파일이 16번 출고 계획에서 빠졌는지(`docs/plans/areas/production-boundary.tsv`).
2. P-2 의 `foms/areas/production_home/` 을 따로 둘지 `production_base` 에 합칠지. 이 계획은 따로 두는 쪽이다.
3. 바탕에 필요한 것 넷(4절)을 누가 먼저 만들지.
켜기 바로 전에 여쭐 것(지금은 아님): 부품 표시와 현장 화면 스위치를 켜는 날과, 그날 공장 태블릿에서 직접 눌러 보실지.
