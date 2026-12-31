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

## 주요 파일

**옛 코드(직원이 지금 쓰는 것)**

- 시공비 주소 `foms/api/installer_pay/`, 셈 `foms/services/installer_pay/`, 휴대폰 화면 `foms/web/installer_pay.py`
- 시공비 화면 `static/js/settlement/installer-pay-*.js`, `static/css/contexts/settlement/`
- 수수료 `foms/api/sales_commission.py`, `foms/services/sales_commission/`, `foms/web/sales_commission.py`
- 밤에 거리 재기 `tools/cron/installer_pay_distances.py`(이번 달과 다음 달 것만 잰다)

**새 코드(만들어 두고 꺼 놓은 것)**

| 이름 | 서버 | 화면 |
|---|---|---|
| `crew_pay` 시공비 | `foms/areas/crew_pay/` | `frontend/crew_pay/`(`tab` 회계팀, `my` 휴대폰) |
| `commission` 수수료 | `foms/areas/commission/` | `frontend/commission/` |

**시험**: 구역마다 돌릴 시험은 `tools/qa/test_lists/crew_pay.txt` 와 `commission.txt` 에 있다. 화면 시험은 `tests/frontend/crew_pay` 다.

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
11. **단가와 기사님 이름은 저장소에 적지 않는다.** 공개 저장소다. 시험에는 지어낸 값을 쓴다.

## 전에 문제가 생겼던 곳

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
| 화면 그림(옛것과 새것을 나란히) | `python -X utf8 tools/qa/side_by_side.py crew_pay <그림 폴더> --sizes pc,phone` | 아직 재지 않음 |

```bash
. /tmp/foms-env.sh; python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/crew_pay.txt)
. /tmp/foms-env.sh; FOMS_NEW_AREAS=crew_pay FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/crew_pay.txt)
```

## 지금 하는 것과 다음에 할 것

**수당-002: 지사(협력사) 기사님의 실측비와 운영비용.** 2026년 12월 정산부터 쓰고, 스테이징까지만 올린다.

- 된 것(작업 브랜치에만 있고 스테이징에는 아직 없다)
  - DB: 고친 기록의 종류 `MEASURE`(실측비)와 `MONTHLY`(운영비용)(`instpay_05`). 이것만 스테이징에 있다.
  - 옛 코드의 서버 쪽 전부. 규칙과 설정 검사 `branch_rules.py`, 실측한 주문 고르기 `branch_orders.py`, 셈 `branch_pay.py`, 거리 `branch_distance.py`, 고치기 `branch_entries.py`, 주소 `foms/api/installer_pay/branch_api.py`(`/branch/…` 다섯). 설정 · 합계 · 지문 · 조정 · 확인 필요 · 엑셀 · 밤 거리 재기에도 넣었다.
  - 휴대폰 '실측 내역' 칸(`phone_branch.py`, `partials/my_measures.html`). 화면으로는 아직 보지 않았다.
  - 시험 `tests/domains/test_installer_pay_branch.py`.
- 남은 것, 이 차례로:
  1. 새 코드의 서버 쪽에 똑같이 넣기. 그 전까지 옛 코드와 새 코드를 견주는 시험(`test_crew_pay_lines_same.py` · `test_crew_pay_phone_same.py`)이 실패한다.
  2. 옛 화면: 정산서 창(실측 · 시공과 AS · 운영비용 묶음, 고치기 창 둘, 합계 표), 설정의 '지사' 칸, 사람 목록의 작은 글, 확인 필요 두 가지, 명세서 그림. `installer-pay-settings-extra.js` 의 `collectSettingsExtra` 가 기사님 줄을 새로 만드니 `branch` 를 꼭 함께 실어 보낸다. 빠뜨리면 설정을 저장할 때 지사 설정이 지워진다.
  3. 새 화면(`frontend/crew_pay`, `templates/crew_pay`)에도 똑같이.
  4. 밤 거리 재기 시험, 화면 시험, 화면 그림, 검토, 스테이징.
- 거점 주소는 비워 둔다. 주소가 없으면 실측비가 저절로 나오지 않으니 화면에서 바로 알린다.
- 금액과 이름, 시안과 설계서 주소는 비공개 메모 `tab_pay.md` 에 있다.

## 실제 기기로 사람이 볼 것

- 기사님 휴대폰: '내 시공비'의 줄 펼치기와 문의 보내기
- 새 코드를 켠 뒤 회계팀 PC: 내역 창의 스크롤 자리, 숫자 칸에 쉼표가 붙는 것, 한글 입력 중 Enter
