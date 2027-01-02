# 수당 탭

지금 맞는 사실만 적는다. 바뀐 이력은 커밋에 있다. '확인 못 함'이라고 적은 것은 저장소만 보아서는 알 수 없는 것이다.

## 무엇에 쓰고 누가 쓰나

두 가지 돈을 맡는다.

- **설치 시공비**: 시공 기사님께 달마다 드릴 돈이다. 회계팀이 정산 화면의 '설치 시공비' 탭에서 확인하고 마감한다. 기사님은 휴대폰의 '내 시공비'에서 본다.
- **영업 수수료**: 프리랜서 영업에게 드릴 돈이다. 회계팀이 정산 화면의 수수료 탭에서 마감하고, 본인은 '내 수수료'에서 본다.

| 누구 | 할 수 있는 일 |
|---|---|
| 관리자 · 회계팀 | 두 돈을 모두 보고 고치고 마감한다. 협력사 계정은 역할이 무엇이든 막는다 |
| 시공 기사님 | 설정에서 로그인 계정을 이어 둔 분만 자기 시공비를 보고 문의한다 |
| 프리랜서 영업 | 켜진 계정만 자기 수수료를 본다 |

권한은 `foms/api/installer_pay/__init__.py` 의 `accounting_user` 와 `foms/services/settlement_channel_access.py` 의 `is_accounting_or_admin` 이 정한다.

## 주소

| 주소 | 하는 일 |
|---|---|
| `/erp/settlement` 의 '설치 시공비' · 수수료 탭 | 회계팀 화면. 화면 틀은 정산 탭이 맡고 탭 안은 여기가 맡는다 |
| `/erp/my-installer-pay` · `/erp/my-commission` | 기사님의 내 시공비 · 프리랜서의 내 수수료 |
| `/api/installer-pay/month` · `/year` · `/issues` · `/export` | 달 · 한 해 · 확인 필요 · 엑셀 |
| `/api/installer-pay/settings` | 단가 · 운임 · 기사님 설정 |
| `/api/installer-pay/entries` · `/manual-lines` · `/ticks` · `/distances/…` | 고치기 · 직접 넣는 줄 · 회계 체크 · 거리 |
| `/api/installer-pay/checks` · `/day-closings` · `/closings` · `/statements/…` | 확인 끝 · 일 마감 · 달 마감 · 돈 드림 |
| `/api/installer-pay/my/inquiries` · `/inquiries` | 기사님 문의 · 답 |
| `/api/installer-pay/branch/measures` · `/monthly` · `/entries/<번호>/void` | 지사 실측비 고치기와 더하기 · 운영비용 바꾸기 · 되돌리기 |
| `/api/installer-pay/branch/distances` · `/fee-preview` | 거점에서 거리 지금 재기 · 거리마다 얼마인지 묻기 |

## 주요 파일

**옛 코드(직원이 지금 쓰는 것)**

- 시공비 주소 `foms/api/installer_pay/`, 셈 `foms/services/installer_pay/`, 휴대폰 화면 `foms/web/installer_pay.py`
- 시공비 화면 `static/js/settlement/installer-pay-*.js`, `static/css/settlement/`
- 지사 실측비 · 운영비용: 규칙과 설정 검사 `branch_rules.py`, 실측한 주문 고르기 `branch_orders.py`, 셈 `branch_pay.py`, 거리 `branch_distance.py`(밤) · `branch_measure.py`(바로 재기), 고치기 `branch_entries.py`, 휴대폰 `phone_branch.py`. 화면은 `installer-pay-branch.js`(정산서) · `-branch-edit.js`(창) · `-settings-branch.js`(설정)
- 기사님 문의: 서버 `inquiries.py`, 창 안의 상자 `installer-pay-inquiry.js`, 표 위 띠와 바로 가기 `installer-pay-url.js`. 새 코드는 `tab/panel/inquiry*.ts` 와 `tab/waiting.ts`
- 수수료 `foms/api/sales_commission.py`, `foms/services/sales_commission/`, `foms/web/sales_commission.py`
- 밤에 거리 재기 `tools/cron/installer_pay_distances.py`(이번 달과 다음 달 것만 잰다)

**새 코드(만들어 두고 꺼 놓은 것)**

| 이름 | 서버 | 화면 |
|---|---|---|
| `crew_pay` 시공비 | `foms/areas/crew_pay/` | `frontend/crew_pay/`(`tab` 회계팀, `my` 휴대폰) |
| `commission` 수수료 | `foms/areas/commission/` | `frontend/commission/` |

새 코드의 지사 화면은 `frontend/crew_pay/tab/branch/` 와 `tab/settings/branch/` 에 있다.

**시험**: 구역마다 돌릴 시험은 `tools/qa/test_lists/crew_pay.txt` 와 `commission.txt` 에 있다. 화면 시험은 `tests/frontend/crew_pay` 다. 지사는 `tests/domains/test_installer_pay_branch.py`, 화면을 찍을 자료는 `tools/qa/fixtures/installer_pay_branch.py` 다.

**달 화면의 셈 차례**(`foms/services/installer_pay/month_view.py` 의 `_compute`): 주문 읽기 → 고친 기록 → 거리 → 줄 만들기 → 직접 넣은 줄 → 하루 셈 → 사람 합계와 세금 → 확인 필요.

## 스위치와 지금 상태

- 새 코드는 `commission` 과 `crew_pay` 스위치로 켠다. 관리자 화면 `/admin/area-switches` 에서 고른다. 스테이징은 꺼 두었다고 `docs/AI_STATUS.md` 에 적혀 있다. 실제 값은 DB 에 있어 확인 못 함.
- 운영에는 두 구역의 새 코드가 아직 없다.
- 기사님 휴대폰에 보일 범위는 시공비 설정의 '기사님 폰' 칸이다. 처음 값은 일 마감한 날만 보이기다. 지금 값은 확인 못 함.

## 꼭 지킬 규칙과 이유

1. **옛 코드를 고치면 새 코드도 함께 고친다.** 한쪽만 고치면 스위치를 켜는 날 고친 것이 사라진다. 맞춘 뒤 `python -X utf8 tools/qa/in_step.py` 로 본다.
2. **돈은 서버만 셈한다.** 화면은 받은 숫자를 그대로 보이고 더하기만 한다. 양쪽에서 셈하면 엑셀 · 휴대폰과 어긋난다.
3. **고친 기록은 덮어쓰지 않는다.** 앞 기록을 무효로 돌리고 새로 넣는다(`installer_pay_entries`). 누가 왜 고쳤는지 남아야 한다.
4. **마감한 달은 바뀌지 않는다.** 마감할 때 굳힌 명세서와 설정을 쓴다. 뒤에 주문이 바뀌면 다음 달 '조정'으로 알린다.
5. **사람 사전에 칸을 더하면 확인 끝 지문도 본다.** `statements.py` 의 `person_fingerprint` 가 바뀌면 이미 확인한 기사님의 확인이 모두 풀린다. 새 칸은 있을 때만 지문에 넣는다.
6. **쓰기 전에 설정 줄을 잠근 다음 마감을 확인한다.** 순서가 다르면 마감과 고치기가 동시에 되어 마감 금액과 화면이 어긋난다.
7. **고친 뒤에는 `live_cache` 를 비운다.** 휴대폰은 셈한 것을 5분 기억한다. 비우지 않으면 옛 금액이 보인다.
8. **조회 횟수는 주문 수에 따라 늘지 않아야 한다.** 시험이 세고 있다.
9. **지나간 달의 단가는 그때 것을 쓴다.** 설정은 적용 시작일이 붙은 여러 벌이다.
10. **두 분이 체크한 줄과 일 마감한 날은 고치지 못한다**(`line_locks.py` · `day_closing.py`).
11. **답한 문의는 창에서 감추기만 한다.** 기록은 남고 기사님 휴대폰에는 답이 보인다. 답을 기다리는 문의는 어느 달을 보든 표 위 띠에 모두 보인다.
12. **'내 할 일' 서랍은 옛 `inquiries.py` 의 `waiting_inquiries` 를 읽는다.** 옛 코드를 지울 때 새 코드로 바꿔 이어야 회계팀 서랍에서 문의가 사라지지 않는다.
13. **지역 운임은 지정한 지역 밖이면 0원이다.** 도나 시를 빼고 적은 주소도 지정한 지역이 분명하면 그 금액을 준다. 주소가 비었거나, 이름이 같은 곳이 여럿이거나(북구 · 고성군), 지역을 읽을 수 없으면 보류한다. 읽는 규칙은 `region_places.py` 에 있다.
    2027-01-02 전에 마감한 달은 그때 쓰던 글자 견주기로 다시 셈한다(`freight_region.py` 의 `closed_settings`). 이것을 없애면 드린 달과 어긋나 다음 달에 조정이 생긴다.
14. **단가와 기사님 이름은 저장소에 적지 않는다.** 공개 저장소다. 시험에는 지어낸 값을 쓴다.

## 전에 문제가 생겼던 곳

- **지정한 지역 밖인데 운임이 보류로 떴다**(01-02에 고침). 이제 0원이다.
- **도나 시를 빼거나 '경상북도'처럼 길게 적은 주소는 지정한 지역인데도 운임이 0원이었다**(01-02에 고침).
- **부산 '해운대구'에 '대구' 운임이 나갔다**(01-02에 고침). 글자만 견줘서다. '대구대로' 같은 길 이름도 같았다.
- **나눈 자수를 고쳐도 '몇 자를 몇 명이 나눔' 글은 주문의 자수를 적었다**(01-02에 고침). 같이 한 분들의 고친 자수를 더해 적는다.
- **다시 접수하면 지난 AS 줄이 사라졌다**(12-29에 고침). 방문일 칸이 비워져도 다녀온 기사님 줄은 남긴다.
- **고친 까닭이 화면에 보이지 않았다**(12-29에 고침). 휴대폰과 정산 창에 글로 보인다.
- **시공자를 AS 금액보다 나중에 적으면 한 건이 두 줄로 보였다**(12-28에 고침).
- **운임 · 배송비 품목에 '시공자 없음'이 떴다**(12-28에 고침).
- **운임과 5자 채움을 고치는 창이 열리지 않았다**(12-21에 고침).
- 두 코드에 똑같이 남은 옛 결함은 `docs/plans/2026-12-25-r6-crew-pay-plan.md` 8절에 있다.

## 확인하는 법

명령 앞에는 모두 `. /tmp/foms-env.sh;` 를 붙인다. 이 파일은 `bash tools/qa/cloud_ready.sh` 를 돌리면 생긴다.

| 무엇을 보나 | 명령 | 걸린 시간 |
|---|---|---|
| 옛 코드와 새 코드가 맞는지 | `python -X utf8 tools/qa/in_step.py` | 1분 24초 |
| 새 화면 코드 | `npx vitest run tests/frontend/crew_pay` | 1분 39초 |
| 시공비 시험, 옛 코드로 | 아래 첫째 줄 | 45초 |
| 시공비 시험, 새 코드로 | 아래 둘째 줄 | 48초 |
| 지사 화면 그림 | `side_by_side.py` 는 지사 자료를 쓰지 않는다. `installer_pay_branch` 자료로 서버를 띄워 찍는다 | 1분 |
| 화면 그림(옛것과 새것을 나란히) | `python -X utf8 tools/qa/side_by_side.py crew_pay <그림 폴더> --sizes pc,phone` | 아직 재지 않음 |

```bash
. /tmp/foms-env.sh; python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/crew_pay.txt)
. /tmp/foms-env.sh; FOMS_NEW_AREAS=crew_pay FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/crew_pay.txt)
```

## 지금 하는 것과 다음에 할 것

**수당-002: 지사(협력사) 기사님의 실측비와 운영비용.** 2026년 12월 정산부터 쓴다. 옛 코드는 운영에도 올라갔고, 새 코드는 스테이징에만 있다.

셈하는 법

- 실측비: 설정의 '지사 실측비 · 운영비용' 상자에 더한 지사만 센다. 주문의 대표 담당자가 그 지사이고 실측일이 지난 집마다, 실측한 날마다 한 번이다. 거점에서 집까지 찻길로 가는 편도 거리이고, 1km가 안 되는 거리는 버린다. 정한 거리를 다 채워야 한 번 더한다.
- 취소된 주문도 실측일이 지났으면 준다. 같은 날 같은 집에 주문이 둘이면 둘 다 주고 '같은 날 같은 집' 표시를 단다. 한 주문에 실측일이 둘이면 날마다 주고 '실측일이 둘 이상' 표시를 단다.
- 금액을 고친 뒤 주문의 실측일이나 담당자가 바뀌면 그 줄은 합계에서 빼고 확인 필요에 올린다. 모르고 두 번 주지 않게 하려는 것이다.
- 거점 주소가 비었거나 거리를 못 잰 집은 합계에 넣지 않고 확인 필요에 올린다. 거리나 금액을 직접 넣으면 들어간다.
- 운영비용은 시공이 없는 달에도 준다. 한 달만, 그 달부터, 다음 달부터 바꿀 수 있다.
- 실측비와 운영비용은 시공비에 더해 세금을 셈한다.

알아 둘 것

- 거점 주소는 아직 비어 있다. 12월을 마감하기 전에 주소를 넣거나 집마다 금액을 적어야 실측비가 들어간다.
- 밤에 거리를 재는 일은 옛 코드만 부른다. 새 코드를 켜도 셈은 같다.
- 설정 카드에는 보고 있는 달에 쓰는 기준이 채워진다. 새로 정할 때의 시작 달은 이번 달이다. 다른 달 기준은 접힌 곳에서 지운다.
- 설정을 저장하는 화면은 기사님 줄에 `branch` 를 꼭 함께 보낸다. 빠지면 지사 설정이 지워진다.
- 금액과 이름, 시안과 설계서 주소는 비공개 메모 `tab_pay.md` 에 있다.

**수당-003: 문의 띠와 바로 가기, 내 할 일의 시공비 문의, 지역 밖 운임 0원, 줄여 적은 주소의 지역 운임, 나눔 자수 글.** 옛 코드와 새 코드에 모두 넣었다. 운영에 올릴지는 따로 여쭌다.

## 실제 기기로 사람이 볼 것

- 지사 기사님 휴대폰: '내 시공비'의 실측 내역
- 기사님 휴대폰: '내 시공비'의 줄 펼치기와 문의 보내기
- 새 코드를 켠 뒤 회계팀 PC: 내역 창의 스크롤 자리, 숫자 칸에 쉼표가 붙는 것, 한글 입력 중 Enter
