# 출고 탭

지금 맞는 사실만 적는다. 바뀐 이력은 커밋에 있다. '확인 못 함'이라고 적은 것은 저장소만 보아서는 알 수 없는 것이다.

## 무엇에 쓰고 누가 쓰나

그날 어느 집에 누가 가는지, 무엇을 어디서 싣는지를 정하고 보는 화면이다. 시공과 AS 방문, 재시공이 함께 나온다. 날짜를 고르지 않으면 오늘 것을 보여 준다. 휴대폰의 '내 주문'은 오늘부터 2주 치다.

주소는 하나지만 기기에 따라 화면이 다르다. PC 는 표, 태블릿은 하루치 출고표, 휴대폰은 하루 출고표와 '내 주문'이다. 출고 설정, 휴무 신청과 처리, AS 일정 추천, 협력사 희망 시공일 판도 이 탭이 맡는다.

| 누구 | 할 수 있는 일 |
|---|---|
| 관리자 · CS팀 · 출고팀(조회 전용 계정은 빼고) | 시공일과 시공시간, 시공자와 상차지(물건을 싣는 공장)를 정하고 AS 를 일정에 넣는다 |
| 영업팀(조회 전용 계정은 빼고) | 시공일과 시공시간만 바꾼다. 시공자와 상차지는 보기만 한다 |
| 시공팀 · 프리랜서 | 자기가 맡은 주문만 본다. 시공자는 휴무를 신청한다 |

일정판에서 누가 고칠 수 있는지는 `foms/services/erp_permissions.py` 의 `can_edit_shipment` 와 `can_edit_construction_schedule` 이 정한다. 화면과 서버가 같은 함수를 본다. 출고 설정은 따로다. 관리자와 팀장, 출고팀만 저장한다(`foms/services/orders/order_mutation_policy.py` 의 `SHIPMENT_REFERENCE`). 휴무 처리도 같지만 다른 팀 팀장은 할 수 없다.

## 주소

| 주소 | 하는 일 |
|---|---|
| `/erp/shipment` | 일정판. `?date=` 하루, `?date_from=` 과 `?date_to=` 기간, `?q=` 검색, `?export=xlsx` 엑셀 |
| `/erp/shipment/tablet-sheet/<주문 번호>` | 줄을 누르면 열리는 세부 창(PC · 태블릿 · 휴대폰이 함께 쓴다) |
| `/erp/shipment-settings` | 출고 설정 |
| `/api/erp/shipment/update/<주문 번호>` | 시공자 · 상차지 · 시공시간 저장 |
| `/api/orders/<주문 번호>/construction-schedule` | 시공일 · 시공시간 정하기 |
| `/api/orders/<주문 번호>/shipment/change-ack` | 시공일이 바뀐 것을 확인했다고 적기 |
| `/api/erp/shipment/partner-requests/<주문 번호>/confirm` · `/revert` | 협력사 희망 시공일 확정 · 되돌리기 |
| `/api/erp/shipment/as-recommendations` 와 그 아래 `/apply` · `/cancel` · `/prewarm` | AS 일정 추천 |
| `/api/erp/shipment-settings` · `/api/erp/orderer-logos` | 설정 목록 · 발주사 로고 |
| `/api/shipment/dayoff` · `/api/construction/dayoff` | 출고팀의 휴무 처리 · 시공자의 휴무 신청 |

이름은 출고지만 다른 탭이 맡는 것: 패킹(`/api/erp/shipment/packing/<주문 번호>`)은 생산 탭, `/partner/shipments` 는 협력사 탭이다.

## 주요 파일

**옛 코드(직원이 지금 쓰는 것)**

- 일정판: `foms/web/shipment/dashboard.py`. 휴대폰은 같은 폴더의 `phone_view.py` 와 `phone_sheet.py` 다.
- 저장 주소: `foms/api/shipment/`, 시공자의 휴무 신청은 `foms/api/construction/dayoff.py`
- 업무 규칙: `foms/services/shipment/`, 화면이 읽을 자료는 `foms/services/shipment_read_model.py`, 설정은 `foms/services/shipment_reference.py`, 휴무는 `foms/services/installer_dayoff.py`
- 화면: `templates/shipment/`, `static/js/shipment/`, `static/css/contexts/shipment/`

**새 코드(만들어 두고 꺼 놓은 것)**

| 이름 | 서버 | 화면 |
|---|---|---|
| `ship_board` 출고 일정판 | `foms/areas/ship_board/` | `frontend/ship_board/` · `templates/ship_board/` |
| `ship_assign` 출고 배정 | `foms/areas/ship_assign/` | `ship_board` 화면이 부른다 |
| `ship_recommend` AS 일정 추천 | `foms/areas/ship_recommend/` | `frontend/ship_board/recommend/` · `templates/ship_recommend/` |
| `ship_setup` 출고 설정 | `foms/areas/ship_setup/` | `frontend/ship_setup/` · `templates/ship_setup/` |
| `dayoff` 휴무 신청 | `foms/areas/dayoff/` | `frontend/dayoff/` · `templates/dayoff/` |

**시험**: 옛 코드는 `tests/domains/test_shipment_*.py` 와 `tests/domains/test_installer_dayoff.py`, 화면은 `tests/frontend/shipment` 다. 새 코드는 `tests/areas/ship_*` · `tests/areas/dayoff` · `tests/areas/shipment` 와 `tests/frontend/ship_board` · `tests/frontend/ship_setup` · `tests/frontend/dayoff` 다. 구역마다 돌릴 시험은 `tools/qa/test_lists/` 에 적혀 있다.

`areas.py --list "출고"` 에는 `frontend/` 와 시험이 나오지 않는다. 위의 폴더를 따로 본다.

## 스위치와 지금 상태

- 새 코드는 구역 스위치 다섯 개로 켠다. 켜는 순서는 `dayoff` → `ship_setup` → `ship_recommend` → `ship_assign` → `ship_board` 다. 관리자 화면 `/admin/area-switches` 에서 '옛 코드 · 관리자만 새 코드 · 모두 새 코드' 가운데 고른다.
- 스테이징: 다섯 모두 올라가 있고 꺼 두었다고 `docs/AI_STATUS.md` 12월 31일 '코드 전면 재작성' 줄에 적혀 있다. 실제 값은 DB 에 있어 확인 못 함.
- 운영: 다섯 구역의 새 코드가 아직 없다. `git ls-tree --name-only origin/production foms/areas/` 로 본다.
- 내 컴퓨터에서는 환경 값 `FOMS_NEW_AREAS=ship_board,ship_assign` 처럼 적어 켠다. 서버에서는 이 값을 읽지 않는다.
- `FOMS_SHIPMENT_AS_REC_CACHE_ENABLED`: AS 추천 결과를 잠깐 기억해 둔다. 적지 않으면 켜져 있다. 서버에 무엇으로 적혀 있는지는 확인 못 함.
- `FOMS_ORDER_HOLD`: 주문 보류를 쓰는 스위치다. 켜면 출고 화면에도 보류 표시가 나온다. 적지 않으면 꺼져 있다. 운영에는 켰다고 `docs/AI_STATUS.md` 12월 30일 줄에 적혀 있고, 스테이징은 확인 못 함.

## 꼭 지킬 규칙과 이유

1. **옛 코드를 고치면 새 코드도 함께 고친다.** 한쪽만 고치면 스위치를 켜는 날 고친 것이 사라진다. 둘을 맞춘 뒤 `python -X utf8 tools/qa/in_step.py seen shipment` 로 장부에 적는다.
2. **건수는 정해진 함수로만 센다.** 우리 시공팀이 가지 않는 '별도 시공'인지는 `foms/services/shipment/separate_install.py` 가 정한다. 생산 탭과 달력도 이 파일을 쓰므로, 화면에서 따로 세면 숫자가 어긋난다. 준비가 됐는지 알리는 배지는 `foms/services/shipment/readiness.py` 가 정한다.
3. **며칠에 나눠 시공하는 주문은 그날 제품만 보여 주고 고친다.** 그러지 않으면 [전부 여기서] 를 눌렀을 때 다른 날 제품의 상차지까지 바뀐다(`foms/services/shipment/day_load.py`).
4. **영업이나 택배로 전달하는 AS 는 날짜별 일정과 건수에서 뺀다.** 검색할 때는 나온다. 사장님이 12월 16일과 28일에 정하셨다.
5. **검색은 날짜와 상관없이 전체에서 찾는다.** 다만 PC 와 태블릿에서 기간을 함께 적으면 그 기간 안에서만 찾는다. PC 와 태블릿은 100건, 휴대폰은 50건까지 보여 준다. 휴지통에 버린 주문은 '취소' 줄로 따로, 50건까지 보여 준다.
6. **처음 시공한 사람을 지우지 않는다.** AS 를 접수하면 시공자 칸이 비지만 이름은 `main_installers` 칸에 남는다. 완료 탭과 시공비 정산이 이 칸을 읽는다.
7. **제품마다 시공자가 다르면 `item_workers` 가 기준이다.** `construction_workers` 는 서버가 그것을 합쳐 만든다. 화면에서 따로 맞추지 않는다.
8. **시공자 · 상차지 · 시공시간을 저장할 때는 읽어 올 때 받은 판 번호를 함께 보낸다.** 고칠 때마다 하나씩 오르는 숫자다. 그사이 다른 사람이 먼저 저장했으면 서버가 409 로 거절한다. 번호를 보내지 않으면 서버가 비교하지 않고 저장해, 남이 저장한 것을 말없이 덮는다. 시공일을 정하는 주소는 이 번호를 받지 않는다. 저장한 뒤 묶인 AS 의 시공자를 맞추느라 번호가 더 오르면, 답에는 우리가 올린 만큼만 더해 보낸다. 그사이 남이 저장했으면 더하지 않는다. 그래야 다음 저장이 409 로 막힌다. 화면은 같은 주문의 저장을 한 줄로 세워 앞 저장이 끝난 뒤에 다음 것을 보낸다. 번호 없이 저장하는 칸(현장주소 덧글 · 시공시간 · AS 내용)을 저장한 뒤에는, 화면의 번호가 답에 실린 `base_version`(그 저장 바로 앞의 번호)과 같을 때만 새 번호로 올린다. 저장할 때마다 셸이 기억하는 출고 화면도 버린다. 옛 코드는 `static/js/shipment/ship-save-line.js`, 새 코드는 `frontend/ship_board/lib/save-line.ts` 다. 저장하는 곳을 새로 만들면 이것을 거친다. 보낼 값은 줄을 서기 전에, 누른 때의 것으로 읽어 둔다. 앞 시공자 저장이 끝나기 전에 고른 시공자는 고를 때의 번호로 보내 409 로 막히게 한다.
9. **14일 치 날짜 칸은 주문 내용을 통째로 읽지 않는다.** 필요한 주문만 나중에 채운다(`_hydrate_structured_data`). 통째로 읽으면 화면이 느려진다.
10. **날짜별 건수를 셈하는 방법을 바꾸면 캐시 키의 판 숫자도 올린다.** 옛 코드는 `foms/web/shipment/dashboard.py` 의 `"v"` 두 곳, 새 코드는 `foms/areas/ship_board/service/page_panel.py` 의 `_COUNTS_VERSION` 과 `_DATES_VERSION` 이다. 올리지 않으면 배포한 뒤에도 옛 숫자가 잠시 나온다.
11. **화면 조각(탭을 옮길 때 갈아 끼우는 부분)은 PC 14,000바이트, 태블릿 16,775바이트를 넘기지 않는다.** 압축해서 보내는 크기로 잰다. 한도는 `tools/perf/perf_budgets.json` 에 있다. 넘으면 한도를 올리지 말고 화면을 줄인다.
12. **스크립트를 더하거나 빼면 목록 두 곳을 함께 고친다.** `templates/partials/shared/js_chains/shipment-entry.html` 과 `static/js/shipment/shipment-entry.js` 의 예비 목록이다.

## 전에 문제가 생겼던 곳

- **PC 만 고치고 휴대폰을 빠뜨렸다.** 휴대폰 검색에만 2년 제한이 남아 오래된 주문이 나오지 않았다(12-31에 고침). PC 와 휴대폰은 주문을 읽는 코드가 따로 있으니 둘 다 본다.
- **배포한 뒤 버튼이 눌리지 않았다.** 배포 전에 받아 둔 화면에는 스크립트 목록이 없었다(12-28). 그래서 예비 목록을 둔다.
- **배포를 넘긴 화면이 같은 스크립트를 두 번 실행했다**(12-24). 받은 파일은 버전을 뗀 경로로 기억한다.
- **시공일만 보냈는데 시공시간이 지워졌다**(12-24). 화면이 보내지 않은 칸은 건드리지 않는다.
- **옛 주문의 날짜 칸에 엉뚱한 값이 들어 있어 화면이 멈췄다**(12-24). 형식을 확인하고 읽는다.
- **태블릿에서 [이미지 저장] 이 막혔다**(12-23). 안드로이드와 아이폰은 그림을 내려받는 방법이 다르니 한쪽에 맞춰 합치지 않는다.
- **알림을 눌러 왔는데 그 주문이 보이지 않았다**(12-18). '내 작업만 보기'가 켜져 있어도 알림이 가리키는 주문은 보여 준다(시공팀과 프리랜서는 빼고).
- **출고에서 뺀 휴무가 시공자 쪽에는 남아 있었다**(12-29). 두 곳을 함께 취소한다.
- **묶인 AS 가 있는 집에 시공자를 이어서 고르면 두 번째가 409 로 거절됐다**(12-31에 고침). 답에 실은 판 번호가 저장된 것보다 낮았다.
- **묶인 AS 가 없어도 혼자 이어서 저장하면 409 로 거절됐다**(12-31에 고침). 저장할 때마다 서버의 번호는 오르는데 화면이 옛 번호를 들고 있었다. 상차를 고르고 다른 날에 다녀온 뒤, AS 내용을 적은 뒤, 휴대폰 세부 창에서 패킹을 체크한 뒤에 시공자를 고르면 그랬다. 아직 거절될 수 있는 때: 이름판을 닫고 앞 저장의 답이 오기 전에 다시 골랐을 때, 휴대폰에서 상차를 고르다 만 채 패킹했을 때, 같은 사람이 다른 창에서 저장했을 때.
- **세부 창의 AS 기록이 404 였다**(12-31에 고침). 상태만 AS 로 바꾼 주문은 `as_axis_status` 가 비어 AS 탭에 없다. 이제 기록 주소를 부르지 않고 여기서는 볼 수 없다고 적는다. 상태를 바꿀 때 이 칸이 채워지지 않는 것(`foms/api/orders/status.py`)은 주문 탭에 남은 문제라, 이런 주문은 아직 AS 탭에도 나오지 않는다.
- 옛 코드와 새 코드에 똑같이 남아 있는 결함은 `docs/plans/areas/shipment-progress.md` 의 '고치지 않고 적어 두는 옛 동작' 절에 모여 있다. 고장 신고를 받으면 여기부터 본다.

## 확인하는 법

명령 앞에는 모두 `. /tmp/foms-env.sh;` 를 붙인다. 이 파일은 `bash tools/qa/cloud_ready.sh` 를 돌리면 생긴다. 시간은 클라우드 컴퓨터(CPU 넷)에서 잰 것이다.

| 무엇을 보나 | 명령 | 걸린 시간 |
|---|---|---|
| 옛 코드와 새 코드가 맞는지 | `python -X utf8 tools/qa/in_step.py` | 1분 |
| 새 화면 코드 | `npx vitest run tests/frontend/shipment tests/frontend/ship_board tests/frontend/ship_setup tests/frontend/dayoff` | 40초 |
| 새 코드가 규칙을 지키는지 | `python -X utf8 tools/qa/clean_area.py dayoff ship_setup ship_recommend ship_assign ship_board` | 1분 |
| 다섯 구역 시험, 옛 코드로 | 아래 첫째 줄 | 1분 36초 |
| 다섯 구역 시험, 새 코드로 | 아래 둘째 줄 | 1분 19초 |
| 화면 그림(옛것과 새것을 나란히) | `python -X utf8 tools/qa/side_by_side.py ship_board <그림 폴더> --sizes pc,phone` | 1분 45초 |

```bash
. /tmp/foms-env.sh; python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/{dayoff,ship_setup,ship_recommend,ship_assign,ship_board}.txt | sort -u)
. /tmp/foms-env.sh; FOMS_NEW_AREAS=dayoff,ship_setup,ship_recommend,ship_assign,ship_board FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/{dayoff,ship_setup,ship_recommend,ship_assign,ship_board}.txt | sort -u)
```

- 12월 31일에 여섯 가지를 모두 돌려 다 통과했다.
- `tools/qa/area_tests.py` 도 같은 시험을 돌리지만 저장소 전체의 새 코드를 훑는 검사가 늘 붙어 한쪽에만 12분 넘게 걸린다. 평소에는 위의 두 줄을 쓴다.
- 화면 그림은 지어낸 손님으로 찍는다. 스테이징에 들어가지 않아도 된다. PC 그림은 가로 2,390, 휴대폰은 가로 390 이다. 장면은 PC 가 첫 화면 · 시공자 고르기 · 상차 고르기 · AS 추천, 휴대폰이 첫 화면 · '전체' 탭 · 세부 창이다.
- 새 코드의 서버 쪽을 고치면 `python -m pytest -q -n 4 -p no:cacheprovider tests/areas/ship_board tests/areas/ship_assign tests/areas/ship_recommend tests/areas/ship_setup tests/areas/dayoff tests/areas/shipment` 도 돌린다. 2분 19초 걸린다.

## 지금 하는 것과 다음에 할 것

- 12월 31일 현재 고치고 있는 것은 없다.
- 남은 결함: 포장 창에서 줄을 체크하거나 누락 사유를 고르면 그 뒤로 Esc 로 닫히지 않는다. 줄을 새로 그리면서 초점이 창 밖으로 빠지기 때문이다. 고칠 파일(`static/js/shipment/foms-packing.js`, `frontend/packing/list/rows.ts`)은 생산 탭이 맡는다.
- 휴대폰 검색의 2년 제한을 없앤 것은 12월 31일에 운영에도 올렸다(PR #1479). 운영에는 새 코드가 없어 옛 코드만 고쳤다.
- 다음 1: 스테이징의 실제 자료로 옛 화면과 새 화면을 비교한다. 그다음 스위치를 켤지 사장님께 여쭌다. 새 코드를 운영에 올리는 것은 안전장치 둘(밤마다 운영 주문으로 비교하기, 오류가 이어지면 저절로 옛 코드로 돌아가기)을 넣은 뒤에 모든 탭을 한꺼번에 한다(사장님 12-31).
- 켜 둔 구역의 새 템플릿은 서버가 뜰 때 저절로 미리 읽는다(`foms/services/common/template_warm.py`). `docs/plans/areas/shipment-needs.tsv` 에 남은 같은 부탁은 끝난 것이다. 그 표의 다른 부탁이 끝났는지는 하나씩 코드와 맞춰 본다.
- 다음 2: 뒤로 미룬 시험 점검 목록은 옛 브랜치 `clean/shipment` 에만 있다. `git fetch origin clean/shipment` 를 한 뒤 `git ls-tree --name-only FETCH_HEAD docs/plans/areas/shipment-notes/` 로 본다. 그 브랜치를 지우기 전에 옮긴다.
- 제품별 시공자 설계서(`docs/specs/2026-12-04-per-item-installer_SPEC.md`)에는 3단계(휴대폰)와 4단계(시공자 자기 화면 · 달력)가 남았다고 적혀 있다. 그러나 휴대폰 목록 · 세부 창과 '내 주문'은 이미 그날 시공자만 보여 준다(`foms/services/shipment/phone_rows.py`, 12-11). 시공 탭과 프리랜서 달력까지 끝났는지는 확인 못 함.

## 실제 기기로 사람이 볼 것

- 안드로이드 태블릿: 출고 [이미지 저장] 을 누르면 그림이 저장되는지
- 새 코드를 켠 뒤 태블릿: 시공자 고르는 창의 자리, 직접 쓰기 칸의 한글 입력, 날짜 띠 밀기, 서랍이 열리는 자리
- 새 코드를 켠 뒤 휴대폰: 세부 창을 아래로 끌어 닫기, 휴무 신청 창의 모양
