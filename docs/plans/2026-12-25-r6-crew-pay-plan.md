# 여섯째 구역 "수당 · 시공비"를 새 자리로 옮기는 계획

바탕 문서: `docs/plans/2026-12-22-clean-code-plan.md`(큰 계획) · `docs/guides/AREA_MOVE_GUIDE.md`(구역을 옮기는 지침서. 아래에서는 "지침서") · `docs/plans/2026-12-25-r4-board-search-plan.md`(넷째 구역. 이 글의 꼴을 여기서 땄다). 기능 목록은 `docs/plans/areas/crew-pay.md`, 옮길 표는 `tools/qa/moves/crew-pay/R6-*.json`, 경계는 `docs/plans/areas/crew-pay-boundary.tsv`, 바탕에 바라는 것은 `docs/plans/areas/crew-pay-needs.tsv`, 작업 목록은 `docs/plans/areas/crew-pay-tasks.json` 이다.
"확인"은 코드를 읽거나 명령을 돌려 본 것이고 "짐작"은 그렇지 않은 것이다.

## 0. 한눈에

1. 이 구역은 사람에게 주는 돈이다. 덩이가 둘이고 서로 부르지 않는다(확인). 시공 기사님 시공비는 `crew_pay`, 프리랜서 영업 수수료는 `commission` 으로 나눈다. 어림으로 받은 이름 `pay` 하나로는 둘을 따로 켜고 끌 수 없어서 쓰지 않았다.
2. 옛 코드는 대부분 이미 깨끗하다. 파이썬 이름 1,009개 12,079줄을 도구가 새 파일 80개로 글자 그대로 옮긴다(`crew_pay` 66개 · `commission` 14개). 표 아홉 개를 미리 보기로 돌려 모두 종료 0 이었고, 층을 거꾸로 부르는 곳도 0 이다(확인). 사람이 나눌 함수는 27개 1,195줄, 열에 하나다.
3. 화면 스크립트는 44개 8,078줄이다. 대부분 그대로 옮길 수 있고 사람이 볼 것은 함수 51개다(판정표). 스크립트 표는 넷째 구역처럼 그 작업을 맡은 일꾼이 만든다.
4. 두 탭(설치 시공비 · 영업 수수료)의 조각 · 스크립트 · CSS 는 정산 화면 주소가 싣는다(확인). 이 구역 스위치로는 가를 수 없다. 그래서 **서버 먼저, 화면 나중**으로 간다. 1단계는 주소 35개와 본인 화면 둘만 스위치로 가르고 탭 자산은 옛것 그대로 둔다. 2단계에서 탭을 옮기고 정산의 두 템플릿에서 하나만 싣는다.
5. 프리랜서와 주문을 잇는 코드(연결 표 · 세션 고리 · 프리랜서 설정)와 메뉴가 부르는 전역 함수는 이 구역 것이 아니다. 공용 틀로 넘긴다(1절).
6. 작업은 20개다. 준비 셋 → 틀과 통째 옮기기 하나 → 서버 손보기 일곱(함께) → 화면 여섯 → 견주기와 검토 셋.
7. 가장 큰 위험은 셋이다. 돈 셈을 나누다 원 단위가 어긋나는 것, 남의 금액이 보이는 것, 탭 화면이 정산 화면에 얹혀 있는 데다 시공비 쪽 옛 코드가 지금도 날마다 바뀐다는 것(7절).
8. 운영에서 켜는 것은 1월 마감(10일쯤)이 끝난 뒤를 권한다(10절).

## 1. 구역 경계

### 넣는 것

"얼마나 쓰나"는 운영 접속 기록 30일치에서 사람이 부른 것만 본 것이다(확인).

| 스위치 | 주소 | 얼마나 쓰나 |
|---|---|---|
| `crew_pay` | `GET /api/installer-pay/month` · `inquiries` · `settings` · `issues` | 앞의 둘은 자주, 뒤의 둘은 가끔 |
| | `POST entries` · `ticks` · `manual-lines`, 끄기(`…/void`) 셋 | `entries` · `ticks` 는 가끔, 나머지는 드물게 |
| | `PUT settings` · `checks`, `freight-preview`, `distances/refresh` · `manual`, `export` | 드물게 |
| | `year` · `closings/preview` · `POST closings` · `closings/<달>/reopen` · `statements/<id>/paid` · `paid/undo` · `GET · POST my/inquiries` · `PUT inquiries/<id>` | **모두 한 번도 안 쓰임** |
| | `GET /erp/my-installer-pay`(기사님 본인 화면) | 가끔(실패도 드물게) |
| `commission` | `GET /api/sales-commission/rows` · `closings` · `freelancers` · `closings/preview` | 앞의 셋은 가끔, `closings/preview` 는 드물게 |
| | `PUT inputs/<id>`, `POST closings`, `export.csv` | `PUT inputs/<id>` 는 가끔, 나머지는 드물게 |
| | `closings/<id>/paid` · `DELETE closings/<id>` | **모두 한 번도 안 쓰임** |
| | `GET /erp/my-commission`(프리랜서 본인 화면) | 가끔(실패도 드물게) |

한 번도 안 쓰인 주소 11개는 마감 · 돈 드림 · 마감 풀기 · 기사님 문의다. 한 달에 한두 번 쓰거나 아직 안 연 기능이라 이 기록만으로 안 쓴다고 할 수 없다. 모두 그대로 옮긴다.
이름은 정산 폴더지만 이 구역 것인 파일(확인): 탭 조각 넷(`templates/cs/partials/settlement_commission_body.html` · `settlement_installer_pay_body.html` · `…_dialogs.html` · `…_settings.html`), `static/js/settlement/installer-pay-*.js` 34개 · `commission*.js` 8개, `static/css/settlement/settlement-installer-pay*.css` 7개 · `settlement-commission.css`. 알림 폴더의 `installer_pay_inquiry_notice.py` 도 시공비 문의 알림이라 들여온다.

### 빼는 것

| 무엇 | 어디로 | 까닭(모두 확인) |
|---|---|---|
| `foms/services/sales_commission/links.py` · `link_hook.py` · `names.py` | 공용 틀 | 주문과 프리랜서를 잇는 표를 맞춘다. 모든 주문 저장이 지나는 세션 고리이고 워커에서도 돈다. 수수료 셈은 이 표를 읽지 않는다 |
| `foms/services/sales_commission/settings.py` | 공용 틀 | 누가 프리랜서인지와 요율. 쓰기는 관리자 화면, 읽기는 로그인 권한 · 주문 · 알림 · 워커 열한 곳. 수수료 구역은 옛 자리에서 읽기만 부른다 |
| `foms/web/sales_commission.py` 의 `is_sales_freelancer` · `sales_freelancer_orderer_names`, `foms/web/installer_pay.py` 의 `is_linked_installer` | 공용 틀 | 모든 화면의 메뉴 · 서랍이 부르는 템플릿 전역 함수 |
| `foms/services/installer_pay/workbook_writer.py` | 공용 틀 | 엑셀 쓰기 도구. 출고도 쓴다 |
| `tools/cron/installer_pay_distances.py` | 밤 작업(그대로) | 스위치 밖. 지우는 창에서 새 service 를 부르게 바꾼다 |
| 프리랜서 설정을 쓰는 화면(`foms/api/admin/sales_freelancers.py`) | 관리자 구역 | 이 구역 주소가 아니다 |

`settings.py` 를 수수료 구역이 갖는 길도 따져 봤다. 그러면 로그인 권한 · 주문 · 알림이 모두 이 구역을 불러야 하고, 만드는 동안 사본 둘이 어긋날 수 있어 버렸다. 전체는 `docs/plans/areas/crew-pay-boundary.tsv` 에 있다.

### 남이 빌려 쓰는 이름 (만드는 동안은 옛 자리를 그대로 부른다)

| 빌려 쓰는 곳 | 이름 | 지우는 창에서 |
|---|---|---|
| 시공(`foms/web/construction/dashboard.py` · `foms/services/construction/undo.py`) | `home_card.home_pay_card` · `statements.is_month_closed` | `foms.areas.crew_pay.service` 를 부르게 |
| 생산(`foms/api/remake.py`) | `live_cache.drop` | 같다 |
| 정산(옛 · 새 차감 저장) | `deduction_notify.notify_freelancer_deduction` · `calc.COMPLETED_STAGES` | `foms.areas.commission.service` 를 부르게 |
| 밤 작업 · 준비물 | `distance.run_nightly` · `settings.load_settings` · `month_view` | 같다 |

## 2. 한 덩이냐 여럿이냐 — 둘로 나눈다

- 두 덩이는 서로 import 가 없고 쓰는 사람도 다르다(기사님과 회계 / 프리랜서와 회계). 요즘 2주 동안 시공비 쪽 파일은 커밋 40번에 걸렸고 수수료 쪽은 0번이다(확인). 조용한 쪽을 먼저 켜고, 바쁜 쪽은 따로 되돌릴 수 있어야 한다.
- 이름: `crew_pay` · `commission`. `clean_area.py` 에 돌리니 둘 다 "없는 구역"이라 답했고 `templates/` · `static/js/` · `static/css/` · `frontend/` · `foms/areas/` · `foms/services/` 어디에도 같은 이름의 폴더가 없다(확인). `installer_pay` · `sales_commission` 은 옛 폴더가 있어 쓸 수 없다.
- 스위치는 둘이다. `crew_pay` 와 `commission` 이 저마다 주소 · 본인 화면 · 정산 화면 안의 탭까지 함께 가른다. 처음에는 탭만 가르는 스위치 둘을 더 두려 했으나 받아들여지지 않았다(스위치 하나 = 폴더 하나). 그래서 탭 화면을 다 만들어 함께 견준 뒤에만 스위치를 켠다. 서버만 먼저 켜 두면 탭을 올리는 배포 순간에 운영 화면이 바뀌기 때문이다.

## 3. 옛 파일 → 새 파일

옮기는 법: R6-c0 이 구역 표 둘(`tools/qa/moves/crew-pay/R6-crew_pay.json` · `R6-commission.json`)로 한 번에 옮긴다. 작업마다 따로 옮기면 남의 작업이 옮길 이름을 옛 자리에서 부르게 되어 import 를 다시 손봐야 한다(도구 머리글에 적힌 동작). 작업별 표 일곱 개는 "이 작업이 맡은 새 파일"을 가르는 데 쓴다. 그 뒤로는 아래 "손볼 것"만 사람이 고친다. 나누는 자리는 함수를 읽은 일꾼이 굳힌다(아래 한 줄은 짐작이 섞여 있다).
파일 이름은 옛 이름을 그대로 쓴다. 층은 이렇게 둔다: 주소는 `routes/`, 셈은 `service/`, 줄의 꼴과 종류 이름은 `schemas/`, 통째로 DB 읽기인 작은 함수는 `queries/`.

### 3-1. 시공비 `crew_pay` (새 파일 66개 · 이름 813개 9,640줄)

| 작업 | 옛 파일 → 새 자리 | 손볼 것 |
|---|---|---|
| R6-c1 줄 셈 | `line_types.py` → `schemas/`, `names · classify · freight · freight_region · item_picks · sized · as_cases · order_input · remake_lines · pending · lines · entry_inputs · manual_lines` → `service/` | `lines._Builder`(292줄 클래스)의 `add_item` 77줄 → 날짜 고르기 · 시공자 정하기 · 이름마다 확인 사유 · 자수 0 인 줄 · 몫 나눠 줄 세우기. `add_line` 58줄 → 분류 찾기 · 자동 금액 · 고침 적용 · 줄 만들기. `add_as` 36줄 → 자동 줄 · 확정 줄 묶기 · 맞추기. `sized_price` 39줄 → 품목 종류마다 함수 하나. `region_table` 16줄. `lines.py` 는 옮기면 500줄을 넘는다 — AS 줄 세우기를 다른 파일로 뗀다 |
| R6-c2 날 · 달 셈 | `days · adjust · advances · as_duty · statements · issues · month_extras · month_view · live_cache · year_view · worker_phones` → `service/`, 읽기 여섯 → `queries/month.py` · `year.py` · `entries.py` · `people.py`, 종류 이름 셋 → `schemas/month_kinds.py` | `compute_days` 73줄 → 날 묶음 만들기 · 묶음마다 채움과 운임 · 주인 없는 고침 가리기. `person_totals` 58줄 → 줄 더하기 · 정한 금액 · 날 값 · 조정 · 세금. `month_view` 58줄. `live_cache.month` 23줄(잠금을 바탕 도구로). `_issued` · `_tax_types` · `_missing_entry_ids` |
| R6-c3 입력 · 마감 | `entries · entry_guards · advance_guards · co_install · line_ticks · line_tick_view · manual_entries · closing` → `service/`, 읽기 둘 → `queries/overrides.py` · `statement_rows.py` | 길거나 갈래 많은 함수는 없다. 잠그는 차례와 flush 차례는 한 글자도 바꾸지 않는다(7절) |
| R6-c4 설정 · 거리 · 문의 · 폰 화면 | `settings · settings_phone · distance · export · inquiries · inquiry_lines · phone_view · phone_view_lines · home_card` → `service/`, 문의 알림 → `service/inquiry_notice.py`, 계정에 붙은 기사님 찾기 → `service/linked.py`, 읽기 셋 → `queries/settings.py` · `users.py`, `schemas/settings_key.py` | `measure_target` 64줄 → 주소 확인 · 좌표 · 길 찾기 · 결과 적기. `run_nightly` 51줄. `phone_view.build` 56줄. `build_days` 49줄 · `_day_lines` 35줄. `_clean_workers` 48줄. `clean_line_ref` 29줄. `worker_account_choices` 11줄. 설정 줄을 직접 읽는 네 곳과 `linked.py` 의 요청 기억은 바탕 도구로 바꾼다 |
| R6-c5 주소 | `foms/api/installer_pay/*.py` 열 개 → `routes/`(이름에서 `_api` 를 뗀다), 본인 화면 주소 → `routes/my_page.py`, 옛 명세서 글 셈 → `service/statement_words.py` | `api_refresh_distances` 63줄 → 몸 확인 · 대상 고르기 · 재기 · 답. `_notify` 15줄(글자 이름으로 부르던 것을 바로 부르게. 알림이 실패해도 저장은 남는 것은 그대로). `_statement_view` 51줄 · `_day_view` 36줄 |

본인 명세를 읽는 `phone_view.my_months` · `my_statement` 는 **일부러 나누지 않는다.** 로그인한 사람 것만 거르는 조건이 이 두 함수 안에 있다. 글자 그대로 옮겨 도구가 "같음"이라 답하는 상태로 둔다.

### 3-2. 영업 수수료 `commission` (새 파일 14개 · 이름 196개 2,439줄)

| 작업 | 옛 파일 → 새 자리 | 손볼 것 |
|---|---|---|
| R6-m1 셈 | `calc · read_model · adjust · statement_detail` → `service/`, 읽기 넷 → `queries/rows.py`, 이름 둘 → `schemas/rows.py` | `commission_rows` 72줄 → 대상 주문 읽기 · 줄 만들기 · 이름이 비슷해 빠진 주문 · 합계 |
| R6-m2 마감 · 주소 | `closing · export · deduction_notify` → `service/`, `foms/api/sales_commission.py` → `routes/api.py`, 본인 화면 → `routes/page.py` · `service/my_page.py`, 읽기 둘 → `queries/closings.py` · `orders.py` | `api_save_input` 53줄 → 몸 확인 · 주문 찾기와 판 번호 · 저장 · 답. `my_commission` 84줄 → 달과 기준 정하기 · 마감한 달 · 마감 전 달 · 머리글 |

### 3-3. 화면 (2단계)

| 작업 | 옛 파일 | 새 자리 |
|---|---|---|
| R6-c6 · c7 설치 시공비 탭 | 조각 셋 184줄 · 스크립트 34개 6,246줄 · CSS 7개 1,021줄 | `templates/crew_pay/tab*.html` · `frontend/crew_pay/` |
| R6-c8 내 시공비 | `templates/installer_pay/` 다섯 233줄 · `my-statement.js` 222줄 · `my-statement.css` 148줄 | `templates/crew_pay/my*.html` · `frontend/crew_pay/my/` |
| R6-m3 영업 수수료 탭 | 조각 168줄 · 스크립트 8개 1,573줄 · CSS 211줄 | `templates/commission/tab.html` · `frontend/commission/` |
| R6-m4 내 수수료 | `my_commission.html` 125줄 · `my-commission-drawings.js` 37줄 · CSS 63줄 | `templates/commission/my.html` · `frontend/commission/my/` |

탭 스크립트는 전역 이름 하나(`window.FomsSettleInstallerPay` · `FomsSettleCommission`)에 함수를 달아 서로 부른다(확인). 새 규칙은 `window.x =` 를 막으니 `move_script.mjs` 의 `파일:FomsX.이름 as 새이름` 꼴로 옮겨 import 로 잇는다. 이름 없는 큰 함수 넷(`installer-pay-charts.js` 279줄 · `-core.js` 273줄 · `-detail-cells.js` 289줄 · `-rows.js` 289줄)은 사람이 푼다. 탭 조각 넷과 폰 화면 조각 넷에는 `<script>` · `style=` · `on…=` 이 하나도 없다(확인). 본인 화면 둘은 `<script>` 를 한 줄씩 싣는다.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

- 옛 자리에서 그대로 부르는 것: 프리랜서 설정(`foms.services.sales_commission.settings`) · 정산의 차감과 매출 줄(`foms.services.settlement_deductions` · `settlement_source`) · 엑셀 쓰기(`workbook_writer`) · 주소를 좌표로 바꾸는 도구 · 알림과 푸시. `clean_area.py` 는 `foms.services.*` 를 부르는 것을 막지 않는다(정산 구역이 이미 그렇게 한다. 확인).
- `clean_area.py` 가 막는 것 가운데 이 구역에 걸리는 것(확인): service 에서 flask 를 부르는 곳, `models.SystemSetting` 을 직접 읽는 네 곳, `threading`(`live_cache`), 함수 50줄 · 복잡도 10 · 파일 500줄. service 의 `db.query` 는 막지 않는다(완료 구역이 그렇게 통과했다). 그래서 판정표의 "DB 층으로" 93개는 꼭 해야 하는 일이 아니다. 작은 읽기 17개만 표에서 바로 `queries/` 로 보냈고, 셈과 저장이 섞인 것은 그대로 둔다. 돈과 잠금이 걸린 함수를 보기 좋으라고 쪼개지 않는다.
- 바탕에 바라는 것은 `docs/plans/areas/crew-pay-needs.tsv` 열세 줄이다. 급한 차례: 템플릿에서 스위치를 묻는 도우미(넷째 구역 R4-c0 것) · 설정 줄을 잠그고 쓰기 · 프로세스 안 잠깐 기억 · 요청 한 번 기억 · 옛 코드가 바뀌면 빨개지는 검사. 바탕이 늦으면 그 줄은 옛 방식 그대로 두고 `clean_area.py` 에 걸리는 채로 둔다(스위치는 켜지 않는다).

## 5. 준비물과 장면 (가장 먼저 만든다)

- 시공비 준비물은 이미 있다(`tools/qa/fixtures/installer_pay.py`. 지난달과 이번 달, 지어낸 기사님 15명, 로그인 셋, 문의 둘. 확인). 다만 옛 `month_view` 모듈의 함수 둘을 바꿔치기해서 돈다. 새 모듈에도 같은 바꿔치기가 걸리게 손봐야 새 코드를 견줄 수 있다. 수수료 화면 준비물은 없다. 새로 만든다.
- 사람: 관리자 · 회계 · 기사님 둘(서로의 것을 못 보는지) · 계정이 안 붙은 시공팀 직원 · 프리랜서 둘 · 프리랜서가 아닌 영업 직원 · 협력사 계정.
- 시공비 장면: 마감한 달과 마감 전 달, 자수 0 인 줄, 시공자가 빈 줄, 분류 못 찾은 품목, 크기로 값이 정해지는 품목 넷, 재시공 절반, AS 방문(자동 · 확정 · 방문 없이 끝남), 함께 시공, 가불, 조정이 다음 달로 넘어간 것, 세금 세 가지, 운임(거리 · 지역 · 직접 넣기 · 못 잼), 하루 최소 자수 채움, 확인 끝 → 마감 → 돈 드림 → 되돌리기 → 마감 풀기, 두 번 누르기, 화면이 낡았을 때(409), 폰 화면을 막아 둔 설정.
- 수수료 장면: 완료 기준과 실측 기준, 원가를 기다리는 줄, 요율이 달 중간에 바뀐 프리랜서, 차감이 있는 주문, 마감 → 지급 완료 → 취소(가장 최근 것부터), 마감 뒤 금액이 바뀌어 조정 줄이 생긴 것, 회계가 대신 보는 화면, CSV.
- 바깥으로 나가는 것은 준비물 서버의 `--egress-log` 에 0줄이어야 한다(길 찾기 · 푸시).

## 6. 작업 목록 (모두 20개)

끝났다는 기준의 줄임말: [앱] `python -c "import app; print(\"APP_OK\")"` · [깨끗] `python -X utf8 tools/qa/clean_area.py <구역>` 종료 0 · [옮김] `python -X utf8 tools/qa/same_code.py tools/qa/moves/crew-pay/R6-<구역>.json` 에서 "다름"이 3절의 손볼 것뿐(스크립트는 `same_script.mjs`) · [돈] R6-a3 의 견주기 시험 초록(옛 함수와 새 함수에 같은 준비물을 넣은 답이 글자 그대로 같다) · [시험] `python -X utf8 tools/qa/area_tests.py <구역>` 옛 코드로 한 번 · 새 코드로 한 번 초록 · [틀림] 코드를 일부러 틀리게 고쳐 시험이 빨개지는 것을 본 뒤 되돌림(본인 거르기 · 권한 · 금액 반올림 · 잠그는 차례 차례로) · [빌드] `npm run build` 와 `npm test` · [비교] `python -X utf8 tools/qa/compare_area.py <구역> <사본 폴더> all` 에서 갈래마다 다른 것 0 · [화면] `python -X utf8 tools/qa/side_by_side.py <구역> <그림 폴더>` 종료 0.
새 코드 작업은 모두 [앱] · [깨끗] · [옮김] · [돈] 을 함께 채운다. 옛 결함은 고치지 않고 8절에 더한다. 일꾼마다 `git clone --shared` 사본을 따로 쓴다. 한 화면은 한 일꾼이 맡는다.

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R6-a1 | 시공비 준비물 손보기 · 주소 목록(읽기 · 쓰기) · 견줄 표 · 눌러 볼 장면 | `tools/qa/fixtures/installer_pay.py` · `profiles/crew_pay.py` · `urls/crew_pay_*.txt` · `test_lists/crew_pay.txt` · `behave/crew_pay*.py` | 옛 대 옛 [비교] · [화면] 0. 5절 장면마다 주소가 하나는 있다. 바깥으로 나간 것 0 | - | fixer(Opus) high |
| R6-a2 | 수수료 준비물 새로 · 주소 목록 · 견줄 표 · 장면 | `tools/qa/fixtures/commission.py` · `profiles/commission.py` · `urls/commission_*.txt` · `test_lists/commission.txt` · `behave/commission*.py` | 같다 | - | fixer(Opus) high |
| R6-c0 | 빈 틀 둘과 스위치 넷 · 구역 표 둘로 통째 옮기기 · 옛 코드가 바뀌면 빨개지는 검사에 표 올리기 | `foms/areas/crew_pay/` · `foms/areas/commission/` · `foms/platform/new_areas.py` · `tools/qa/moves/crew-pay/R6-*.json` · `docs/plans/areas/crew-pay.md`(기능 목록. 두 구역이 함께 쓴다) | [앱] · `same_code.py` 가 모두 "같음"이거나 "표대로만 다름" · 아무것도 나누지 않은 채 스위치를 켜 [비교] 0 · `clean_area.py` 에 걸린 목록을 3절과 맞춰 본다 | a1 · a2 · 바탕 | fixer(Opus) high |
| R6-a3 | 돈 견주기 시험과 남의 것 못 보는 시험 | `tests/domains/test_crew_pay_money_same.py` · `test_crew_pay_only_mine.py` · `test_commission_money_same.py` · `test_commission_only_mine.py` | 새 코드를 하나 틀리게 고칠 때마다 빨개진다([틀림] 열 가지 넘게) | c0 | fixer(Opus) high |
| R6-c1 ~ c5 | 시공비 서버 손보기(3-1 의 다섯 줄. 작업마다 제 표의 새 파일만 고친다) | `tools/qa/moves/crew-pay/R6-c1.json` ~ `R6-c5.json` 에 적힌 새 파일 | [깨끗] 에서 제 파일이 걸리지 않음 · [옮김] · [돈] · [시험]. c5 는 [비교] 0 까지 | a3 | fixer(Opus) high. c1 · c2 는 xhigh |
| R6-m1 · m2 | 수수료 서버 손보기(3-2) | `tools/qa/moves/crew-pay/R6-m1.json` · `R6-m2.json` 에 적힌 새 파일 | 같다. m2 는 [비교] 0 까지 | a3 | fixer(Opus) high |
| R6-z1 | 1단계 전체 견주기: 지침서 3절 6번의 여섯 가지 · `feature_match.py` 종료 0 · 스위치를 넘기는 순간과 열린 탭 · 옛 스크립트가 새 주소와 그대로 도는지 | 고치지 않는다(보고만) | 다른 것 0 | c1 ~ c5 · m1 · m2 | reviewer(Opus) high |
| R6-z2 | 돈 · 저장 · 권한 한 번 더 보기(마감과 잠금, 본인 거르기, 반올림) | 고치지 않는다 | 찾은 것을 모두 적어 넘긴다 | z1 | reviewer(Fable) xhigh |
| R6-x1 | 정산의 두 템플릿에서 탭 자산을 옛것 · 새것 가운데 하나만 싣기 · 묶음 엔트리 | `templates/settlement/body.html` · `templates/cs/partials/settlement_dashboard_body.html` · `vite.config.mjs` | 스위치 네 가지 짝마다 화면이 뜨고 자산이 한 벌만 실린다 | c0 · 정산 창과 약속 | fixer(Sonnet) medium |
| R6-m3 | 영업 수수료 탭 화면 | 3-3 | [옮김] · [빌드] · [화면] 0. 옛 탭과 새 탭이 같은 주소 답으로 같은 화면을 그린다 | m2 · x1 | fixer(Sonnet) high |
| R6-m4 | 내 수수료 화면 | 3-3 | [빌드] · [화면] 0(PC · 휴대폰) | m2 | fixer(Sonnet) medium |
| R6-c6 · c7 | 설치 시공비 탭 화면. c6 은 틀 · 표 · 내역 창, c7 은 넣는 창 · 마감 · 설정. **같은 일꾼이 잇달아 맡는다** | 3-3 | [옮김] · [빌드] · [화면] 0 | c5 · x1 | fixer(Opus) high |
| R6-c8 | 내 시공비 화면(휴대폰). `routes/my_page.py` 는 c5 뒤에 템플릿 이름 한 줄만 고친다(m4 의 `routes/page.py` 도 같다) | 3-3 | [빌드] · [화면] 0(휴대폰). 문의 넣기와 문의한 줄로 내려가기가 된다 | c5 | fixer(Sonnet) high |
| R6-z3 | 2단계 전체 견주기 | 고치지 않는다 | 다른 것 0 | 화면 작업 | reviewer(Opus) high |

### 차례

1. R6-a1 · R6-a2 를 함께. 바탕(4절)이 오르면 R6-c0.
2. R6-a3 → R6-c1 ~ c5 · R6-m1 · m2 를 함께(일꾼 일곱).
3. 수수료가 먼저 끝난다(짐작). R6-z1 을 구역마다 따로 돌려 끝난 쪽부터 스테이징에서 켠다.
4. R6-x1 뒤에 화면 작업 다섯(일꾼 넷: 시공비 탭은 한 사람).

### 옛 코드가 바뀔 때

시공비 쪽은 2주에 커밋 40번이다. 가장 자주 바뀐 파일은 `installer-pay-detail-cells.js` 15번 · `month_view.py` 12번 · `line_types.py` · `settlement-installer-pay-panel.css` 10번씩이다(확인). 다른 창의 일은 멈추지 않는다. 대신 R6-c0 이 표를 검사에 올린 뒤로는 옛 함수가 바뀌면 `same_code.py` 가 "다름"을 내고 검사가 빨개진다. 고친 창이 새 자리에도 같은 고침을 넣어야 초록이 된다. 도구가 그대로 옮긴 함수는 같은 글자를 한 번 더 넣으면 되고, 사람이 나눈 27개는 [돈] 시험이 지킨다. 화면 스크립트는 `same_script.mjs` 로 같은 검사를 붙인다.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 차례: `commission` → `crew_pay`. 저마다 서버와 탭 화면이 모두 끝난 뒤에 스테이징 "모두" → 운영 "관리자만" → 운영 "모두" 로 넘긴다. 단계마다 사장님 승인을 받는다(지침서).
- 때: 정산 마감이 1월 10일쯤이고 시공비 · 수수료 마감과 돈 드림도 그 무렵 한 달에 한 번 쓰인다. 운영 스위치는 **1월 마감이 끝난 뒤**에 넘긴다. 정산 구역 스위치를 넘기는 날과도 겹치지 않게 한다(하루에 스위치 하나). 01:30~02:30 · 05:31 · 07:30 에는 올리지 않는다.
- 되돌리기: 스위치를 `old` 로(3초 안, 배포 없음). 저장하는 표와 값의 꼴이 같아서 되돌릴 때 고칠 자료가 없다. 밤 거리 재기와 프리랜서 연결 고리는 스위치 밖이라 이번에 바꾸지 않는다.
- 운영 "관리자만" 단계에서는 관리자는 새 코드, 회계 담당은 옛 코드로 같은 달을 본다. 옛 코드와 새 코드가 저마다 5분짜리 기억을 따로 가지므로, 새 코드가 저장한 뒤에는 옛 기억도 함께 지운다(7절).

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| **돈 셈을 나누다 원 단위가 어긋난다.** `compute_days` · `person_totals` · `_Builder` · `sized_price` · `commission_rows` 와 세금 셈 | 나누기 전에 [돈] 시험부터 만든다(R6-a3). 한 달 전체 결과 · 사람마다 합계 · 마감 사본에 굳는 값 · 엑셀과 CSV 를 옛 함수와 글자 그대로 견준다. 반올림과 세금 경계 값을 [틀림] 으로 찔러 본다. 검토는 Opus 뒤에 Fable 한 번 더(R6-z2) |
| **남의 금액이 보인다.** 내 시공비(`my_months` · `my_statement`) · 내 수수료(`_target_user_id` · `_month_for_order` · `order_details`) · 기사님 문의(`_my_user` · `assert_my_line` · `list_mine`) · 회계 전용 주소의 협력사 계정 거절 | 거르는 함수는 나누지 않고 글자 그대로 옮긴다. 사람 둘 이상인 준비물로 서로의 주소를 불러 403 · 404 · 빈 답인지 본다(`test_*_only_mine.py`). 거르는 조건을 하나씩 지워 시험이 빨개지는지 본다. 남의 명세를 대신 여는 길은 지금도 수수료의 회계 · 관리자뿐이다(확인). 새 길을 만들지 않는다 |
| 마감 · 잠금 · 저장 차례가 바뀐다. 설정 줄을 먼저 잠그고 명세 줄을 잠근다. 앞 줄을 비운 뒤 flush 해야 같은 자리의 새 줄이 유일 색인에 안 걸린다 | R6-c3 은 긴 함수가 없으니 차례를 건드릴 까닭이 없다. 읽기만 떼는 일도 하지 않는다. 동시에 두 번 누르기 · 낡은 화면(409) · 마감한 달에 넣기를 쓰기 주소 목록에 넣는다 |
| 옛 코드와 새 코드가 함께 도는 동안 5분 기억(`live_cache`)이 두 벌이다 | 새 `drop` 이 옛 `drop` 도 함께 부른다(한 줄. 지우는 창에서 뺀다). 반대쪽은 길어야 5분이고, 프로세스가 여럿이면 지금도 생기는 일이다(운영 web 프로세스 수는 확인하지 못했다) |
| 탭 화면이 정산 화면에 얹혀 있다 | 1단계에서는 탭을 건드리지 않는다. 옛 스크립트가 새 주소의 답으로 그대로 도는지를 [비교] 로 본다. 2단계는 탭 스위치로 따로 켠다 |
| 바깥으로 나간다: 카카오 길 찾기(`distances/refresh` · 밤 작업) · 푸시(문의 알림 · 차감 알림) | 시험과 준비물 서버에서는 `docs/plans/areas/crew-pay-needs.tsv` 의 길 찾기 문과 알림 문 두 곳을 막는다. `--egress-log` 0줄을 끝 기준에 넣었다 |
| 느려진다. `GET /api/installer-pay/month` 는 자주 불린다 | 기억이 빈 때와 찬 때를 따로 재어 옛것보다 10% 넘게 느리면 다름으로 본다(넷째 구역의 [속도] 문턱을 따른다) |
| 다른 창과 같은 파일을 고친다: `new_areas.py` · `vite.config.mjs` · 정산의 두 템플릿 | R6-c0 과 R6-x1 만 고친다. x1 은 정산 창과 날을 맞춘다 |
| 견주는 도구(`compare_area.py`)가 폴더를 공개 저장소의 임시 가지에 올린다 | 준비물과 시험에는 지어낸 이름만 쓴다. 올리기 전에 한 번 더 훑는다 |

### 되돌렸을 때 옛 코드도 읽어야 하는 것 (꼴을 바꾸지 않는다)

- `system_settings` 의 시공비 설정 줄과 프리랜서 설정 줄: 값의 꼴과 version.
- `installer_pay_statements` 의 `lines` · `paid_log` · `reopen_log` · `checked_fingerprint`, `installer_pay_entries` 의 `kind` 와 `snapshot`, `installer_pay_distances` 의 `status`, `sales_commission_closings` 의 `lines`.
- 보안 기록의 `action` 글자(`INSTALLER_PAY_…` 열 가지쯤 · `SALES_COMMISSION_CLOSED` · `PAID` · `CLOSING_CANCELLED`)와 알림 종류 이름.
- 프로세스 안 기억 둘(한 달 셈 5분 · 계정에 붙은 기사님 60초). 캐시 서버에 두는 이름은 없다(확인).

### 먼저 해 볼 작은 시험 셋

1. 사본에서 `R6-commission.json` 을 `--write` 로 옮기고 스위치만 켜서 수수료 주소 아홉 개의 답이 글자 그대로 같은지 본다. 같으면 1단계의 안전 그물이 선 것이다(30분).
2. 같은 사본에서 `clean_area.py commission` 을 돌려 걸리는 줄이 3절 · 4절과 같은지 본다. 더 걸리면 손볼 것에 더한다.
3. (끝) 폴더 없는 스위치 이름은 쓰지 않기로 했다. 탭도 서버와 같은 스위치로 가른다(2절).

## 8. 옛 동작대로 옮기고 따로 보고할 것

- 30일 동안 한 번도 안 쓰인 주소 11개를 그대로 옮긴다(1절).
- 내 수수료 화면과 내 시공비 화면에는 실패 답이 드물게 섞여 있었다(확인). 까닭은 모른다. 새 코드도 같은 때 같은 답을 내는지만 맞춘다.
- `foms/web/installer_pay.py` 의 옛 명세서 글 셈(`_statement_view` 등 스무 개쯤)은 지금 화면이 쓰지 않고 재시공 시험 하나만 부른다고 주석에 적혀 있다. 앱이 부르지 않아 새 코드에는 만들지 않았다. 재시공 시험은 옛 파일의 것을 부르니, 옛 파일을 지울 때 그 시험도 함께 손본다.
- 정산 화면 템플릿이 다른 구역의 탭 조각을 include 한다. 2단계 뒤에도 그렇다(조각의 자리만 바뀐다).
- service 안에서 저장을 끝내는 곳(`distance.measure_now` 는 주소 하나마다, 차감 알림은 알림을 만든 뒤)과 넓게 잡는 except 는 그대로 둔다. 알림이 실패해도 돈 저장은 남아야 하기 때문이다.
- 문의 알림 함수는 글자 이름으로 불리고, 시험 두 파일의 세 곳이 그 글자 경로를 바꿔치기한다(미리 보기가 알려 준 "옛 자리를 글자로 적은 곳" 넷 가운데 셋). 옮길 때 시험의 글자도 함께 본다.
- 일하다 옛 결함을 찾으면 고치지 않고 여기에 더한다.
- 찾은 것:
  - 시공비 설정 저장에서 `phone_level` 에 모르는 값을 보내도 받아 주고, 빠진 칸은 처음 값으로 바뀐다.
  - 달 조회의 `day` 에 없는 날짜를 넣어도 조용히 무시한다.
  - 줄을 넣을 때 거절하는 글의 조사가 틀린다("분류을", "자수을", "시공비은", "단가을").
  - 문의의 금액이나 주문 번호가 아주 큰 수면 500 이 난다. 폰 화면 주소의 `ask` 에 위 첨자 숫자를 넣어도 그렇다.
  - `api_manual_order` 는 DB 오류를 따로 받지 않는다.
  - 명세서 글을 만드는 `_statement_view` · `_day_view` 는 시험만 부른다.
  - 폰 문의: 보내는 동안 창을 닫으면 접수가 되어도 '문의함' 표시가 서지 않고, 실패한 글은 닫힌 창에 남는다. 그 사이 다른 줄을 열면 늦게 온 답이 새로 연 줄에 상자를 세운다. 서버가 까닭을 글이 아닌 꼴로 주면 `[object Object]` 가 보인다.
  - 수수료 탭: 저장이 줄을 서 있는 동안 사람이나 기준을 바꾸면 번호 0 으로 저장을 보내 409 가 난다.
  - 수수료 탭: 마감 확인 창을 닫았다가 바로 다시 열면 늦게 온 앞의 미리 보기가 새 창에 채워질 수 있다. [지급 완료]와 [마감 취소]는 겹쳐 눌러도 막지 않는다.
  - 내 시공비 문의 목록은 403 을 줄 때 되돌리기(rollback)를 하지 않는다. 해는 없다.
  - 수수료 줄 저장은 설정 줄을 잠그지 않아 마감과 같은 때에 들어올 수 있어 보인다(짐작, 다시 만들어 보지 않았다).
  - 시공비 탭: 작은 입력 창을 닫지 않고 다시 열면 앞 창의 Esc 처리가 남는다. 시공 내역이 없는 달이면 주소에 적힌 '열 내역 창'이 지워지지 않는다. `installer-pay-issues.js` 의 `P.onIssuesView` 는 부르기만 하고 만드는 곳이 없다.
  - 시공비 탭 마감: 문의가 남았는데 '그래도 확인 끝'을 누르면 자료를 두 번 다시 받는다.
  - 시공비 설정: 분류 이름을 `constructor` 같은 말로 적으면 '두 번 있다'며 막는다. 창을 닫았다가 바로 다시 열면 앞 요청의 답이 섞일 수 있다.
  - 시공비 직접 넣는 줄: 숫자 칸이 빼기 표시와 글자를 말없이 지운다. -5,000 은 5,000 으로, 운임 '무료'는 0 으로 저장된다. 음수로 저장된 줄은 [고치기]에서 그 값 그대로 다시 저장할 수 없다.
  - 시공비 명세서 그림: 시공자를 모두 꺼서 표가 비어도 명세서는 모든 사람 것이 내려받아진다.
  - 시공비 설정: 잘못 적은 운임 칸을 알리지 않고 빼고 저장한다. 운임 미리 계산의 답이 비어 오면 영어 오류 글이 보인다.
  - 시공비 추가 금액: 개수 칸이 점을 지워 "1.5" 를 15로 읽는다. "1자 단가을" 처럼 조사가 틀린 글도 있다.
  - 시공비 내역 창의 문의: 마감한 달에 답을 보내지 못하면 [자수 고치기]가 풀리지만 눌러도 아무 일이 없다.
  - 시공비 내역 창의 문의: 같은 기사님 창을 연 채 달을 바꾸면 늦게 온 앞 달의 문의가 새 달 창에 그려진다.
  - 시공비 내역 창의 문의: 목록을 받는 동안 답을 보내면 저장됐는데도 답하지 않은 문의로 남는다. 답은 저장됐는데 목록을 다시 못 받으면 못 보낸 것처럼 적히고 쓰던 글도 사라진다.
  - 재시공 금액: 보내는 동안 Enter 를 누르면 또 보낸다.
  - 체크 칸: 색 번호가 비어 있으면 관리자 색이 아니라 0번 색으로 칠한다.
  - 확인 필요 화면: 저장이 실패하면 카드의 단추를 모두 다시 켠다. 자수를 몰라 잠가 둔 [시공비 없음 확정]까지 눌리게 된다.
  - 확인 필요 화면: 목록 받기가 늦게 실패하면 이미 닫은 화면에도 실패 글을 적는다(숨어 있어 보이지는 않는다).
  - 시공비 내역 창의 운임: '몇 km 미만' 글은 단가표 목록의 첫 표보다 시작일이 이른 표를 고르지 않는다. 늦은 표가 맨 앞에 있으면 틀린 거리를 적는다.
  - 시공비 내역 창의 운임: 현장 주소가 빈칸뿐이면 거리 뒤에 ' · ' 만 붙는다.
  - 시공비 내역 창: 모르는 지급 방식이면 '방식 없음' 으로 보이는데, 지급 방식을 정하라는 안내 글은 나오지 않는다.
  - 시공비 설정: 저장을 보내는 동안 칸이 잠기지 않는다. 그사이 고친 값은 답이 오면 말없이 지워지고 '저장하지 않은 내용' 표시도 꺼진다.
  - 시공비 설정: 다른 사람이 먼저 저장해 409 가 온 뒤 설정을 다시 받지 못해도 "최신 설정을 다시 불러왔으니"라고 알린다. 화면은 비어 있고 저장을 눌러도 아무 일이 없다.
  - 시공비 설정: 저장한 뒤 달 자료를 다시 받는 동안 저장 단추가 켜져 있지만 눌러도 아무 일이 없다.
  - 시공비 설정: 적용 시작일을 이미 있는 단가표의 날짜로 바꾸면 묻지 않고 그 단가표를 덮어쓴다.
  - 시공비 명세서 그림: 재시공 줄이 빠진다. 금액을 정한 재시공은 합계에 들어가므로 날짜별 금액을 더하면 합계보다 그만큼 적다. 기사님 폰 화면에는 그 줄이 보인다.
  - 시공비 명세서 그림: 날을 고르거나 시공 끝으로 거른 채 받으면 합계는 달 전체인데 내역은 거른 것만 나온다.
  - 시공비 명세서 그림: 여러 장을 받는 동안 달을 바꾸면 남은 장에 앞 달 금액과 새 달 제목이 함께 적힌다.

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. 구역은 `crew_pay` · `commission` 둘, 스위치는 탭 둘을 더해 넷이다(2절). 한 구역으로 가려면 표의 새 자리만 바꾸면 되지만 따로 켜고 끌 수 없게 된다.
2. 프리랜서 연결 · 프리랜서 설정 · 메뉴 전역 함수 · 엑셀 쓰기 도구는 공용 틀로 넘긴다(1절).
3. 서버 먼저, 화면 나중이다. 서버만 바꾼 때에는 주소의 답을 글자 그대로 견줄 수 있어 가장 센 확인을 돈 셈에 쓸 수 있다.
4. 옮기기는 구역 표로 한 번에, 손보기는 작업별로 나눠 함께 한다(3절).
5. 이미 깨끗한 함수는 그대로 둔다. 셈과 저장이 섞인 함수를 층에 맞추려고 쪼개지 않는다. 본인 것만 거르는 함수와 잠그는 차례가 든 함수는 더욱 그렇다.
6. 운영에서 켜는 것은 1월 마감 뒤다. 켜는 차례는 조용한 수수료부터다.
7. 설치 시공비 탭 화면의 두 작업(R6-c6 · c7)은 옛 코드가 3,800줄 · 3,650줄쯤으로 한 작업의 어림(1,500~2,500줄)보다 크다. 한 화면을 한 일꾼이 맡아야 해서 더 잘게 나누지 않았다. 대부분은 도구가 옮기고 사람이 푸는 것은 큰 함수 넷이다.

## 10. 사장님께 여쭐 것

1. 운영에서 켜는 때: 1월 마감(10일쯤)이 끝난 뒤를 권한다. 마감과 돈 드림은 한 달에 한 번뿐이라 운영에서 미리 눌러 볼 수 없고, 준비물로만 확인한 채 실제 마감을 새 코드로 치르게 된다. 마감 전에 켜면 일은 열흘쯤 빨리 끝난다. 총괄이 다른 구역의 때와 함께 여쭌다.
2. 한 번도 안 쓰인 주소 11개는 여쭙지 않고 그대로 옮긴다(마감 기능이다).
