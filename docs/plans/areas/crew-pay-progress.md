# 수당 · 시공비 — 진행 글

가지 `clean/crew-pay`. 계획서 `docs/plans/2026-12-25-r6-crew-pay-plan.md`, 작업표 `crew-pay-tasks.json`.

## 작업별 상태

| 작업 | 상태 |
|---|---|
| R6-c0 통째로 옮기기 | 옮기고 스위치에 달았다. `same_code.py` 두 표 모두 종료 0, `test_new_areas.py` 통과, 앱이 뜬다. 스위치를 켠 견주기는 준비물(a1 · a2)이 끝나면 한다 |
| R6-a1 시공비 준비물 | 하는 중 |
| R6-a2 수수료 준비물 | 하는 중 |
| R6-a3 시험 | 하는 중 |
| R6-c1 ~ c5 시공비 서버 | 아직 |
| R6-m1 · m2 수수료 서버 | 나눴다. `clean_area.py commission` 모두 지킴. 스위치를 끈 시험 286개 통과. 켜면 12개가 떨어지는데 시험이 옛 모듈의 오늘 날짜를 바꿔 끼우기 때문으로 보인다. 자리 고르는 표를 만든 뒤 다시 돌려 확인한다 |
| R6-z1 · z2 서버 검토 | 아직 |
| R6-x1 · m3 · m4 · c6 · c7 · c8 화면 | 아직 |
| R6-z3 화면 검토 | 아직 |

## 정한 것과 까닭

- 스위치는 `crew_pay` 와 `commission` 둘뿐이다. 정산 화면 안의 두 탭도 같은 스위치로 가른다. 그래서 탭 화면까지 끝나기 전에는 어느 쪽도 켜지 않는다.
- 스위치 화면에 보일 이름은 "시공비" 와 "영업 수수료" 다. 지금 화면에서 쓰는 말 그대로다.
- `lines.py` 의 `__all__` 에서 이름 셋(`NAME_REASONS` · `as_workers_changed` · `order_from_structured`)을 뺐다. 그 셋은 다른 새 파일로 갔다. `same_code.py` 가 이 목록 하나만 "다름" 이라고 하는 까닭이다.
- 옮기는 도구는 모듈째 부르는 줄(`from foms.services.installer_pay import live_cache` 꼴)을 새 이름으로 바꿔 주지 않는다. 그대로 두면 새 화면이 옛 셈을 쓴다. 손으로 모두 바꿨다. 옛 자리에 두기로 한 것(`workbook_writer` · `names` · `settings` · 알림 글)만 옛 이름으로 부른다.
- 폰 화면의 5분 기억(`service/live_cache.py`)은 바탕의 `TimedMemo` 로 다시 썼다. 재시공 화면(`foms/api/remake.py`)은 아직 옛 코드라 저장한 뒤 옛 기억만 지운다. 옛 기억을 지운 횟수를 새 기억의 열쇠에 넣어, 어느 쪽에서 저장하든 둘 다 새로 셈하게 했다. 시험은 `tests/domains/test_crew_pay_live_memory.py` 에 있다. **재시공 구역을 옮길 때 이 줄도 함께 봐야 한다.**
- 여러 파일에 두 벌씩 있던 작은 함수와 값(달 옮기기, 이름 견주기, 마감 상태)은 `schemas/` 에 한 벌로 모았다. 옮길 표에서는 같은 이름을 두 번 적을 수 없어 `phone_view.py` 의 `shift_month` 와 `month_view.py` 의 `CLOSED_STATUSES` 를 뺐다. 내용은 남긴 것과 같다.
- 수수료의 "라홈" · `LAHOM` 은 저장된 값과 화면 글이라 그대로 두고 줄마다 까닭을 적었다.

## 계획서 3절에 없던 손볼 것 (`clean_area.py` 를 돌려 보고 알았다)

- 수수료: `my_page.py` 가 routes 밖에서 flask 를 부른다. 같은 코드가 두 군데 있다.
- 시공비: 같은 코드가 아홉 군데, 네 겹으로 들어간 곳이 일곱 군데 있다.
- 아래층이 위층을 부르던 곳, 회사마다 다른 값, 설명글의 날짜와 사람은 모두 정리했다. 지금 남은 줄은 시공비 41 · 수수료 7 이고 c1~c5 · m1 · m2 가 나눠 맡는다.

## 남은 것

- 준비물 둘을 만들고, 서버 코드를 나누고, 화면을 옮긴다.

## 안내서에서 막히거나 모호했던 것

1. 계획서는 `foms/platform/new_areas.py` 와 `vite.config.mjs` 를 고치라고 하고 안내서는 건드리지 말라고 한다. 폴더를 두면 저절로 등록되고 빌드할 파일은 `entries.json` 에 적으면 되니 안내서대로 한다.
2. 정산 화면의 템플릿 둘(`templates/settlement/body.html` · `templates/cs/partials/settlement_dashboard_body.html`)에서 새 탭과 옛 탭을 고르는 줄을 누가 넣는지 안내서에 없다. 정산 구역의 파일이라 손대지 않고 `crew-pay-needs.tsv` 에 적었다. 이 줄이 없으면 탭 화면은 눌러서 견줄 수 없다.
3. `routes` 가 없는 폴더에는 스위치가 생기지 않는다. 안내서에는 "스위치 하나 = 폴더 하나" 라고만 적혀 있어, 화면만 있는 폴더도 되는 줄 알기 쉽다.
4. 덩이를 끝내려면 `in_step.py` 가 0 이어야 하는데 이 도구가 아직 바탕에 없다. `leave_names.py` · `moved_in_place.py` 도 없다. 바탕에 올라올 때까지 이 칸은 "못 봄" 으로 적는다. 밤 거리 재기는 새 자리에 옮기고 나누는 데까지만 하고 옛 파일은 그대로 둔다.
5. `cloud_ready.sh` 가 만든 `/tmp/foms-env.sh` 에 `FOMS_CDN_SHELF` 가 없다. 그래서 여기서는 답 견주기(`--only api-read`)까지만 믿을 수 있고, 화면 모양과 눌러 본 결과는 전체 총괄이 다시 봐야 한다.
6. 안 쓰는 주소를 보여 주는 도구(`C:\DEV\handoff\unused_by_area.py`)가 클라우드에는 없다. 계획서 1절에 적힌 숫자를 쓴다.
7. 함께 돌릴 일꾼 수가 안내서는 셋, 계획서는 일곱이다. 안내서를 따른다.
8. 설정 줄을 잠그고 쓰는 함수와 보안 기록을 남기는 함수가 `foms/core/` 에 없다. `clean_area.py` 가 `models` 를 바로 부른다고 잡으므로, 바탕에 생기기 전에는 "모두 지킴" 이 되지 않을 수 있다. 바랄 것 목록에 이미 있다.
